# SPDX-License-Identifier: Apache-2.0
"""Tests for the model split and the CSS and Dart emitters."""

import json
import re
import tempfile
import unittest
from pathlib import Path

import tokens
from tokenkit import accents, dtcg, emit_css, emit_dart, emit_docs, emit_mermaid, model

ROOT = Path(__file__).resolve().parents[3]
REPO_RESOLVER = ROOT / "design" / "tokens" / "theme.resolver.json"


def _write(path: Path, data) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def _color(hex_value, alpha=None):
    hex_value = hex_value.lstrip("#")
    value = {"colorSpace": "srgb", "components": [int(hex_value[i : i + 2], 16) / 255 for i in (0, 2, 4)]}
    if alpha is not None:
        value["alpha"] = alpha
    return {"$value": value}


class ModelTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        d = Path(self._tmp.name)
        _write(
            d / "base.tokens.json",
            {
                "palette": {"$type": "color", "a": _color("#ffffff"), "b": _color("#000000")},
                "space": {"$type": "dimension", "4": {"$value": {"value": 4, "unit": "px"}}},
                "elevation": {
                    "$type": "shadow",
                    "menu": {
                        "$value": {
                            "color": "{color.shadow}",
                            "offsetX": {"value": 0, "unit": "px"},
                            "offsetY": {"value": 2, "unit": "px"},
                            "blur": {"value": 6, "unit": "px"},
                            "spread": {"value": 0, "unit": "px"},
                        }
                    },
                },
            },
        )
        _write(
            d / "light.tokens.json",
            {"color": {"$type": "color", "bg": {"$value": "{palette.a}"}, "shadow": _color("#000000", 0.5)}},
        )
        _write(
            d / "dark.tokens.json",
            {"color": {"$type": "color", "bg": {"$value": "{palette.b}"}, "shadow": _color("#000000", 0.8)}},
        )
        _write(
            d / "r.resolver.json",
            {
                "version": "2025.10",
                "sets": {"base": {"sources": [{"$ref": "base.tokens.json"}]}},
                "modifiers": {
                    "theme": {
                        "contexts": {"light": [{"$ref": "light.tokens.json"}], "dark": [{"$ref": "dark.tokens.json"}]},
                        "default": "light",
                    }
                },
                "resolutionOrder": [{"$ref": "#/sets/base"}, {"$ref": "#/modifiers/theme"}],
            },
        )
        self.model = model.build(d / "r.resolver.json")

    def tearDown(self):
        self._tmp.cleanup()

    def test_theme_tokens_are_split_from_base(self):
        self.assertIn("space.4", self.model.base)
        self.assertNotIn("color.bg", self.model.base)
        self.assertEqual(self.model.contexts["theme"]["dark"]["color.bg"].hex, "#000000")

    def test_base_token_that_aliases_a_theme_token_becomes_theme_dependent(self):
        self.assertNotIn("elevation.menu", self.model.base)
        self.assertIn("elevation.menu", self.model.contexts["theme"]["light"])

    def test_token_reference_lists_dimension_values_and_skips_colours(self):
        text = emit_docs.tokens_md(self.model, "HEADER")
        self.assertIn("| `space.4` | dimension | 4px |", text)
        self.assertNotIn("`palette.a`", text)


class CoverageTest(unittest.TestCase):
    """Every resolved token reaches an output or a named omission (design-system-13)."""

    def _model(self, extra: dict):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        _write(d / "base.tokens.json", {"palette": {"$type": "color", "a": _color("#ffffff")}, **extra})
        _write(d / "light.tokens.json", {"color": {"$type": "color", "bg": {"$value": "{palette.a}"}}})
        _write(d / "dark.tokens.json", {"color": {"$type": "color", "bg": {"$value": "{palette.a}"}}})
        _write(
            d / "r.resolver.json",
            {
                "version": "2025.10",
                "sets": {"base": {"sources": [{"$ref": "base.tokens.json"}]}},
                "modifiers": {
                    "theme": {
                        "contexts": {"light": [{"$ref": "light.tokens.json"}], "dark": [{"$ref": "dark.tokens.json"}]},
                        "default": "light",
                    }
                },
                "resolutionOrder": [{"$ref": "#/sets/base"}, {"$ref": "#/modifiers/theme"}],
            },
        )
        return model.build(d / "r.resolver.json")

    def test_token_in_an_unknown_group_is_uncovered(self):
        m = self._model({"blur": {"$type": "dimension", "sm": {"$value": {"value": 4, "unit": "px"}}}})
        seen: set[str] = set()
        emit_dart.render(m, "HEADER", seen=seen)
        self.assertEqual(emit_dart.uncovered(m, seen), ["blur.sm"])
        self.assertEqual(emit_css.uncovered(m), [])

    def test_omitted_group_is_covered(self):
        m = self._model({"font": {"size": {"$type": "dimension", "12": {"$value": {"value": 12, "unit": "px"}}}}})
        seen: set[str] = set()
        emit_dart.render(m, "HEADER", seen=seen)
        self.assertEqual(emit_dart.uncovered(m, seen), [])

    def test_type_without_css_declarations_is_uncovered(self):
        m = self._model({"outline": {"$type": "strokeStyle", "dashed": {"$value": "dashed"}}})
        self.assertEqual(emit_css.uncovered(m), ["outline.dashed"])

    def test_opacity_group_becomes_ds_opacity(self):
        m = self._model({"opacity": {"$type": "number", "sending": {"$value": 0.85}}})
        seen: set[str] = set()
        text = emit_dart.render(m, "HEADER", seen=seen)
        self.assertIn("abstract final class DsOpacity {", text)
        self.assertIn("  static const double sending = 0.85;", text)
        self.assertEqual(emit_dart.uncovered(m, seen), [])

    def test_no_opacity_tokens_no_class(self):
        self.assertNotIn("DsOpacity", emit_dart.render(self._model({}), "HEADER"))


class CssTest(unittest.TestCase):
    def test_variable_name_drops_root_segment(self):
        self.assertEqual(emit_css.var_name("color.accent.$root"), "--ds-color-accent")
        self.assertEqual(emit_css.var_name("color.surface.sidebar-hover"), "--ds-color-surface-sidebar-hover")

    def test_font_family_quotes_named_families_only(self):
        self.assertEqual(
            emit_css.font_family(["Atkinson Hyperlegible Next", "system-ui", "sans-serif"]),
            '"Atkinson Hyperlegible Next", system-ui, sans-serif',
        )

    def test_translucent_colour_uses_rgb_with_alpha(self):
        self.assertEqual(emit_css.color_value("#08191c", 0.48), "rgb(8 25 28 / 0.48)")

    def test_cubic_bezier(self):
        self.assertEqual(emit_css.cubic([0.2, 0, 0, 1]), "cubic-bezier(0.2, 0, 0, 1)")


class DartTest(unittest.TestCase):
    def test_identifier_is_lower_camel_case_without_group_prefix(self):
        self.assertEqual(emit_dart.identifier("color.surface.sidebar-hover", drop="color"), "surfaceSidebarHover")
        self.assertEqual(emit_dart.identifier("palette.spruce.50", drop="palette"), "spruce50")

    def test_opaque_colour_literal(self):
        self.assertEqual(emit_dart.color_literal("#0c5450", 1.0), "Color(0xFF0C5450)")

    def test_translucent_colour_literal(self):
        self.assertEqual(emit_dart.color_literal("#08191c", 0.48), "Color(0x7A08191C)")


class MermaidTest(unittest.TestCase):
    def setUp(self):
        self.model = model.build(REPO_RESOLVER)

    def test_every_variable_is_the_light_theme_colour_of_its_token(self):
        cfg = emit_mermaid.config(self.model)
        self.assertEqual(cfg["theme"], "base")
        light = self.model.full["theme"]["light"]
        for name, path in emit_mermaid.THEME_VARIABLES.items():
            self.assertEqual(cfg["themeVariables"][name], light[path].hex, name)

    def test_dark_config_uses_the_same_variables_with_the_dark_theme_colours(self):
        cfg = emit_mermaid.config(self.model, "dark")
        self.assertEqual(cfg["theme"], "base")
        dark = self.model.full["theme"]["dark"]
        for name, path in emit_mermaid.THEME_VARIABLES.items():
            self.assertEqual(cfg["themeVariables"][name], dark[path].hex, name)
        light = emit_mermaid.config(self.model)["themeVariables"]
        self.assertEqual(cfg["themeVariables"].keys(), light.keys())

    def test_build_writes_a_light_and_a_dark_config(self):
        outputs, _ = tokens.generate()
        self.assertEqual(outputs[tokens.BUILD / "mermaid.config.json"], emit_mermaid.render(self.model))
        self.assertEqual(outputs[tokens.BUILD / "mermaid.dark.config.json"], emit_mermaid.render(self.model, "dark"))

    def test_font_is_the_sans_family_of_the_design_system(self):
        font = emit_mermaid.config(self.model)["themeVariables"]["fontFamily"]
        self.assertTrue(font.startswith('"Atkinson Hyperlegible Next", '), font)

    def test_site_css_has_one_block_per_colour_scheme(self):
        css = emit_mermaid.material_css(self.model, "HEADER")
        self.assertIn('[data-md-color-scheme="default"] {', css)
        self.assertIn('[data-md-color-scheme="slate"] {', css)
        dark = self.model.full["theme"]["dark"]["color.accent.bg"].hex
        self.assertIn(f"--md-primary-fg-color: {dark};", css.split("slate")[1])

    def test_unknown_token_is_an_error(self):
        original = dict(emit_mermaid.THEME_VARIABLES)
        emit_mermaid.THEME_VARIABLES["lineColor"] = "color.does.not-exist"
        try:
            with self.assertRaises(dtcg.TokenError):
                emit_mermaid.config(self.model)
        finally:
            emit_mermaid.THEME_VARIABLES.clear()
            emit_mermaid.THEME_VARIABLES.update(original)


class AccentOutputTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = model.build(ROOT / "design" / "tokens" / "theme.resolver.json")
        cls.rules = json.loads((ROOT / "design" / "design-rules.json").read_text(encoding="utf-8"))
        cls.variants = accents.derive(cls.model.full["theme"], cls.rules)
        member = cls.rules["accent_variants"]
        cls.others = [a for a in member["accents"] if a != member["default"]]

    def test_dart_has_accent_extension(self):
        text = emit_dart.render(self.model, "HEADER", self.variants, "spruce")
        self.assertIn("final class DsAccent extends ThemeExtension<DsAccent> {", text)
        for accent in self.others:
            for theme in ("light", "dark"):
                name = theme + accent[:1].upper() + accent[1:]
                self.assertEqual(text.count(f"  static const DsAccent {name} = DsAccent("), 1, name)
        self.assertIn("static DsAccent of(String key, Brightness brightness) {", text)
        self.assertIn("'loch' => dark ? darkLoch : lightLoch,", text)
        self.assertIn("_ => dark ? darkSpruce : lightSpruce,", text)
        for field in ("accentBg", "accentBgHover", "accentBgPressed", "accentFg", "accentSubtle"):
            self.assertIn(f"  final Color {field};", text)
        for field in ("textLink", "focusRing", "runRunning"):
            self.assertIn(f"  final Color {field};", text)
        self.assertIn("DsAccent copyWith({", text)
        self.assertIn("DsAccent lerp(covariant ThemeExtension<DsAccent>? other, double t) {", text)
        self.assertIn("  static const String defaultKey = 'spruce';", text)
        keys = ", ".join(f"'{a}'" for a in self.rules["accent_variants"]["accents"])
        self.assertIn(f"  static const List<String> keys = [{keys}];", text)

    def test_dart_colors_lack_the_swapped_roles(self):
        """A swapped role read from DsColors would stay on the default accent: it must not compile (#1450)."""
        text = emit_dart.render(self.model, "HEADER", self.variants, "spruce")
        colors = text.split("final class DsColors")[1].split("final class DsAccent")[0]
        for role in self.rules["accent_variants"]["roles"]:
            field = emit_dart.identifier(role, "color")
            self.assertNotIn(f"  final Color {field};", colors, role)
        self.assertIn("  final Color textPrimary;", colors)
        self.assertIn("  final Color focusRingOnSidebar;", colors)

    def test_every_token_lands_in_dart_or_the_omissions(self):
        seen: set[str] = set()
        emit_dart.render(self.model, "HEADER", self.variants, "spruce", seen)
        self.assertEqual(emit_dart.uncovered(self.model, seen), [])
        self.assertTrue(set(self.rules["accent_variants"]["roles"]) <= seen)
        self.assertNotIn("font.size.12", seen)
        self.assertEqual(emit_css.uncovered(self.model), [])

    def test_dart_category_table(self):
        text = emit_dart.render(self.model, "HEADER", self.variants, "spruce")
        self.assertIn("typedef DsCategoryRoles = ({Color chipBg, Color chipFg, Color fg, Color onSidebar});", text)
        self.assertIn("  DsCategoryRoles? category(String key) {", text)
        self.assertIn("      'moss' => (chipBg: categoryMossChipBg, chipFg: categoryMossChipFg,", text)

    def test_category_without_a_role_is_an_error(self):
        with self.assertRaises(ValueError):
            emit_dart.category_members(["color.category.a.fg", "color.category.a.chip-bg", "color.category.b.fg"])

    def test_css_accent_blocks(self):
        text = emit_css.render(self.model, "HEADER", self.variants, "spruce")
        self.assertNotIn('[data-accent="spruce"]', text)
        for accent in self.others:
            for theme in ("light", "dark"):
                swapped = {emit_css.var_name(role) for role, v in self.variants[(theme, accent)].items() if v.swapped}
                selector = re.escape(f'[data-accent="{accent}"][data-theme="{theme}"]')
                match = re.search(selector + r"[^{]*\{([^}]*)\}", text)
                self.assertIsNotNone(match, f"{accent} {theme}")
                names = set(re.findall(r"(--ds-[a-z0-9-]+):", match.group(1)))
                self.assertEqual(names, swapped, f"{accent} {theme}")
        self.assertIn('[data-accent="loch"]:not([data-theme])', text)
        self.assertIn("--ds-color-focus-ring:", text.split('[data-accent="loch"][data-theme="dark"]')[1].split("}")[0])

    def test_resolved_json_accents(self):
        data = json.loads(tokens._resolved_json(self.model, self.variants, "spruce"))
        section = data["accents"]
        self.assertEqual(section["default"], "spruce")
        self.assertEqual(list(section["variants"]), self.rules["accent_variants"]["accents"])
        loch = section["variants"]["loch"]["light"]["color.accent.bg"]
        self.assertEqual(set(loch), {"hex", "alias", "moved_from", "swapped"})
        self.assertTrue(loch["alias"].startswith("palette.loch."))
        ring = section["variants"]["loch"]["dark"]["color.focus.ring"]
        self.assertEqual((ring["alias"], ring["swapped"]), ("palette.loch.300", True))
        base = data["contexts"]["theme"]["light"]["color.accent.bg"]["value"]
        self.assertEqual(section["variants"]["spruce"]["light"]["color.accent.bg"]["hex"], base)


if __name__ == "__main__":
    unittest.main()
