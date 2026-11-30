# tools/design-tokens

Generator of the design system. Reads `design/tokens/` (W3C Design Tokens Format Module 2025.10 and
Resolver Module 2025.10), checks contrast and palette guards and writes all outputs. Decision
and reasons: ADR 0030. Design: [docs/design/README.md](../../docs/design/README.md).

Python standard library only; `uv` provides the Python version (PEP 723 in the header of `tokens.py`).
No package dependency, so that the gate runs without a network and without a supply chain. The one exception is
the icon build: it runs `dart run vector_graphics_compiler` in `packages/design_system`, from the
workspace lock and without a network once `flutter pub get` has run, so `build`, `check`, `icons`
and the tests need the pinned Flutter SDK on `PATH` (R-QA-02). `DS_ICON_COMPILER_DIR` names
another package directory for the compiler; the gate tests set it, because they check a copy of
the tree without a resolved workspace.

## Commands

From the root directory of the repository:

| Command | Effect |
|---|---|
| `uv run tools/design-tokens/tokens.py build` | Check the gates, then write all outputs. Exit 1 on a violation, nothing is written. |
| `uv run tools/design-tokens/tokens.py check` | Check the gates and compare; exit 1 if a generated file does not match the source. For the local gate and CI. |
| `uv run tools/design-tokens/tokens.py previews [--view NAME]` | PNG previews to `docs/design/previews/` with the Playwright CLI (`npx`, pinned version in `tokens.py`). Needs Node and an installed Chromium. Not part of `check`, because pixels differ per machine. `--view` (repeatable: `palette`, `layout`, `components`, `mobile`, `terminal`, `viz`) renders only these views and leaves the other images unchanged. |
| `uv run tools/design-tokens/tokens.py icons` | Only the icon assets of `packages/design_system` (see "Icon assets"); `build` writes them too. |
| `uv run tools/design-tokens/tokens.py vendor --phosphor DIR [--sans DIR --mono DIR]` | Copy the used Phosphor SVGs (every mapped glyph in its weight and in `fill`, every space icon in `regular`) and, when `--sans` and `--mono` are given, the fonts to `vendor/` (text files with LF), and write `vendor/MANIFEST.json` with the SHA-256 of the stored bytes. Without the font options `vendor/fonts/` stays as it is. |
| `make tokens` | The gate (part of `make gates`): calls `make -C tools/design-tokens check`, that is the tests under `tests/` and then `tokens.py check`, both in the pinned environment `tools/`. |
| `make lint`, `make fmt-check` | ruff with the configuration `ruff.toml` of this folder, plus bandit. |

Additional schema check against the official JSON schemas of the DTCG (needs a network for the first
download):

```bash
uv run --project tools --locked check-jsonschema --schemafile https://www.designtokens.org/schemas/2025.10/format.json design/tokens/*.tokens.json
uv run --project tools --locked check-jsonschema --schemafile https://www.designtokens.org/schemas/2025.10/resolver.json design/tokens/theme.resolver.json
```

## Outputs

| File | Content |
|---|---|
| `design/build/tokens.css` | CSS variables `--ds-*`; theme via `data-theme` or `prefers-color-scheme`, density via `data-density`, motion via `data-motion` or `prefers-reduced-motion`; instance accent over `data-accent="<key>"` on the same element as `data-theme` (only the swapped variables, per non-default accent and theme) |
| `design/build/dart/design_tokens.g.dart` | `DsPalette`, `DsColors`, `DsAccent`, `DsElevation`, `DsDensity`, `DsMotion` (each a `ThemeExtension` with instances per context; `DsAccent` with one constant per theme and accent, `DsAccent.of(key, brightness)` (an unknown key gives the default), `DsAccent.defaultKey` and `DsAccent.keys` from `accent_variants`; `DsColors` has no field for the roles that `accent_variants` swaps, so reading one from it does not compile, and carries the category table `DsColors.categoryKeys` and `category(key)` (a `DsCategoryRoles` record of `color.category.<key>.*`)), `DsSpace`, `DsRadius`, `DsBorderWidth`, `DsLayout`, `DsSize`, `DsOpacity` (only when the group `opacity` has tokens), `DsIconSize`, `DsFonts`, `DsType`, `DsIcons` |
| `packages/design_system/lib/src/generated/design_tokens.g.dart` | the same bytes as `design/build/dart/design_tokens.g.dart`: the package copy, because a package may not import a file outside its folder; `check` reports it as stale when it differs (docs/DECISIONS.md D-M4-04-1) |
| `design/build/tokens.resolved.json` | all tokens resolved, per context, plus the icon mapping and the allowed space icons; member `accents`: default and, per accent and theme, every accent role with `hex`, `alias`, `moved_from` and `swapped` |
| `design/build/ts/tokens.gen.ts` | plain TypeScript without imports for the Grafana panel plugin (M7-25): `light` and `dark` with every colour role of the themes (the roles of `DsColors` and the accent roles with their default values, nested by role, keys camelCase, numeric segments as numeric keys: `color.accent.bg-hover` is `light.accent.bgHover`, `color.viz.series.1` is `light.viz.series[1]`), hex strings as in `tokens.resolved.json` (translucent roles as `{ hex, alpha }`), the type `Theme` that `dark` must satisfy, `fonts` (families with fallbacks), `sizes` (font sizes in px) and `radii` (px); every object `as const` |
| `design/build/ts/fonts/` | byte-identical copies of every file under `vendor/fonts/`: the WOFF2 files of Atkinson Hyperlegible Next and Mono and their SIL Open Font License texts (`<family>.OFL.txt`) |
| `design/build/preview.html` | standalone preview with embedded fonts and icons; every value it shows besides the tokens is sample data of `tokenkit/emit_preview.py` (the target of the delivery chart too), so it reads no file outside the token sources and `vendor/` |
| `design/build/mermaid.config.json`, `design/build/mermaid.dark.config.json` | Mermaid theme `base` with the colors and the font of the light and of the dark theme (one variable map, `tokenkit/emit_mermaid.py`); `make diagrams` renders every diagram with the light file and every `.mmd` file a second time with the dark one, and checks their contrast |
| `design/build/README.md` | note "generated" |
| `packages/design_system/assets/icons/<weight>/<glyph>.vec`, `LICENSE`, `MANIFEST.json`, `packages/design_system/lib/src/generated/ds_icon_assets.g.dart` | the icon assets (see "Icon assets") |
| `docs/design/palette.md`, `contrast.md`, `tokens.md` | generated docs |

The Dart file is not `dart format`-formatted; as generated code the package copy is outside the
format check, the doc and style lint and coverage (docs/DECISIONS.md D-M4-01-4). It compiles
against the real Flutter SDK (3.47.7): `packages/design_system` exports it, `flutter analyze`
analyzes its users and `flutter test` compiles it (M4-04).

## Gates

1. **DTCG structure:** names, types (all types of the specification except `gradient`),
   aliases, cycles, values per type; colors outside the sRGB gamut are rejected.
2. **Contrast:** every pairing from `design/design-rules.json` in every theme; thresholds
   `text` 4.5, `large-text` 3, `ui` 3 (WCAG 2.2 SC 1.4.3 and 1.4.11). Luminance per WCAG with the
   threshold 0.04045 of the sRGB standard (https://www.w3.org/WAI/GL/wiki/Relative_luminance, retrieved
   2026-10-10).
   Accent variants (`tokenkit/accents.py`, member `accent_variants` of
   `design/design-rules.json`): for every allowed accent and theme, each role that aliases a step
   of the default scale takes the same step of the chosen scale (nearest step by number if it is
   missing); a step that fails a pairing moves along the scale towards more contrast. Every
   pairing that contains a swapped role is checked per accent and theme with the same
   thresholds; a variant below them, or a scale without a passing step, fails `build` and `check`.
   An invalid member (default not an accent, accent not a scale, role missing) is an error (exit 2).
3. **Color vision deficiency** (`tokenkit/cvd.py`, members `cvd_min_delta_e_ok` and `cvd_pairs`
   of `design/design-rules.json`): every listed pair is simulated for protanopia, deuteranopia and
   tritanopia in each theme with the matrices of Machado, Oliveira and Fernandes 2009 at severity
   1.0 (decode sRGB, multiply in linear sRGB, clip to [0, 1], encode), and the OKLab distance
   (`delta_e_ok`) of the two simulated colours must reach `cvd_min_delta_e_ok`; the value, its
   source and its reason stand next to it in the rules file. The pairs: adjacent chart series in
   the fixed order of components.md section 11 (`sequence`, with `wrap` for series 8 with series
   1) and the traffic light pairs of `color.success.fg`, `color.warning.fg` and
   `color.danger.fg` (`pairs`). A failure reads
   `gate: [light, deuteranopia] color.viz.series.3 and color.viz.series.4: deltaE_ok <distance> < <minimum> (<hex a> and <hex b>, simulated <hex> and <hex>)`:
   theme, deficiency, both roles, the measured distance, the minimum, the source colours and what
   they look like under the simulation. Fix it by moving one of the two roles along its scale
   (lightness first, so the hue order stays recognisable) and keep the contrast pairings green.
   An unknown role or deficiency is an error of the rules file (exit 2). `contrast.md` lists every
   row in the section "Color vision deficiency", `tokens.resolved.json` in the member `cvd`.
   The accents of M4-03 swap none of these roles, so the check runs once per theme (a test holds
   this).
4. **Palette guards:** forbidden reference colors (OKLab distance), forbidden hue ranges,
   minimum chroma for neutrals. Rules and sources are in `design/design-rules.json`.
5. **Freshness:** `check` compares every generated file byte for byte.
   The font copies under `design/build/ts/fonts/` are compared with `vendor/fonts/` byte for
   byte; a missing copy (font or licence), a changed copy or a file that is no copy fails as
   `stale:`, and `build` removes such a file. A vendored font without its `<family>.OFL.txt` is an
   error (exit 2). The target `ts` of the Makefile (part of `check`) then compiles
   `tokens.gen.ts` with `tsc --strict --noEmit` (TypeScript 5.9.3 of
   `sdk/typescript/package-lock.json`, installed by `make bootstrap-ci`; without it the target
   fails with a hint).
6. **Coverage:** every resolved token path lands in a CSS variable and in a Dart member;
   `font.size.*`, `font.weight.*` and `font.tracking.*` are named in `emit_dart.OMITTED` because
   they are folded into the type roles of `DsType`. A token of a type the CSS emitter does not
   know (`border`, `strokeStyle`, `transition`) fails as `gate: <path>: no CSS variable ...`, a
   token in a group the Dart emitter does not know as
   `gate: <path>: in no Dart member and not in emit_dart.OMITTED`; give it an output or name it
   in the omission list with its reason.
7. **Provenance:** `check` compares every file under `vendor/fonts/` and `vendor/phosphor/` with its
   SHA-256 in `vendor/MANIFEST.json`; a missing, extra or changed file fails.

## Deliberate limitations

- The tool supports the subset of the specification that the design system uses. It rejects
  `$extends` and JSON Pointer `$ref` in token files with an error instead of silently
  skipping them.
- Color spaces: `oklch` and `srgb` are computed; other color spaces need `hex` as a fallback.
- A token may depend on only one modifier; otherwise `build` aborts (the outputs would not be
  unambiguous).
- The instance accent is no resolver modifier: an accent role always depends on the theme as
  well, which the rule above forbids. The variants are derived from the theme contexts and written
  as the separate extension `DsAccent` and separate CSS blocks.

## Icon assets

`tokenkit/icon_assets.py` reads `ds.icons` of the resolved model and builds every mapped glyph in
its mapped weight and in `fill`, and every space icon in `regular`, sorted by `<weight>/<glyph>`:
`assets/icons/<weight>/<glyph>.vec` compiled by `vector_graphics_compiler` (one call for all SVGs;
the mask, clip and overdraw optimizers are off, so the output needs no native library and is the
same on every host), the lookup `lib/src/generated/ds_icon_assets.g.dart` (`DsIconAssets`,
`dsSemanticIcons`), `assets/icons/LICENSE` and `assets/icons/MANIFEST.json` (package, compiler
version, SHA-256 of every source and asset, `total_bytes`). `check` builds them in memory and
reports every asset that differs byte for byte, is missing or is not generated (an extra file
under `assets/icons/`) as `stale:`; a mapped glyph without its SVG fails `build`, `check` and
`icons` with exit 2 and names the semantic name, the glyph and the weight. The choice of vectors
over an icon font: docs/design/icons.md "Integration (M4-05)", docs/DECISIONS.md D-M4-05-1.

## vendor/

Embedded files for the preview and the docs, with provenance and SHA-256 in `vendor/MANIFEST.json`:
Atkinson Hyperlegible Next and Mono (WOFF2, subsets latin and latin-ext, SIL Open Font License
1.1, license texts next to them) and the used Phosphor SVGs (MIT, `vendor/phosphor/LICENSE`).
Renew: fetch the packages `@fontsource-variable/atkinson-hyperlegible-next`,
`@fontsource-variable/atkinson-hyperlegible-mono` and `@phosphor-icons/core` in the version from
`MANIFEST.json` with `npm pack`, unpack them and call `tokens.py vendor`.
