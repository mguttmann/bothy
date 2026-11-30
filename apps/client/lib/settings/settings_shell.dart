// SPDX-License-Identifier: Apache-2.0

/// D8 Settings: the list of sections on the left and the open section on the right
/// (docs/spec/01-product.md 5.1 D8; route `/settings/<section>`, brief M4-25 Scope).
library;

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:l10n/l10n.dart';

import '../phone/settings/app_lock_section.dart';
import 'about_section.dart';
import 'appearance_section.dart';
import 'devices_section.dart';
import 'keyboard_section.dart';
import 'language_section.dart';
import 'notifications_entry.dart';
import 'privacy_section.dart';
import 'refused_writes_notice.dart';
import 'sign_in_section.dart';

/// The sections of D8 in their order, with their path segment.
enum SettingsSection {
  /// Theme, density, motion, Enter sends, column widths.
  appearance('appearance'),

  /// The link M4-33 fills (D9).
  notifications('notifications'),

  /// Language and time zone of the profile.
  language('language'),

  /// Enter sends and the shortcut of the overlay.
  keyboard('keyboard'),

  /// Own devices and sessions.
  devices('devices'),

  /// The own sign-in methods: password with one-time code, passkeys, linked login services
  /// (V1-14).
  signIn('sign-in'),

  /// Crash reports and performance data.
  privacy('privacy'),

  /// The app lock; only on the phone, the desktop gets the lock with a later ticket (brief
  /// M5-08).
  security('security', onDesktop: false),

  /// Version and licenses.
  about('about');

  const SettingsSection(this.segment, {this.onDesktop = true});

  /// The path segment below `/settings/`.
  final String segment;

  /// Whether the desktop settings list the section.
  final bool onDesktop;

  /// The path, for example `/settings/devices`.
  String get path => '/settings/$segment';

  /// The section of [segment], or null for an unknown one.
  static SettingsSection? of(String? segment) =>
      values.where((s) => s.segment == segment).firstOrNull;

  /// The name in the person's language.
  String label(AppLocalizations l) => switch (this) {
    appearance => l.settingsSectionAppearance,
    notifications => l.settingsSectionNotifications,
    language => l.settingsSectionLanguage,
    keyboard => l.settingsSectionKeyboard,
    devices => l.settingsSectionDevices,
    signIn => l.settingsSectionSignIn,
    privacy => l.settingsSectionPrivacy,
    security => l.settingsSectionSecurity,
    about => l.settingsSectionAbout,
  };
}

/// The sections the desktop lists, in their order.
List<SettingsSection> get desktopSettingsSections => [
  for (final s in SettingsSection.values)
    if (s.onDesktop) s,
];

/// The settings screen with [segment] open; an unknown segment shows "Not found or no access"
/// (01 6.7).
class SettingsShell extends StatelessWidget {
  /// Creates the screen.
  const SettingsShell({super.key, required this.segment});

  /// The path segment of the open section.
  final String? segment;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final section = desktopSettingsSections
        .where((s) => s.segment == segment)
        .firstOrNull;
    return Material(
      key: const ValueKey('screen.settings'),
      color: colors.surfaceCanvas,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SizedBox(
            width: DsLayout.sidebarWidth,
            child: Material(
              color: colors.surfaceRaised,
              child: ListView(
                padding: const EdgeInsets.all(DsSpace.s12),
                children: [
                  Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton(
                      key: const ValueKey('settings.back'),
                      onPressed: () => context.go('/'),
                      child: Text(l.settingsBack),
                    ),
                  ),
                  Padding(
                    padding: const EdgeInsets.all(DsSpace.s8),
                    child: Semantics(
                      header: true,
                      child: Text(
                        l.settingsTitle,
                        style: dsTextStyle(DsType.title)
                            .copyWith(color: colors.textPrimary),
                      ),
                    ),
                  ),
                  for (final s in desktopSettingsSections)
                    ListTile(
                      key: ValueKey('settings.nav.${s.segment}'),
                      selected: s == section,
                      selectedColor: colors.textPrimary,
                      selectedTileColor: context.dsAccent.accentSubtle,
                      textColor: colors.textSecondary,
                      title: Text(s.label(l)),
                      onTap: () => context.go(s.path),
                    ),
                ],
              ),
            ),
          ),
          Expanded(
            child: section == null
                ? Center(
                    child: Text(
                      l.accessNotFoundOrNoAccess,
                      key: const ValueKey('settings.notFound'),
                      style: dsTextStyle(DsType.body)
                          .copyWith(color: colors.textSecondary),
                    ),
                  )
                : SingleChildScrollView(
                    padding: const EdgeInsets.all(DsSpace.s24),
                    child: Align(
                      alignment: Alignment.topLeft,
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 760),
                        child: sectionBody(section),
                      ),
                    ),
                  ),
          ),
        ],
      ),
    );
  }
}

/// The body of [section], on the desktop and on the phone: the section below the notice of
/// the settings the instance refused to store ([RefusedSettingWritesNotice]), which shows on
/// every section while there is one.
Widget sectionBody(SettingsSection section) => Column(
  crossAxisAlignment: CrossAxisAlignment.stretch,
  mainAxisSize: MainAxisSize.min,
  children: [
    const RefusedSettingWritesNotice(),
    switch (section) {
      SettingsSection.appearance => const AppearanceSection(),
      SettingsSection.notifications => const NotificationsEntry(),
      SettingsSection.language => const LanguageSection(),
      SettingsSection.keyboard => const KeyboardSection(),
      SettingsSection.devices => const DevicesSection(),
      SettingsSection.signIn => const SignInSection(),
      SettingsSection.privacy => const PrivacySection(),
      SettingsSection.security => const AppLockSection(),
      SettingsSection.about => const AboutSection(),
    },
  ],
);

/// The frame of a section: its heading and its rows.
class SectionFrame extends StatelessWidget {
  /// Creates the frame.
  const SectionFrame({super.key, required this.title, required this.children});

  /// The heading.
  final String title;

  /// The rows.
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    mainAxisSize: MainAxisSize.min,
    children: [
      Semantics(
        header: true,
        child: Text(
          title,
          style: dsTextStyle(DsType.title)
              .copyWith(color: context.dsColors.textPrimary),
        ),
      ),
      const SizedBox(height: DsSpace.s16),
      ...children,
    ],
  );
}

/// One row of a section: a label (with an optional hint below) and its control.
class SettingRow extends StatelessWidget {
  /// Creates the row.
  const SettingRow({
    super.key,
    required this.label,
    required this.control,
    this.hint,
    this.mergeSemantics = true,
  });

  /// The label.
  final String label;

  /// The hint below the label, or null.
  final String? hint;

  /// The control.
  final Widget control;

  /// Whether label, hint and control form one node for screen readers, so the control is
  /// named by the row: "Send performance data, switch, on" instead of an unnamed switch
  /// (01 8, WCAG 4.1.2; brief M4-32). Pass false for a control of several entries of its own
  /// (a choice of chips, a list), whose entries must stay separate nodes.
  final bool mergeSemantics;

  @override
  Widget build(BuildContext context) {
    final colors = context.dsColors;
    final row = Padding(
      padding: const EdgeInsets.symmetric(vertical: DsSpace.s8),
      child: Wrap(
        spacing: DsSpace.s16,
        runSpacing: DsSpace.s8,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          SizedBox(
            width: 200,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  label,
                  style: dsTextStyle(DsType.bodyStrong)
                      .copyWith(color: colors.textPrimary),
                ),
                if (hint != null)
                  Text(
                    hint!,
                    style: dsTextStyle(DsType.bodySm)
                        .copyWith(color: colors.textSecondary),
                  ),
              ],
            ),
          ),
          control,
        ],
      ),
    );
    return mergeSemantics ? MergeSemantics(child: row) : row;
  }
}
