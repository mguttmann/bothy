// SPDX-License-Identifier: Apache-2.0

// "Copy diagnostics" in About (15 16.1; client-shell-3): the content-free diagnostic log goes to
// the clipboard with the app version and platform, and the person sees that it was copied.

import 'dart:io';

import 'package:client/app/providers/ports.dart';
import 'package:client/settings/about_section.dart';
import 'package:client/settings/settings_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fakes.dart';
import '../support/widgets.dart';

void main() {
  testWidgets('Copy diagnostics puts the log on the clipboard', (tester) async {
    desktopWindow(tester);
    final ports = testPorts(dataRoot: Directory.systemTemp);
    ports.diagnostics
      ..sink('push')('push: registration failed (PlatformException(failed))')
      ..sink('auth')('auth: refresh rejected: https://chat.example.com/?t=x');
    String? copied;
    final messenger = tester.binding.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(SystemChannels.platform, (call) async {
      if (call.method == 'Clipboard.setData') {
        copied = (call.arguments as Map)['text'] as String?;
      }
      return null;
    });
    addTearDown(
      () => messenger.setMockMethodCallHandler(SystemChannels.platform, null),
    );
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

    expect(find.text(en.settingsAboutDiagnostics), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('settings.copyDiagnostics')));
    await tester.pumpAndSettle();

    final lines = copied!.split('\n');
    expect(
      lines.first,
      '${ports.branding.appName} ${ports.branding.appVersion} macos',
    );
    expect(lines, hasLength(3));
    expect(
      lines[1],
      endsWith('push push: registration failed (PlatformException(failed))'),
    );
    expect(lines[2], endsWith('auth auth: refresh rejected: <url>'));
    expect(copied, isNot(contains('example.com')));
    expect(find.text(en.settingsAboutDiagnosticsCopied), findsOneWidget);
  });
}
