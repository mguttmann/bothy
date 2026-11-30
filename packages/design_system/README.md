# design_system

The one place where the apps and the console get their look: the generated design tokens, the
theme built from them, the resolver from the personal settings to the theme inputs, the bundled
fonts, the semantic icons, the core components and the shared golden test setup.

Status: tokens, theme, fonts and golden setup (M4-04), icons (M4-05), core components (M4-07). Kind: Flutter package, a member of the
Dart workspace at the repository root (`resolution: workspace`, `publish_to: none`).

## What the package provides

| Symbol | Library | Content |
|---|---|---|
| `DsColors`, `DsAccent`, `DsElevation`, `DsDensity`, `DsMotion` | `design_system.dart` | generated `ThemeExtension` classes with one instance per context; the accent roles exist only in `DsAccent` (with `DsAccent.defaultKey` and `DsAccent.keys`), `DsColors.categoryKeys` and `DsColors.category(key)` give the category roles (`DsCategoryRoles`) |
| `DsPalette`, `DsSpace`, `DsRadius`, `DsBorderWidth`, `DsLayout`, `DsSize`, `DsIconSize`, `DsFonts`, `DsType`, `DsIcons` | `design_system.dart` | generated constants (`DsOpacity` too once the tokens have an `opacity` group) |
| `DsContext`, `DsThemeMode`, `DsDensityMode`, `DsMotionMode` | `design_system.dart` | the four theme inputs as a value type |
| `resolveDsContext`, `dsDefaultAccent` | `design_system.dart` | personal settings and system values to a `DsContext` (pure); `dsDefaultAccent` is the generated `DsAccent.defaultKey` |
| `buildDsTheme`, `dsTextStyle`, `DsNoTransitionsBuilder` | `design_system.dart` | `ThemeData` of a `DsContext`; a type role ready for rendering |
| `context.dsColors`, `dsAccent`, `dsDensity`, `dsMotion`, `dsElevation` | `design_system.dart` | accessors on `BuildContext`; a `StateError` naming the extension when the theme was not built with `buildDsTheme` |
| `DsThemeScope` | `design_system.dart` | applies a `DsContext` with `AnimatedTheme` (`motion.duration.fade`, zero under reduced motion) |
| `DsIcon`, `DsIconSizeRole`, `DsIconPlaceholder` | `design_system.dart` | a semantic icon of `DsIcons` at `icon.size.*`; see "Icons" |
| `DsIconAssets`, `dsSemanticIcons`, `dsIconPackage` | `design_system.dart` | generated asset lookup of the icons and the list of every semantic icon |
| `dsPumpIcons` | `testing.dart` | `pumpBeforeTest` of a golden with icons: pumps until every icon asset is loaded |
| `dsGoldenMatrix` | `testing.dart` | one alchemist `GoldenTestGroup` per theme, density, text scale and locale, with the default or a given instance accent; import it from tests only |
| `DsGoldenFileComparator`, `dsCiGoldenRegionLimit`, `dsCiGoldenStripWidth`, `dsCiGoldenLineLimit`, `dsCiGoldenChannelTolerance`, `dsCiGoldenFlatTolerance` | `testing.dart` | the golden comparator of the members with design-system goldens and its bounds; see "Golden tests" |
| `dsAccessibilityTests`, `dsA11yHost`, `dsA11yWindow` | `testing.dart` | the desktop accessibility tests of a screen (labels, tap targets, contrast) in a host window |
| `dsPhoneAccessibilityTests`, `dsPhoneA11yHost`, `dsPhoneA11yWindow`, `dsSemanticsSnapshot`, `dsExpectSemanticsSnapshot` | `testing.dart` | the same on a phone, and the semantics snapshot of a screen compared with its stored file |
| `dsSemanticsProblems`, `DsSemanticsProblem`, `dsExpectAccessible`, `DsDesktopTargetGuideline`, `dsDesktopTargetMin`, `DsTextContrastGuideline`, `dsTextContrastGuideline` | `testing.dart` | the semantics audit of a pumped screen and the guidelines it runs |

Widgets read colors, type, spacing and motion only from these classes (ADR 0030); no literal
size, color, duration or curve in widget code except `0`. Type roles only, never
`font.size.*`: take the text styles from `Theme.of(context).textTheme` or wrap a role with
`dsTextStyle(DsType.<role>)`, so the bundled font also resolves inside an app (see "Fonts").

## Components

The core components of docs/design/components.md (M4-07). Each takes a small immutable view
model of `lib/src/components/view_models.dart` (enums carry the codes of docs/spec/03 and an
`unknown` member; docs/DECISIONS.md D-M4-07-1), reads every text from `package:l10n`, performs no
I/O and reports actions through plain callbacks. Values of configuration keys are parameters;
the apps pass them from the app configuration (M4-08), this package holds no number of them.

| Widget | View model | Configuration parameters | components.md |
|---|---|---|---|
| `DsMessage` | `DsMessageData`, `DsMessageAction` | `collapseLines` (`ui.message_collapse_lines`); `isContinuation` computed by the caller from `ui.message_group_window` | 1 |
| `DsMarkdown` | the Markdown source, `DsAttachmentResolver` | none | 1 |
| `DsMarkdownDocument`, `DsMarkdown.block`, `DsMarkdown.document`, `DsTextSearch`, `dsCodeTokens` | a parsed document and its headings, the query and current match, the syntax runs of a code block | none | 1 (01 6.19, FEAT-markdown-viewer: one document rendered lazily block by block, search marks counted as drawn, links a caller activates, syntax colors of code blocks; `DsMessage` keeps the document of its content in its state and renders it whole with `DsMarkdown.document`, so label and renderer share one parse and a hover or focus change parses nothing) |
| `DsMarkdownCodeBlock`, `DsMarkdownQuoteBlock`, `DsClipboardScope` | `DsCopyData`, `DsClipboard`, `dsCodeBlockText`, `dsQuoteCopy`, `dsProseCopy`, `dsIsProseBlock` | none | 1 (01 6.12; item 7, F-KOPIER-FLIESSTEXT: "Copy as text" of a block without a language or with a text language joins the lines of a paragraph) |
| `DsCodeBlockScope`, `DsCodeLines` | the wrap choice of the device, its callback, `ui.code_block_collapse_lines` | none | 1 (01 6.14, M4-49: wrap by default with a hanging indent, the toggle "Wrap display" with a visible horizontal scrollbar, a long block collapsed with "Show all") |
| `DsSelectionJoin` | the separator of a container, `.table`, `.replace` | none | 1 (01 6.15, M4-50: the plain text of a selection over a message: blocks apart by an empty line, list items, table cells and code lines) |
| `DsListSelection`, `DsSelectableRow`, `DsSelectableContent` | the selected text for the app's menu | none | 1 (01 6.15, FIX-drag-select-autoscroll: one mouse selection over the rows of a scrolling list; a drag held beyond its edge scrolls it; `DsMessage.selectable` joins the content of a message, messages apart by an empty line in a copy; `separator` sets what joins rows, a line break for the raw view of a document) |
| `DsLiveBox`, `.collapsed`, `.mobile` | `DsRunData`, `DsStepData` | `visibleSteps` (`ui.livebox_visible_steps`), `announceMinInterval` (`a11y.live_announce_min_interval`) | 2 |
| `LiveAnnouncer` | run state and question ID | `minInterval` (`a11y.live_announce_min_interval`) | 2.4 |
| `DsToolChip` | `DsStepData` | none | 3 |
| `DsStatusLine` | the text | none | 4 |
| `DsTriggerStateIcon` | `DsTriggerState` and reason code | none | 5 |
| `DsThreadRow` | `DsThreadRowData`, `DsTagData` | none | 6 |
| `DsSpaceRow`, `DsChannelRow` | `DsSpaceRowData`, `DsChannelRowData` | none | 7 |
| `DsSidebarThreadRow`, `DsSidebarAllPostsRow`, `DsSidebarMoreRow` | `DsSidebarThreadRowData`, counters, hidden count | none | 7 |
| `DsChatStatusMark` (`DsChatStatus`, `dsChatStatusLabel`) | the state | none | 7 (01 6.17, M4-52) |
| `DsSidebarDraftRow` | the draft title, `DsDraftRowState` | none | 7 (01 6.8 item 8) |
| `dsChannelGlyph`, `dsChannelKindSentence`, `dsChannelKindName` | `DsChannelKind` and `projectBound` | none | 7 (01 6.8 item 11) |
| `DsMessageComponents`, `DsButton` | `DsComponentData`, `DsComponentItem`, `DsComponentHeader` | none | 8 |
| `DsComposer` | `DsComposerCommand`, `DsCommandOption` | `maxLines` (`ui.composer_max_lines`), `enterSends` (`composer.enter_sends`) | 9 |
| `DsSuggestionList` | `DsSuggestion` | none | 9 |
| `DsBillingBadge`, `DsCostText` | `DsBillingMode`, `DsCost` | none | 10 |
| `DsBanner` | `DsTone` and text | none | 2.1, 6.6 of 01 |
| `DsTappable`, `DsBadge`, `dsIsolate` | shared building blocks | none | "Common rules" |
| `DsDropdownField`, `DsMenuItem` | the options or the menu entry | none | "Common rules"; the required replacements of `DropdownMenu` and `MenuItemButton` |
| `DsAvatar`, `DsCollapsible` | the author of a message; content clipped to `ui.message_collapse_lines` with "Show more" | none | 1 |
| `DsFocusRing`, `DsKeyboardDismiss` | installed once around the app's navigator: the focus ring of controls without one, and the keyboard closing on a tap outside a text field and, on iOS and Android, on a drag of a list | none | "Common rules" |

Security rules held here: Markdown renders no HTML, loads no image and activates only `https`,
`http`, `mailto` and internal links (SEC-OUT-1, SEC-OUT-2; D-M4-07-2); foreign names are wrapped
in U+2068 and U+2069 for display, never in semantics labels (SEC-IN-4); origin badges for agent,
app, import and system (SEC-OUT-3); the card header comes only from `DsComponentHeader`
(SEC-OUT-4; D-M4-07-3). Tests: `test/components/` (one file per component plus
`guidelines_test.dart` for contrast, tap targets and labels), goldens in
`test/goldens/components/` built from the sheets in `sheets.dart`.

## Resolver

`resolveDsContext` (docs/spec/01-product.md 8 and 11; docs/DECISIONS.md D-M4-04-2):

| Input | Value | Result |
|---|---|---|
| `appearance.theme` | `light` / `dark` | that theme |
| | `system`, absent, unknown | `platformBrightness` |
| `appearance.density` | any, on a touch platform | `touch` |
| | `compact` (desktop) | `compact` |
| | `comfortable`, absent, unknown (desktop) | `comfortable` |
| `appearance.reduce_motion` | `on` | `reduced` |
| | `off` | `full` |
| | `system`, absent, unknown | `reduced` when the platform asks for reduced motion, else `full` |
| accent (`branding.accent_color`) | a key of `DsAccent` | that key |
| | absent, unknown | `spruce` |

## Color scheme mapping

`buildDsTheme` maps the tokens into the Material `ColorScheme` (docs/DECISIONS.md D-M4-04-3);
accent roles come from `DsAccent` of the context's accent and brightness, all others from
`DsColors` of the theme.

| `ColorScheme` | Token |
|---|---|
| `primary` | `color.accent.bg` (`DsAccent.accentBg`) |
| `onPrimary` | `color.text.on-accent` |
| `primaryContainer` | `color.accent.subtle` (`DsAccent.accentSubtle`) |
| `onPrimaryContainer`, `secondary` | `color.accent.fg` (`DsAccent.accentFg`) |
| `onSecondary` | `color.surface.canvas` |
| `secondaryContainer` | `color.surface.selected` |
| `onSecondaryContainer`, `onSurface` | `color.text.primary` |
| `tertiary` / `onTertiary` | `color.info.bg` / `color.info.on-bg` |
| `error` / `onError` | `color.danger.bg` / `color.danger.on-bg` |
| `errorContainer` / `onErrorContainer` | `color.danger.subtle` / `color.danger.fg` |
| `surface`, `surfaceTint` | `color.surface.canvas` |
| `onSurfaceVariant` | `color.text.secondary` |
| `surfaceContainerLowest` | `color.surface.sunken` |
| `surfaceContainerLow` | `color.surface.list` |
| `surfaceContainer`, `surfaceContainerHigh` | `color.surface.raised` |
| `surfaceContainerHighest` | `color.surface.overlay` |
| `outline` / `outlineVariant` | `color.border.control` / `color.border.subtle` |
| `shadow` / `scrim` | `color.shadow` / `color.scrim` |
| `inverseSurface` / `onInverseSurface` | `color.text.primary` / `color.surface.canvas` |
| `inversePrimary` | `color.accent.subtle` |

`outline` is the edge that carries a Material control (the ring and the thumb of a switch that
is off, the underline or the border of a text field that is not filled, also of a dropdown, and
the border of a segmented button), so it is the control border with at least 3:1 on the
surfaces (WCAG 1.4.11); `test/theme/control_outline_contrast_test.dart` measures it on the
rendered widgets. `outlineVariant` and `dividerColor` stay decoration
(docs/decisions.d/AUD-pkg-design-system-01.md).

Further theme fields: `scaffoldBackgroundColor` and `canvasColor` `color.surface.canvas`,
`dividerColor` `color.border.subtle`, `hoverColor` `color.surface.hover`, `focusColor` and the
focus ring of filled, elevated, text and outlined buttons `color.focus.ring`
(`DsAccent.focusRing`) with `border-width.focus` (focus is always visible,
docs/design/components.md); a focused input shows the caret and an outline of
`border-width.hairline` in `color.focus.ring`, not the thick ring; outlined buttons otherwise `color.border.control` with
`border-width.hairline`. `visualDensity`: `comfortable` gives `VisualDensity.comfortable`,
`compact` `VisualDensity.compact`, `touch` `VisualDensity.standard`. Text theme: display roles
`type.display`; headline and `titleLarge` `type.title`; `titleMedium` `type.heading`;
`titleSmall`, `labelLarge` and `labelMedium` `type.label`; `bodyLarge` and `bodyMedium`
`type.body`; `bodySmall` `type.body-sm`; `labelSmall` `type.caption`; colored with
`color.text.primary`. Under reduced motion every platform uses `DsNoTransitionsBuilder`.

## Fonts

`fonts/` holds the variable TTF files of Atkinson Hyperlegible Next and Mono (upright and italic,
axis `wght`) and the OFL text of each family; `fonts/MANIFEST.json` records source, commit,
SHA-256 and license per file, and `test/fonts_test.dart` checks them (docs/DECISIONS.md
D-M4-04-4, docs/quality/licenses.md "Bundled fonts"). Inside this package the families resolve
under their plain names; an app that depends on the package registers them as
`packages/design_system/<family>`, which `dsTextStyle` puts in front of the fallback list.

Weight: the engine drives the `wght` axis from `TextStyle.fontWeight`, so set a weight the usual
way, also after `dsTextStyle` (`dsTextStyle(DsType.body).copyWith(fontWeight: FontWeight.w700)`)
or on a `Text` below the theme. Never add `FontVariation.weight` (`fontVariations` with `wght`)
to a style: it wins over every later `fontWeight` and keeps the text at one weight
(`test/theme/font_weight_test.dart` measures the laid out glyphs;
docs/decisions.d/AUD-pkg-design-system-01.md).

To move to a newer upstream state: download the four files from `fonts/variable/` and `OFL.txt`
of both repositories at the new commit, store them under the names of `fonts/`, update
`fonts/MANIFEST.json` (source, commit, `sha256`, `bytes`) and run the tests. Every file stays below
`repo.max_file_kb`.

## Icons

`DsIcon(DsIcons.<name>, label: ...)` draws a semantic icon; the glyph and its weight come from
`design/tokens/icon.tokens.json`, never from a Phosphor name in widget code
(docs/design/icons.md "Rules"). `filled: true` draws the `fill` form (active, reached state);
`size` is `DsIconSizeRole.sm`, `md` (default) or `lg`; the color defaults to
`color.text.primary`. Every icon needs a non-empty `label` (read by the screen reader as an
image) or `decorative: true` (excluded from semantics); otherwise the constructor throws an
`ArgumentError`. `trigger.working`, `run.running` and `state.reconnecting` rotate once per
`motion.duration.pulse` in full motion and stand still in reduced motion.

The assets are generated (docs/design/icons.md "Integration (M4-05)"): `assets/icons/<weight>/<glyph>.vec`
compiled from the vendored Phosphor SVGs by `uv run tools/design-tokens/tokens.py icons` (also
part of `build`), with `assets/icons/LICENSE` (Phosphor, MIT) and `assets/icons/MANIFEST.json`
(source and asset SHA-256, total size). Never edit them; a new icon is a change in
`icon.tokens.json`, then `tokens.py vendor` when its SVG is not vendored yet, then `build`.
`test/icons_complete_test.dart` checks that every semantic and space icon resolves and the
golden `test/goldens/icons_test.dart` shows every semantic icon in its mapped weight and in fill.

## Tokens

`lib/src/generated/design_tokens.g.dart` is generated: never edit it. Change `design/tokens/` and
run `uv run tools/design-tokens/tokens.py build` from the repository root, which writes this copy
and `design/build/dart/design_tokens.g.dart` with the same bytes; `make tokens` fails when they
differ (docs/DECISIONS.md D-M4-04-1).

## Golden tests

`test/flutter_test_config.dart` loads the bundled fonts and configures alchemist: CI goldens
(text as blocks, Ahem) run on every machine; platform goldens with the real fonts run only on
macOS (docs/spec/15-client-architecture.md 20). Golden tests live in `test/goldens/`, their
images in `test/goldens/ci/` and `test/goldens/macos/`. Another member copies the same
`flutter_test_config.dart`, keeps `alchemist` as a dev dependency and builds its matrix with
`dsGoldenMatrix` (docs/DECISIONS.md D-M4-04-5). In the tests of another member the text of the
design system is drawn in the test font of `flutter test`, as blocks, also in its platform
goldens: the roles name the plain font family, which resolves only in this package
(docs/decisions.d/AUD-pkg-design-system-01.md AUD-DS1/5). No CI job compares a platform golden
(docs/spec/15-client-architecture.md 20).

`DsGoldenFileComparator` compares a CI golden (a file under `ci/`) with three bounds: a pixel at
an edge of the golden (one of its eight neighbours differs) counts as different only when one
color channel differs by more than `dsCiGoldenChannelTolerance`, a pixel in a flat area already
when one differs by more than `dsCiGoldenFlatTolerance`, and the image passes while no connected
region (8-connected) of differing pixels has more than `dsCiGoldenRegionLimit` pixels, except a strip
(short side at most `dsCiGoldenStripWidth`) whose long side is at most `dsCiGoldenLineLimit` (the
end of a text block that the Linux runner draws a few pixels wider); a failing CI golden prints the size and the
place of that region, because the runner keeps no image. The bound
is absolute, not a share of the image: scattered anti-aliasing noise passes on every sheet, a
removed status dot or icon fails on the largest one as on the smallest, and a surface that moves
to a close token fails. A platform golden must match exactly.

Regenerate goldens after an intended visual change with
`flutter test --update-goldens` in the package folder. Platform goldens are updated only on
macOS; on another system the command rewrites only the CI goldens.

## Dependencies

Allowed members (docs/spec/15-client-architecture.md, 3.1; `tools/arch-check/rules.yaml`): `l10n`, `domain` (arrows of the diagram).
Every other member is out of reach; `make arch` fails on a dependency or an import of it.
External: `markdown` (BSD-3-Clause) parses message Markdown into an AST, rendered by the own
widgets of `DsMarkdown` (docs/DECISIONS.md D-M4-07-2); `vector_graphics` (BSD-3-Clause) renders
the icons. Dev dependencies: `alchemist` (MIT) and `flutter_test` (SDK) for the tests and for the
test support library `testing.dart` (`dsGoldenMatrix` returns an alchemist `GoldenTestGroup`,
`dsPumpIcons` takes a `WidgetTester`); `crypto` for the font check; `vector_graphics_compiler`
(BSD-3-Clause), which `tokens.py icons` runs from the workspace lock.

`testing.dart` and `lib/src/testing/` import the two test packages although they are dev
dependencies (the files ignore the lint `depend_on_referenced_packages`): only the folders
`test` and `integration_test` of a member may import the library (`make arch`, rule 10), the
workspace has one resolution, so the imports resolve for every member, and an app that depends
on this package gets no test package into its dependencies and no font of alchemist into its
bundle (`test/dependencies_test.dart`, docs/decisions.d/AUD-pkg-design-system-01.md).

Further rules checked by `make arch`:

- no native source (rule 4).

## Layout

| Path | Content |
|---|---|
| `lib/design_system.dart` | the public library; every public symbol has a doc comment (`make lint`, `public_member_api_docs`) |
| `lib/testing.dart` | golden helpers for tests of every member |
| `lib/src/generated/` | the generated token copy and icon lookup (no doc lint, no format check, no coverage) |
| `lib/src/icons/` | `DsIcon` |
| `lib/src/components/` | the core components, their view models and the Markdown renderer |
| `assets/icons/` | generated icon assets, Phosphor MIT text, `MANIFEST.json` |
| `lib/src/theme/` | context, resolver, theme builder, scope widget |
| `fonts/` | bundled font files, OFL texts, `MANIFEST.json` |
| `test/` | tests, run by `make test` with coverage (`quality.coverage.dart_min_percent`) |

Run from the repository root: `make lint test coverage arch COMPONENTS=apps`. The API pages
come from `make docs` ([Dart API reference](../../docs/reference/dart-api.md)).
