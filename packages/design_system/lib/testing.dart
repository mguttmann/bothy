// SPDX-License-Identifier: Apache-2.0

// Test support (tools/arch-check rule 10): only test folders import this library, so its test
// packages are dev dependencies of the package and never reach an app (pubspec.yaml).
// ignore_for_file: depend_on_referenced_packages

/// Golden test helpers shared by every member that renders design-system widgets.
///
/// Import it only from tests: `import 'package:design_system/testing.dart';`. The golden
/// setup itself (fonts, `AlchemistConfig`) lives in each member's `test/flutter_test_config.dart`
/// (docs/DECISIONS.md D-M4-04-5).
library;

import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:alchemist/alchemist.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

import 'design_system.dart';

export 'src/testing/a11y_screen.dart';
export 'src/testing/phone_a11y_screen.dart';
export 'src/testing/semantics_audit.dart';

/// Largest number of differing pixels in one connected region with which a CI golden still
/// passes (8-connected; a pixel differs beyond [dsCiGoldenChannelTolerance] at an edge or
/// beyond [dsCiGoldenFlatTolerance] in a flat area).
///
/// CI goldens recorded on macOS differ on the Linux runner at anti-aliased edges: single pixels
/// scattered along borders and icons, and the ends of text blocks, which
/// [dsCiGoldenStripWidth] and [dsCiGoldenLineLimit] allow. The bound is absolute, so it does not grow with the sheet: a removed
/// 8 px status dot (about 50 pixels) or 16 px icon fails on the largest sheet as on the
/// smallest, while any amount of scattered edge noise passes (design-system-9).
const int dsCiGoldenRegionLimit = 32;

/// Widest short side of a differing region that counts as a strip: the end of a text block
/// that the Linux runner draws a few pixels wider or narrower than macOS.
///
/// Text drawn as blocks (Ahem) ends up to a few pixels apart on the Linux runner: a scenario
/// label one column wider (22 pixels, FIX-KD/4), a block at text scale 2 one column wider
/// (about 52 pixels) and the end of a label in a chip 5 pixels wider (48 pixels in a box of 5 by
/// 21). A removed 8 px status dot or 16 px icon is wider than a strip and still fails by
/// [dsCiGoldenRegionLimit].
const int dsCiGoldenStripWidth = 6;

/// Longest long side of a strip (a region whose short side is at most [dsCiGoldenStripWidth])
/// with which a CI golden still passes: as high as a line of text at text scale 2 with margin.
/// A removed divider or border is longer and still fails.
const int dsCiGoldenLineLimit = 80;

/// Largest difference of one color channel (0 to 255) at which two pixels at an edge still
/// count as equal in [DsGoldenFileComparator]; an edge pixel is one whose golden differs from
/// one of its eight neighbours.
///
/// Hosts rasterize anti-aliased edges, icons and borders slightly differently: CI goldens
/// recorded on macOS differ on the Linux runner in many pixels, nearly all by a few steps of
/// one channel. The bound stays below the closest token pairs of the dark theme (a subtle
/// border on a raised surface differs by 9 steps); a background that differs from its
/// neighbour by less still fails the exact platform golden on macOS (docs/DECISIONS.md PL/5).
const int dsCiGoldenChannelTolerance = 8;

/// Largest difference of one color channel at which two pixels in a flat area (a golden pixel
/// equal to its eight neighbours) still count as equal.
///
/// A flat area has no anti-aliasing, so a surface that changes to a close token (light canvas
/// against raised surface differ by 6 steps) is a difference, not noise.
const int dsCiGoldenFlatTolerance = 2;

/// Golden comparator of the members with design-system goldens. A CI golden (a file under
/// `ci/`, the path of D-M4-04-5) passes while no connected region of differing pixels has more
/// than [dsCiGoldenRegionLimit] pixels, except a strip (short side at most
/// [dsCiGoldenStripWidth]) whose long side is at most [dsCiGoldenLineLimit]; a pixel differs
/// when one channel differs by more than [dsCiGoldenChannelTolerance] at an edge of the golden
/// or by more than [dsCiGoldenFlatTolerance] in a flat area, and a failing CI golden prints the
/// size and place of the region. A platform golden must match exactly, as it is recorded and
/// compared on macOS only. A different size always fails.
///
/// Install it in `test/flutter_test_config.dart` and pass no `diffThreshold` to alchemist,
/// which then keeps this comparator (docs/DECISIONS.md PL/5).
///
/// ```dart
/// goldenFileComparator = DsGoldenFileComparator(
///     (goldenFileComparator as LocalFileComparator).basedir.resolve('test.dart'));
/// ```
class DsGoldenFileComparator extends LocalFileComparator {
  /// Compares against the golden files next to [testFile].
  DsGoldenFileComparator(super.testFile);

  @override
  Future<bool> compare(Uint8List imageBytes, Uri golden) async {
    final goldenBytes = await getGoldenBytes(golden);
    final ci = golden.pathSegments.first == 'ci';
    if (ci) {
      final worst = await _worstRegion(imageBytes, goldenBytes);
      if (worst == null) return true;
      // The runner keeps no image of a failed CI golden; the region says where to look.
      debugPrint('DsGoldenFileComparator: ${golden.path}: $worst');
    }
    final result = await GoldenFileComparator.compareLists(
      imageBytes,
      goldenBytes,
    );
    if (result.passed) {
      return true;
    }
    await generateFailureOutput(result, golden, basedir);
    return false;
  }

  /// The first region of differing pixels beyond the bounds, as a description (size, bounding
  /// box), or null when the CI golden passes; a different size is a region too.
  static Future<String?> _worstRegion(Uint8List a, List<int> b) async {
    final first = await _decode(a);
    final second = await _decode(Uint8List.fromList(b));
    try {
      if (first.width != second.width || first.height != second.height) {
        return 'size ${first.width}x${first.height} against '
            '${second.width}x${second.height}';
      }
      final pa = (await first.toByteData())!.buffer.asUint8List();
      final pb = (await second.toByteData())!.buffer.asUint8List();
      return _failingRegion(
        _differing(pa, pb, first.width, first.height),
        first.width,
        first.height,
      );
    } finally {
      first.dispose();
      second.dispose();
    }
  }

  /// One byte per pixel, 1 where [image] differs from [golden] (RGBA rows of [width]).
  static Uint8List _differing(
    Uint8List image,
    Uint8List golden,
    int width,
    int height,
  ) {
    final words = golden.buffer.asUint32List(
      golden.offsetInBytes,
      golden.lengthInBytes ~/ 4,
    );
    final out = Uint8List(width * height);
    for (var y = 0; y < height; y++) {
      for (var x = 0; x < width; x++) {
        final p = y * width + x;
        var diff = 0;
        for (var c = 0; c < 4; c++) {
          final d = (image[p * 4 + c] - golden[p * 4 + c]).abs();
          if (d > diff) diff = d;
        }
        if (diff <= dsCiGoldenFlatTolerance) continue;
        if (diff > dsCiGoldenChannelTolerance ||
            _flat(words, width, height, x, y)) {
          out[p] = 1;
        }
      }
    }
    return out;
  }

  /// Whether the golden pixel at [x], [y] equals its eight neighbours inside the image.
  static bool _flat(Uint32List words, int width, int height, int x, int y) {
    final centre = words[y * width + x];
    for (var dy = -1; dy <= 1; dy++) {
      final ny = y + dy;
      if (ny < 0 || ny >= height) continue;
      for (var dx = -1; dx <= 1; dx++) {
        final nx = x + dx;
        if (nx < 0 || nx >= width) continue;
        if (words[ny * width + nx] != centre) return false;
      }
    }
    return true;
  }

  /// The first 8-connected region of [mask] beyond the bounds, described by its size and
  /// bounding box, or null: a region passes with at most [dsCiGoldenRegionLimit] pixels, a strip
  /// (short side at most [dsCiGoldenStripWidth]) while its long side is at most
  /// [dsCiGoldenLineLimit].
  static String? _failingRegion(Uint8List mask, int width, int height) {
    final stack = <int>[];
    for (var start = 0; start < mask.length; start++) {
      if (mask[start] != 1) continue;
      mask[start] = 2;
      stack.add(start);
      var size = 0;
      var x0 = width, y0 = height, x1 = -1, y1 = -1;
      while (stack.isNotEmpty) {
        final p = stack.removeLast();
        size++;
        final x = p % width;
        final y = p ~/ width;
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
        if (y < y0) y0 = y;
        if (y > y1) y1 = y;
        for (var dy = -1; dy <= 1; dy++) {
          final ny = y + dy;
          if (ny < 0 || ny >= height) continue;
          for (var dx = -1; dx <= 1; dx++) {
            final nx = x + dx;
            if (nx < 0 || nx >= width) continue;
            final q = ny * width + nx;
            if (mask[q] == 1) {
              mask[q] = 2;
              stack.add(q);
            }
          }
        }
      }
      final w = x1 - x0 + 1;
      final h = y1 - y0 + 1;
      final strip = (w < h ? w : h) <= dsCiGoldenStripWidth;
      final long = w > h ? w : h;
      if (strip ? long > dsCiGoldenLineLimit : size > dsCiGoldenRegionLimit) {
        return '${strip ? 'strip' : 'region'} of $size differing pixels, ${w}x$h '
            '(limits: region $dsCiGoldenRegionLimit pixels, strip $dsCiGoldenLineLimit long) '
            'at x $x0 to $x1, y $y0 to $y1';
      }
    }
    return null;
  }

  static Future<ui.Image> _decode(Uint8List bytes) async {
    final codec = await ui.instantiateImageCodec(bytes);
    try {
      return (await codec.getNextFrame()).image;
    } finally {
      codec.dispose();
    }
  }
}

/// The font family alchemist sets on the ambient theme for CI goldens (obscured text).
const String _obscuredFontFamily = 'Ahem';

/// Builds one alchemist [GoldenTestGroup] with a scenario per combination of [themes],
/// [densities], [textScales] and [locales].
///
/// Each scenario wraps `builder()` in the given [Locale], a [MediaQuery] with
/// `TextScaler.linear(scale)` and a [DsThemeScope] (reduced motion, so a golden never
/// captures a frame of a transition; the instance [accent], by default [dsDefaultAccent]) on a
/// `color.surface.canvas` background.
/// The scenario name is `<theme> <density> x<scale> <locale>`.
///
/// Parameters: [name] is the group's label in failure messages; [builder] creates a fresh
/// widget per scenario. Returns the group to pass to `goldenTest(builder: ...)`.
///
/// For CI goldens alchemist renders text as blocks with the Ahem font on its own theme; the
/// scope then keeps Ahem for the text theme and the default text style, so the CI image does
/// not depend on font rendering of the host.
///
/// ```dart
/// goldenTest('sample page', fileName: 'sample_page',
///     builder: () => dsGoldenMatrix(name: 'sample page', builder: SamplePage.new));
/// ```
GoldenTestGroup dsGoldenMatrix({
  required String name,
  required Widget Function() builder,
  Iterable<DsThemeMode> themes = DsThemeMode.values,
  Iterable<DsDensityMode> densities = const [DsDensityMode.comfortable],
  Iterable<double> textScales = const [1.0],
  Iterable<Locale> locales = const [Locale('en')],
  String accent = dsDefaultAccent,
}) {
  return GoldenTestGroup(
    columns: textScales.length,
    children: [
      for (final theme in themes)
        for (final density in densities)
          for (final locale in locales)
            for (final scale in textScales)
              GoldenTestScenario(
                name:
                    '${theme.name} ${density.name} x$scale ${locale.toLanguageTag()}',
                child: _DsGoldenCell(
                  dsContext: DsContext(
                    theme: theme,
                    density: density,
                    motion: DsMotionMode.reduced,
                    accent: accent,
                  ),
                  locale: locale,
                  textScale: scale,
                  child: builder(),
                ),
              ),
    ],
  );
}

/// Pumps until every [DsIcon] below the root has loaded its asset, then settles.
///
/// Icon assets load asynchronously from the asset bundle, which a widget test only serves
/// outside the fake async zone; the loop gives the loads real time ([WidgetTester.runAsync])
/// and stops when no [DsIconPlaceholder] is left. Pass it as `pumpBeforeTest` of a golden
/// that shows icons. Throws a [StateError] when an icon is still pending after [timeout].
///
/// ```dart
/// goldenTest('icons', fileName: 'icons', pumpBeforeTest: dsPumpIcons, builder: ...);
/// ```
Future<void> dsPumpIcons(
  WidgetTester tester, {
  Duration timeout = const Duration(seconds: 10),
}) async {
  final watch = Stopwatch()..start();
  await tester.pump();
  while (find.byType(DsIconPlaceholder).evaluate().isNotEmpty) {
    if (watch.elapsed > timeout) {
      throw StateError('icon assets still loading after $timeout');
    }
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 5)),
    );
    await tester.pump();
  }
  await tester.pumpAndSettle();
}

/// One scenario of [dsGoldenMatrix]: locale, text scale, theme scope and background.
class _DsGoldenCell extends StatelessWidget {
  const _DsGoldenCell({
    required this.dsContext,
    required this.locale,
    required this.textScale,
    required this.child,
  });

  final DsContext dsContext;
  final Locale locale;
  final double textScale;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final obscured =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ==
        _obscuredFontFamily;
    // The components read their texts from package:l10n; the golden app of alchemist has no
    // delegates of its own, so the cell brings them with the locale.
    return Localizations.override(
      context: context,
      locale: locale,
      delegates: AppLocalizations.localizationsDelegates,
      child: MediaQuery(
        data: MediaQuery.of(context)
            .copyWith(textScaler: TextScaler.linear(textScale)),
        child: DsThemeScope(
          dsContext: dsContext,
          child: Builder(
            builder: (context) {
              Widget body = ColoredBox(
                color: context.dsColors.surfaceCanvas,
                child: child,
              );
              if (obscured) {
                final theme = Theme.of(context);
                body = Theme(
                  data: theme.copyWith(
                    textTheme: theme.textTheme.apply(
                      fontFamily: _obscuredFontFamily,
                    ),
                  ),
                  child: DefaultTextStyle.merge(
                    style: const TextStyle(fontFamily: _obscuredFontFamily),
                    child: body,
                  ),
                );
              }
              return body;
            },
          ),
        ),
      ),
    );
  }
}
