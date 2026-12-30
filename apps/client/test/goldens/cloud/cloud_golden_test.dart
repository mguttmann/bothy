// SPDX-License-Identifier: Apache-2.0

// The goldens of the area Cloud (28 21; CA-19, CA-20): the overview, the page of a session and
// the accounts, beside the sidebar of the desktop and as pages of the phone. Light and dark,
// text scaling 1 and 2, German and English. One file per page, form and theme keeps each file
// below repo.max_file_kb.

import 'package:alchemist/alchemist.dart';
import 'package:client/cloud/cloud_bar_panel.dart';
import 'package:client/phone/phone_navigation.dart';
import 'package:design_system/design_system.dart';
import 'package:design_system/testing.dart';
import 'package:flutter/material.dart';

import '../../cloud/support.dart';
import '../../phone/support/phone_scenes.dart' show phoneFrame;
import '../../support/structure.dart' show uuid;

/// The pages, by the name of their files.
final Map<String, String> pages = {
  'overview': '/cloud',
  'session': '/cloud/sessions/${uuid(0xc01)}',
  'accounts': '/cloud/accounts',
};

/// The page at [path] beside the sidebar.
Widget desktopScene(String path) => SizedBox(
  width: 760,
  height: 1000,
  child: Material(child: cloudScene(busyCloud(), path: path)),
);

/// The page at [path] in the frame of the phone.
Widget phoneScene(String path) => phoneFrame(
  back: 'Me',
  tab: PhoneTab.me,
  body: cloudScene(busyCloud(), path: path, phone: true),
);

void main() {
  // The panel under the item in the menu bar (28 21.9, CA-25).
  for (final theme in DsThemeMode.values) {
    goldenTest(
      'cloud_bar in ${theme.name}, text scale 1 and 2, de and en',
      fileName: 'cloud_bar_${theme.name}',
      pumpBeforeTest: dsPumpIcons,
      builder: () => dsGoldenMatrix(
        name: 'cloud_bar',
        themes: [theme],
        densities: const [DsDensityMode.comfortable],
        textScales: const [1.0, 2.0],
        locales: const [Locale('de'), Locale('en')],
        builder: () => SizedBox(
          width: 460,
          child: Material(
            child: Builder(
              builder: (context) => CloudBarPanel(
                view: cloudBarScene(
                  language: Localizations.localeOf(context).languageCode,
                ),
                onAction: (_) {},
              ),
            ),
          ),
        ),
      ),
    );
  }
  for (final MapEntry(key: name, value: path) in pages.entries) {
    for (final phone in [false, true]) {
      for (final theme in DsThemeMode.values) {
        final file = 'cloud_${name}_${phone ? 'phone' : 'desktop'}';
        goldenTest(
          '$file in ${theme.name}, text scale 1 and 2, de and en',
          fileName: '${file}_${theme.name}',
          pumpBeforeTest: dsPumpIcons,
          builder: () => dsGoldenMatrix(
            name: file,
            themes: [theme],
            densities: [
              phone ? DsDensityMode.touch : DsDensityMode.comfortable,
            ],
            textScales: const [1.0, 2.0],
            locales: const [Locale('de'), Locale('en')],
            builder: () => phone ? phoneScene(path) : desktopScene(path),
          ),
        );
      }
    }
  }
}
