// SPDX-License-Identifier: Apache-2.0

// About shows the build state (V3-88, #1685): the commit a build was made from, when it carries
// one, next to the app version; the license page and the diagnostics name the version with it.

import 'dart:io';

import 'package:client/app/branding.dart';
import 'package:client/app/providers/ports.dart';
import 'package:client/settings/about_section.dart';
import 'package:client/settings/settings_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fakes.dart';
import '../support/widgets.dart';

const _commit = '0123456789abcdef0123456789abcdef01234567';

BuildBranding _branding(String commit) => BuildBranding(
  appName: testBranding.appName,
  urlScheme: testBranding.urlScheme,
  bundleId: testBranding.bundleId,
  defaultServer: testBranding.defaultServer,
  appVersion: '1.4.0',
  buildCommit: commit,
);

Future<void> _pump(WidgetTester tester, BuildBranding branding) async {
  desktopWindow(tester);
  final ports = testPorts(dataRoot: Directory.systemTemp, branding: branding);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        appPortsProvider.overrideWithValue(ports),
        instanceDescriptionProvider.overrideWith((ref) async => null),
      ],
      child: hostScreen(
        const Scaffold(body: SingleChildScrollView(child: AboutSection())),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('About shows the commit of the build', (tester) async {
    await _pump(tester, _branding(_commit));

    expect(find.text(en.settingsAboutBuildCommit), findsOneWidget);
    expect(
      tester
          .widget<Text>(find.byKey(const ValueKey('settings.buildCommit')))
          .data,
      _commit,
    );
    expect(
      tester
          .widget<Text>(find.byKey(const ValueKey('settings.appVersion')))
          .data,
      '1.4.0',
    );
  });

  testWidgets('a build without a commit shows no commit row', (tester) async {
    await _pump(tester, _branding(''));

    expect(find.text(en.settingsAboutBuildCommit), findsNothing);
    expect(find.byKey(const ValueKey('settings.buildCommit')), findsNothing);
  });

  test('the version with the build state and the User-Agent of 06 2', () {
    final b = _branding(_commit);
    expect(b.buildVersion, '1.4.0+0123456789ab');
    expect(_branding('').buildVersion, '1.4.0');
    expect(_branding('0123abc').buildVersion, '1.4.0+0123abc');
    expect(
      BuildBranding(
        appName: 'Team Chat',
        urlScheme: 'team-chat',
        bundleId: 'com.example.team',
        defaultServer: 'https://team.example.com',
        appVersion: '1.4.0',
        buildCommit: _commit,
      ).userAgent('windows'),
      'Team-Chat/1.4.0+0123456789ab (windows)',
    );
    expect(_branding('').userAgent('ios'), 'ExampleChat/1.4.0 (ios)');
  });
}
