// SPDX-License-Identifier: Apache-2.0

/// About: the version of the app and of the instance, the licenses (docs/spec/01-product.md
/// 5.1 D8; brief M4-25 Design note 5) and the copy of the local diagnostic log (15 16.1).
library;

import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';

import '../app/providers/ports.dart';
import '../app/providers/session.dart';
import 'bundled_licenses.dart';
import 'settings_providers.dart';
import 'settings_shell.dart';

/// The About section: app version of the build, the commit it was made from when the build
/// carries one (V3-88), `spec_version` of `getInstance`, Flutter's
/// license page (`LicenseRegistry`, with the bundled licenses of [registerBundledLicenses]) and
/// "Copy diagnostics", which puts the content-free diagnostic log with the app version and
/// platform on the clipboard on every platform.
class AboutSection extends ConsumerWidget {
  /// Creates the section.
  const AboutSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final branding = ref.watch(appPortsProvider).branding;
    final name = ref.watch(currentInstanceProvider)?.productName;
    final spec = ref.watch(instanceDescriptionProvider).value?.specVersion;
    return SectionFrame(
      title: l.settingsSectionAbout,
      children: [
        SettingRow(
          label: l.settingsAboutAppVersion,
          control: Text(
            branding.appVersion,
            key: const ValueKey('settings.appVersion'),
          ),
        ),
        if (branding.buildCommit case final commit when commit.isNotEmpty)
          SettingRow(
            label: l.settingsAboutBuildCommit,
            // The full commit, so it can be compared with the repository; "Copy diagnostics"
            // carries its first twelve characters in the version.
            control: Text(commit, key: const ValueKey('settings.buildCommit')),
          ),
        SettingRow(
          label: l.settingsAboutServerVersion,
          control: Text(
            spec ?? '',
            key: const ValueKey('settings.specVersion'),
          ),
        ),
        SettingRow(
          label: l.settingsAboutLicenses,
          // The button says "Licenses" itself; merged with the row it would say it twice.
          mergeSemantics: false,
          control: OutlinedButton(
            key: const ValueKey('settings.licenses'),
            onPressed: () {
              registerBundledLicenses();
              showLicensePage(
                context: context,
                applicationName: name ?? branding.appName,
                applicationVersion: branding.buildVersion,
              );
            },
            child: Text(l.settingsAboutLicenses),
          ),
        ),
        SettingRow(
          label: l.settingsAboutDiagnostics,
          hint: l.settingsAboutDiagnosticsHint,
          mergeSemantics: false,
          control: OutlinedButton(
            key: const ValueKey('settings.copyDiagnostics'),
            onPressed: () => unawaited(_copyDiagnostics(context, ref)),
            child: Text(l.settingsAboutCopyDiagnostics),
          ),
        ),
      ],
    );
  }

  static Future<void> _copyDiagnostics(
    BuildContext context,
    WidgetRef ref,
  ) async {
    final ports = ref.read(appPortsProvider);
    final messenger = ScaffoldMessenger.maybeOf(context);
    final done = AppLocalizations.of(context).settingsAboutDiagnosticsCopied;
    final text = await ports.diagnostics.export(
      header:
          '${ports.branding.appName} ${ports.branding.buildVersion} '
          '${ports.platform.name}',
    );
    await Clipboard.setData(ClipboardData(text: text));
    messenger?.showSnackBar(
      SnackBar(
        key: const ValueKey('settings.diagnosticsCopied'),
        content: Text(done),
        persist: false,
      ),
    );
  }
}
