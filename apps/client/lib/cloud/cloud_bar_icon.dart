// SPDX-License-Identifier: Apache-2.0

/// The icon of the display in the menu bar and the notification area, drawn in Dart
/// (docs/spec/28-cloud-agents.md 21.9; docs/decisions.d/CA-25.md D-CA-25-4, D-CA-25-5).
library;

import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:design_system/design_system.dart';
import 'package:flutter/painting.dart';

import 'cloud_bar_view.dart';

/// The color of [level], of medium lightness: the bar of the system may be light or dark, and the
/// sign on it is white.
Color cloudBarIconColor(CloudBarLevel level) => switch (level) {
  CloudBarLevel.needs || CloudBarLevel.limit => DsColors.light.dangerBorder,
  CloudBarLevel.near => DsColors.light.warningBorder,
  CloudBarLevel.ok => DsColors.light.successBorder,
  CloudBarLevel.none || CloudBarLevel.old => DsColors.light.runQueued,
};

/// The icon of [level] as a PNG with [size] pixels a side: a filled disc with the sign of the
/// level, or a square with [text], the used percent, where the platform shows no text next to
/// the icon and the number is to be trusted (`limit`, `near`, `ok`).
Future<Uint8List> cloudBarIcon(
  CloudBarLevel level, {
  required int size,
  String? text,
}) async {
  final recorder = ui.PictureRecorder();
  final canvas = Canvas(recorder);
  final s = size.toDouble();
  final fill = Paint()..color = cloudBarIconColor(level);
  final number = switch (level) {
    CloudBarLevel.limit || CloudBarLevel.near || CloudBarLevel.ok => text,
    _ => null,
  };
  if (number != null) {
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        Offset.zero & Size.square(s),
        Radius.circular(s / 6),
      ),
      fill,
    );
    final painter = TextPainter(
      text: TextSpan(
        text: number,
        style: dsTextStyle(DsType.bodyStrong).copyWith(
          fontSize: number.length > 2 ? s * 0.56 : s * 0.78,
          height: 1,
          letterSpacing: 0,
          color: _sign,
        ),
      ),
      textDirection: TextDirection.ltr,
    )..layout();
    painter.paint(
      canvas,
      Offset((s - painter.width) / 2, (s - painter.height) / 2),
    );
    painter.dispose();
  } else {
    canvas.drawCircle(Offset(s / 2, s / 2), s / 2, fill);
    _drawSign(canvas, level, s);
  }
  final picture = recorder.endRecording();
  try {
    final image = await picture.toImage(size, size);
    try {
      final bytes = await image.toByteData(format: ui.ImageByteFormat.png);
      return bytes!.buffer.asUint8List();
    } finally {
      image.dispose();
    }
  } finally {
    picture.dispose();
  }
}

const Color _sign = Color(0xFFFFFFFF);

/// The signs, as shares of the size: a check, an exclamation mark, a bar for the full window, an
/// arrow up for a window that fills, a clock and three dots.
void _drawSign(Canvas canvas, CloudBarLevel level, double s) {
  final stroke = Paint()
    ..color = _sign
    ..style = PaintingStyle.stroke
    ..strokeWidth = s * 0.11
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round;
  void line(List<Offset> points) => canvas.drawPath(
    Path()..addPolygon([for (final p in points) p * s], false),
    stroke,
  );
  void dot(double x, double y) =>
      canvas.drawCircle(Offset(x * s, y * s), s * 0.07, Paint()..color = _sign);
  switch (level) {
    case CloudBarLevel.ok:
      line(const [Offset(0.29, 0.52), Offset(0.44, 0.67), Offset(0.71, 0.35)]);
    case CloudBarLevel.needs:
      line(const [Offset(0.5, 0.25), Offset(0.5, 0.54)]);
      dot(0.5, 0.74);
    case CloudBarLevel.limit:
      line(const [Offset(0.28, 0.5), Offset(0.72, 0.5)]);
    case CloudBarLevel.near:
      line(const [Offset(0.5, 0.73), Offset(0.5, 0.28)]);
      line(const [Offset(0.32, 0.45), Offset(0.5, 0.27), Offset(0.68, 0.45)]);
    case CloudBarLevel.old:
      line(const [Offset(0.5, 0.25), Offset(0.5, 0.52), Offset(0.67, 0.62)]);
    case CloudBarLevel.none:
      dot(0.28, 0.5);
      dot(0.5, 0.5);
      dot(0.72, 0.5);
  }
}
