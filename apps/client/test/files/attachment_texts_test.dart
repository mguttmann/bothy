// SPDX-License-Identifier: Apache-2.0

// The one text of a download result (tile, image preview, image viewer, document viewer) and
// the file size in the number format of the locale (12 2, 12 9.3; issue 1246).

import 'dart:io';

import 'package:client/files/attachment_mapping.dart';
import 'package:client/files/download_service.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

void main() {
  final en = lookupAppLocalizations(const Locale('en'));

  test(
    'a download result has one text, null for bytes and a cancelled save',
    () {
      expect(downloadResultText(en, Downloaded(File('x'))), isNull);
      expect(downloadResultText(en, const DownloadCancelled()), isNull);
      expect(
        downloadResultText(en, const DownloadDamaged()),
        en.fileDownloadDamaged,
      );
      expect(
        downloadResultText(en, const DownloadNotReady()),
        en.fileStateChecking,
      );
      expect(
        downloadResultText(en, const DownloadBlocked()),
        en.fileStateBlocked,
      );
      // The reason of a problem is part of the text everywhere (the image views dropped it).
      expect(
        downloadResultText(
          en,
          const DownloadFailed('conflict', reason: 'quota_exceeded'),
        ),
        en.fileDownloadFailed(en.fileFailQuota),
      );
    },
  );

  test('the file size uses the decimal sign of de and en', () {
    final de = lookupAppLocalizations(const Locale('de'));
    expect(fileSizeLabel(de, 1536, locale: 'de'), de.fileSizeKilobytes('1,5'));
    expect(
      fileSizeLabel(de, 1536, locale: 'de_DE'),
      de.fileSizeKilobytes('1,5'),
    );
    expect(fileSizeLabel(en, 1536, locale: 'en'), en.fileSizeKilobytes('1.5'));
    expect(
      fileSizeLabel(en, 1536, locale: 'en_US'),
      en.fileSizeKilobytes('1.5'),
    );
    expect(
      fileSizeLabel(en, 150 * 1024 * 1024, locale: 'en'),
      en.fileSizeMegabytes('150'),
    );
    expect(fileSizeLabel(en, 512, locale: 'en'), en.fileSizeBytes('512'));
  });
}
