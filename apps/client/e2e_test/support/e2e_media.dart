// SPDX-License-Identifier: Apache-2.0

// Generated media of the file flows against the real server (V3-90): a small PNG the image
// pipeline of the server decodes and thumbnails, and an MP4 audio file with the boxes the
// server's voice checks read (ftyp, moov with mvhd and one sound track). The box tree is the one
// of `filestest.M4A` of the server's tests (services/server/internal/files/adapters/filestest);
// never recorded speech.

import 'dart:convert';
import 'dart:typed_data';

import 'package:image/image.dart' as img;

/// A PNG of [width] by [height] pixels in two colors, so the server's thumbnail has content.
Uint8List e2ePng({int width = 64, int height = 48}) {
  final image = img.Image(width: width, height: height);
  for (final p in image) {
    final left = p.x < width ~/ 2;
    p
      ..r = left ? 40 : 220
      ..g = 120
      ..b = left ? 200 : 60;
  }
  return img.encodePng(image);
}

/// An MP4 audio file (`ftyp` brand [brand], default `M4A `) whose `mvhd` says [durationMs]
/// milliseconds, with one sound track and a small `mdat`: what the server reads to accept a voice
/// message (12 8.1). With the generic brand `isom` and the declared type `video/mp4` the server
/// stores it as a video (12 6.1), which the app plays through a ticket as well.
Uint8List e2eM4a({int durationMs = 2000, String brand = 'M4A '}) {
  final ftyp = _box('ftyp', [
    ascii.encode(brand),
    _be32(0),
    ascii.encode(brand),
    ascii.encode('isom'),
  ]);
  final mvhd = _fullBox('mvhd', [
    _be32(0),
    _be32(0),
    _be32(1000),
    _be32(durationMs),
    Uint8List(80),
  ]);
  final moov = _box('moov', [mvhd, _soundTrack()]);
  return _cat([
    ftyp,
    moov,
    _box('mdat', [Uint8List(64)]),
  ]);
}

/// A track with `tkhd` and `mdia/hdlr` of the handler `soun` and an `mp4a` sample entry.
Uint8List _soundTrack() {
  const identity = [0x00010000, 0, 0, 0, 0x00010000, 0, 0, 0, 0x40000000];
  final tkhd = _fullBox('tkhd', [
    _be32(0),
    _be32(0),
    _be32(1),
    _be32(0),
    _be32(0),
    Uint8List(8),
    Uint8List(8),
    for (final v in identity) _be32(v),
    _be32(0),
    _be32(0),
  ]);
  final hdlr = _fullBox('hdlr', [
    _be32(0),
    ascii.encode('soun'),
    Uint8List(12),
    Uint8List(1),
  ]);
  final mp4a = _box('mp4a', [
    Uint8List(6),
    _be16(1),
    Uint8List(8),
    _be16(1),
    _be16(16),
    _be16(0),
    _be16(0),
    _be32(44100 << 16),
  ]);
  final minf = _box('minf', [
    _box('stbl', [
      _fullBox('stsd', [_be32(1), mp4a]),
    ]),
  ]);
  return _box('trak', [
    tkhd,
    _box('mdia', [hdlr, minf]),
  ]);
}

Uint8List _be16(int v) => Uint8List(2)..buffer.asByteData().setUint16(0, v);

Uint8List _be32(int v) => Uint8List(4)..buffer.asByteData().setUint32(0, v);

Uint8List _cat(List<List<int>> parts) =>
    Uint8List.fromList([for (final p in parts) ...p]);

/// A box with a 32-bit size header around the joined [payload].
Uint8List _box(String type, List<List<int>> payload) {
  final body = _cat(payload);
  return _cat([_be32(8 + body.length), ascii.encode(type), body]);
}

/// A version 0 full box: version, 24-bit flags (zero) and the [payload].
Uint8List _fullBox(String type, List<List<int>> payload) =>
    _box(type, [Uint8List(4), ...payload]);
