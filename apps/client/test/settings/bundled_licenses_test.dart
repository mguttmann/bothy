// SPDX-License-Identifier: Apache-2.0

// The license page lists the bundled code and assets that are no pub package (finding
// licensing-5): SQLite3MultipleCiphers everywhere, Sparkle on macOS, the fonts and the icons;
// each text ships as an asset and NOTICE names the native code.

import 'dart:io';

import 'package:client/settings/bundled_licenses.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('Sparkle is listed on macOS only', () {
    expect(bundledLicensesFor(TargetPlatform.macOS), contains(sparkle));
    for (final platform in [
      TargetPlatform.iOS,
      TargetPlatform.android,
      TargetPlatform.windows,
      TargetPlatform.linux,
    ]) {
      final entries = bundledLicensesFor(platform);
      expect(entries, isNot(contains(sparkle)), reason: '$platform');
      expect(entries, contains(sqlite3MultipleCiphers), reason: '$platform');
    }
  });

  test('every license text ships as an asset of the app', () async {
    for (final entry in bundledLicensesFor(TargetPlatform.macOS)) {
      final text = await rootBundle.loadString(entry.asset);
      expect(text.trim(), isNotEmpty, reason: entry.asset);
    }
    final mc = await rootBundle.loadString(sqlite3MultipleCiphers.asset);
    expect(
      mc,
      startsWith('MIT License\n\nCopyright (c) 2019-2026 Ulrich Telle\n'),
    );
    final sp = await rootBundle.loadString(sparkle.asset);
    expect(sp, startsWith('Copyright (c) 2006-2013 Andy Matuschak.\n'));
    expect(sp, contains('EXTERNAL LICENSES'));
  });

  test('the registry holds the entries once', () async {
    debugDefaultTargetPlatformOverride = TargetPlatform.macOS;
    try {
      registerBundledLicenses();
      registerBundledLicenses();
    } finally {
      debugDefaultTargetPlatformOverride = null;
    }
    final packages = <String>[];
    await for (final entry in LicenseRegistry.licenses) {
      packages.addAll(entry.packages);
      if (entry.packages.contains('SQLite3MultipleCiphers')) {
        expect(
          entry.paragraphs.map((p) => p.text).join('\n'),
          contains('Ulrich Telle'),
        );
      }
    }
    for (final entry in bundledLicensesFor(TargetPlatform.macOS)) {
      expect(
        packages.where((p) => p == entry.packages.single),
        hasLength(1),
        reason: entry.packages.single,
      );
    }
  });

  test('NOTICE names the bundled native code', () {
    final notice = File('../../NOTICE').readAsStringSync();
    expect(notice, contains('Sparkle'));
    expect(notice, contains('SQLite3MultipleCiphers'));
    expect(notice, contains('apps/client/assets/licenses/'));
  });
}
