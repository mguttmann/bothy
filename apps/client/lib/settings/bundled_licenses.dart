// SPDX-License-Identifier: Apache-2.0

/// The licenses of bundled code and assets that are no pub package, for Flutter's license page
/// (finding licensing-5; docs/quality/licenses.md "Bundled native code" and "Bundled fonts").
library;

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// One license text that ships as an asset of the app.
@immutable
final class BundledLicense {
  /// Creates the entry for [packages] with the text of [asset].
  const BundledLicense(this.packages, this.asset);

  /// The names the license page lists it under.
  final List<String> packages;

  /// The asset key of the license text.
  final String asset;
}

/// SQLite3MultipleCiphers 2.6.1, the encrypted SQLite of every platform (MIT); the text is
/// `LICENSE` of https://github.com/utelle/SQLite3MultipleCiphers at tag v2.6.1, the version the
/// build hook of the pub package `sqlite3` 3.7.1 downloads.
const BundledLicense sqlite3MultipleCiphers = BundledLicense([
  'SQLite3MultipleCiphers',
], 'assets/licenses/SQLite3MultipleCiphers.LICENSE');

/// Sparkle 2.10.1, which `tools/distribution/apple.py` embeds in the macOS app (MIT, with the
/// licenses of the code it includes); the text is `LICENSE` of the pinned release archive
/// `Sparkle-2.10.1.tar.xz` (`SPARKLE_SHA256`).
const BundledLicense sparkle = BundledLicense([
  'Sparkle',
], 'assets/licenses/Sparkle.LICENSE');

/// The fonts and icons of `packages/design_system` and `packages/terminal_ui`, whose license
/// texts ship next to them (OFL-1.1, MIT; NOTICE).
const List<BundledLicense> bundledAssets = [
  BundledLicense([
    'Atkinson Hyperlegible Next',
  ], 'packages/design_system/fonts/AtkinsonHyperlegibleNext.OFL.txt'),
  BundledLicense([
    'Atkinson Hyperlegible Mono',
  ], 'packages/design_system/fonts/AtkinsonHyperlegibleMono.OFL.txt'),
  BundledLicense([
    'JetBrains Mono',
  ], 'packages/terminal_ui/fonts/JetBrainsMono.OFL.txt'),
  BundledLicense([
    'Phosphor Icons',
  ], 'packages/design_system/assets/icons/LICENSE'),
];

/// The entries of [platform]: Sparkle only on macOS, where the release embeds it.
List<BundledLicense> bundledLicensesFor(TargetPlatform platform) => [
  sqlite3MultipleCiphers,
  if (platform == TargetPlatform.macOS) sparkle,
  ...bundledAssets,
];

bool _registered = false;

/// Adds [bundledLicensesFor] of the current platform to [LicenseRegistry] once; the texts are
/// read from [bundle] when the license page asks for them.
void registerBundledLicenses({AssetBundle? bundle}) {
  if (_registered) return;
  _registered = true;
  final assets = bundle ?? rootBundle;
  final entries = bundledLicensesFor(defaultTargetPlatform);
  LicenseRegistry.addLicense(() async* {
    for (final entry in entries) {
      yield LicenseEntryWithLineBreaks(
        entry.packages,
        await assets.loadString(entry.asset),
      );
    }
  });
}
