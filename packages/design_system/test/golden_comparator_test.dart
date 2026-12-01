// SPDX-License-Identifier: Apache-2.0

// The golden comparator of the design system (docs/DECISIONS.md PL/5, design-system-9):
// scattered anti-aliasing noise at edges and the moved end of a text block (a strip at most
// dsCiGoldenStripWidth wide and dsCiGoldenLineLimit long) pass in a CI golden on any sheet; a
// connected change above dsCiGoldenRegionLimit pixels (a removed dot or icon), a longer line or
// bar, a shifted flat surface or a changed size does not, and a platform golden matches exactly.

import 'dart:async';
import 'dart:io';
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:design_system/design_system.dart';
import 'package:design_system/testing.dart';
import 'package:flutter_test/flutter_test.dart';

const _size = 100;

/// The size of the largest CI sheet of the package (the component sheets).
const _sheetWidth = 920;
const _sheetHeight = 4144;

/// A PNG of [width] x [height] grey pixels; [paint] may change single pixels (RGBA bytes).
Future<Uint8List> _png([
  void Function(Uint8List rgba, int width)? paint,
  int width = _size,
  int height = _size,
]) async {
  final rgba = Uint8List(width * height * 4);
  for (var i = 0; i < rgba.length; i += 4) {
    rgba
      ..[i] = 120
      ..[i + 1] = 120
      ..[i + 2] = 120
      ..[i + 3] = 255;
  }
  paint?.call(rgba, width);
  final completer = Completer<ui.Image>();
  ui.decodeImageFromPixels(
    rgba,
    width,
    height,
    ui.PixelFormat.rgba8888,
    completer.complete,
  );
  final image = await completer.future;
  final png = await image.toByteData(format: ui.ImageByteFormat.png);
  return png!.buffer.asUint8List();
}

/// Vertical stripes of 4 px in two greys: every fourth column pair is an edge.
void _stripes(Uint8List rgba, int width) {
  for (var i = 0; i < rgba.length; i += 4) {
    final x = (i ~/ 4) % width;
    if ((x ~/ 4).isEven) {
      rgba
        ..[i] = 60
        ..[i + 1] = 60
        ..[i + 2] = 60;
    }
  }
}

/// Sets the red channel of the pixel at [x], [y] to [value].
void _set(Uint8List rgba, int width, int x, int y, int value) {
  rgba[(y * width + x) * 4] = value;
}

/// Paints a filled circle of [diameter] px at [cx], [cy] black (a status dot).
void _dot(Uint8List rgba, int width, int cx, int cy, int diameter) {
  final r = diameter / 2;
  for (var y = cy; y < cy + diameter; y++) {
    for (var x = cx; x < cx + diameter; x++) {
      final dx = x - cx - r + 0.5;
      final dy = y - cy - r + 0.5;
      if (dx * dx + dy * dy <= r * r) _set(rgba, width, x, y, 0);
    }
  }
}

/// Paints a 16 px glyph outline at [x0], [y0] black: a one-pixel square and its diagonal.
void _icon(Uint8List rgba, int width, int x0, int y0) {
  for (var i = 0; i < 16; i++) {
    _set(rgba, width, x0 + i, y0, 0);
    _set(rgba, width, x0 + i, y0 + 15, 0);
    _set(rgba, width, x0, y0 + i, 0);
    _set(rgba, width, x0 + 15, y0 + i, 0);
    _set(rgba, width, x0 + i, y0 + i, 0);
  }
}

void main() {
  late Directory dir;
  late DsGoldenFileComparator comparator;

  setUp(() {
    dir = Directory.systemTemp.createTempSync('ds_golden_comparator');
    comparator = DsGoldenFileComparator(dir.uri.resolve('a_test.dart'));
  });

  tearDown(() => dir.deleteSync(recursive: true));

  Future<bool> compare(Uint8List image, [String golden = 'ci/g.png']) =>
      comparator.compare(image, Uri.parse(golden));

  Future<void> writeGolden(Uint8List golden, [String path = 'ci/g.png']) async {
    final file = File('${dir.path}/$path');
    await file.parent.create(recursive: true);
    await file.writeAsBytes(golden);
  }

  testWidgets('anti-aliasing noise at every edge passes', (tester) async {
    await tester.runAsync(() async {
      await writeGolden(await _png(_stripes));
      // Every edge pixel off by the channel tolerance: half of the image (the outer columns
      // have no neighbour of the other stripe, so they are flat).
      final noisy = await _png((rgba, width) {
        _stripes(rgba, width);
        for (var i = 0; i < rgba.length; i += 4) {
          final x = (i ~/ 4) % width;
          final inside = x > 0 && x < width - 1;
          if (inside && (x % 4 == 0 || x % 4 == 3)) {
            rgba[i] += dsCiGoldenChannelTolerance;
          }
        }
      });
      expect(await compare(noisy), isTrue);
    });
  });

  testWidgets('scattered pixels and a label column on a large sheet pass', (
    tester,
  ) async {
    await tester.runAsync(() async {
      await writeGolden(await _png(null, _sheetWidth, _sheetHeight));
      final noisy = await _png(
        (rgba, width) {
          // 2000 single pixels, far more than a share of the sheet would allow.
          for (var n = 0; n < 2000; n++) {
            _set(rgba, width, (n * 7) % width, (n * 2) % _sheetHeight, 0);
          }
          // A scenario label one pixel column longer on the Linux runner (FIX-KD/4).
          for (var y = 0; y < 22; y++) {
            _set(rgba, width, 500, 3000 + y, 0);
          }
        },
        _sheetWidth,
        _sheetHeight,
      );
      expect(await compare(noisy), isTrue);
    });
  });

  testWidgets('a text block one column wider at text scale 2 passes', (
    tester,
  ) async {
    await tester.runAsync(() async {
      await writeGolden(await _png(null, _sheetWidth, _sheetHeight));
      // A block of the test font 52 pixels high, one pixel column wider on the Linux runner.
      final wider = await _png(
        (rgba, width) {
          for (var y = 0; y < 52; y++) {
            _set(rgba, width, 300, 1200 + y, 0);
          }
        },
        _sheetWidth,
        _sheetHeight,
      );
      expect(await compare(wider), isTrue);
    });
  });

  testWidgets('the end of a chip label 5 pixels wider passes', (tester) async {
    await tester.runAsync(() async {
      await writeGolden(await _png(null, _sheetWidth, _sheetHeight));
      // The end of a label in a chip of the TV mode on the Linux runner: 5 by 21 pixels.
      final wider = await _png(
        (rgba, width) {
          for (var y = 0; y < 21; y++) {
            for (var x = 0; x < 5; x++) {
              if (y < 2 && x > 2) continue;
              _set(rgba, width, 247 + x, 538 + y, 0);
            }
          }
        },
        _sheetWidth,
        _sheetHeight,
      );
      expect(await compare(wider), isTrue);
    });
  });

  testWidgets('a removed bar of strip width longer than the line bound fails', (
    tester,
  ) async {
    await tester.runAsync(() async {
      await writeGolden(await _png(null, _sheetWidth, _sheetHeight));
      final bar = await _png(
        (rgba, width) {
          for (var y = 0; y <= dsCiGoldenLineLimit; y++) {
            for (var x = 0; x < dsCiGoldenStripWidth; x++) {
              _set(rgba, width, 700 + x, 400 + y, 0);
            }
          }
        },
        _sheetWidth,
        _sheetHeight,
      );
      expect(await compare(bar), isFalse);
    });
  });

  testWidgets('a removed one-pixel divider longer than the line bound fails', (
    tester,
  ) async {
    await tester.runAsync(() async {
      await writeGolden(await _png(null, _sheetWidth, _sheetHeight));
      final divider = await _png(
        (rgba, width) {
          for (var x = 0; x <= dsCiGoldenLineLimit; x++) {
            _set(rgba, width, 100 + x, 2500, 0);
          }
        },
        _sheetWidth,
        _sheetHeight,
      );
      expect(await compare(divider), isFalse);
    });
  });

  testWidgets('a removed 8 px dot on the largest sheet fails', (tester) async {
    await tester.runAsync(() async {
      await writeGolden(
        await _png(
          (rgba, width) => _dot(rgba, width, 400, 2000, 8),
          _sheetWidth,
          _sheetHeight,
        ),
      );
      final without = await _png(null, _sheetWidth, _sheetHeight);
      expect(await compare(without), isFalse);
    });
  });

  testWidgets('a removed 16 px icon on the largest sheet fails', (
    tester,
  ) async {
    await tester.runAsync(() async {
      await writeGolden(
        await _png(
          (rgba, width) => _icon(rgba, width, 600, 1000),
          _sheetWidth,
          _sheetHeight,
        ),
      );
      final without = await _png(null, _sheetWidth, _sheetHeight);
      expect(await compare(without), isFalse);
    });
  });

  testWidgets('a flat surface shifted to a close token fails', (tester) async {
    await tester.runAsync(() async {
      await writeGolden(await _png());
      // Light canvas against raised surface: 6 steps, below the edge tolerance.
      final shifted = await _png((rgba, width) {
        for (var i = 0; i < rgba.length; i += 4) {
          rgba[i] += 6;
        }
      });
      expect(await compare(shifted), isFalse);
    });
  });

  testWidgets('a changed one-pixel line fails', (tester) async {
    await tester.runAsync(() async {
      await writeGolden(await _png());
      final line = await _png((rgba, width) {
        for (var x = 0; x < width; x++) {
          rgba[(50 * width + x) * 4] = 0;
        }
      });
      expect(await compare(line), isFalse);
    });
  });

  testWidgets('a difference just above the tolerance counts', (tester) async {
    await tester.runAsync(() async {
      await writeGolden(await _png());
      final shifted = await _png((rgba, width) {
        for (var i = 0; i < rgba.length; i += 4) {
          rgba[i] += dsCiGoldenChannelTolerance + 1;
        }
      });
      expect(await compare(shifted), isFalse);
    });
  });

  test('a subtle dark border on a raised surface differs by more than the tolerance', () {
    int channel(ui.Color c, double Function(ui.Color) f) =>
        (f(c) * 255).round();
    const dark = DsColors.dark;
    final steps = [
      for (final f in <double Function(ui.Color)>[
        (c) => c.r,
        (c) => c.g,
        (c) => c.b,
      ])
        (channel(dark.borderSubtle, f) - channel(dark.surfaceRaised, f)).abs(),
    ];
    expect(steps.reduce((a, b) => a > b ? a : b), 9);
    expect(steps.any((s) => s > dsCiGoldenChannelTolerance), isTrue);
  });

  testWidgets('a platform golden still matches exactly', (tester) async {
    await tester.runAsync(() async {
      await writeGolden(await _png(), 'macos/g.png');
      final pixel = await _png((rgba, width) => rgba[0] += 1);
      expect(await compare(pixel, 'macos/g.png'), isFalse);
    });
  });

  testWidgets('a different size fails', (tester) async {
    await tester.runAsync(() async {
      await writeGolden(await _png());
      expect(await compare(await _png(null, _size + 1)), isFalse);
    });
  });
}
