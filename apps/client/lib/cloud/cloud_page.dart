// SPDX-License-Identifier: Apache-2.0

/// The area Cloud of the apps, for owners only (docs/spec/28-cloud-agents.md 18; docs/spec/
/// 01-product.md 5.1 D16, 5.3 M14): on the desktop beside the sidebar with its sections as
/// chips, on the phone under Me with the overview first and one page per section.
library;

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:l10n/l10n.dart';

import '../app/router.dart';
import '../forum/post_list_header.dart' show FilterChipButton;
import 'cloud_accounts.dart';
import 'cloud_log.dart';
import 'cloud_monitoring.dart';
import 'cloud_overview.dart';
import 'cloud_projects.dart';
import 'cloud_sessions.dart';
import 'cloud_settings_page.dart';
import 'providers.dart';

/// The name of [section].
String cloudSectionLabel(AppLocalizations l, CloudSection section) =>
    switch (section) {
      CloudSection.overview => l.cloudSectionOverview,
      CloudSection.sessions => l.cloudSectionSessions,
      CloudSection.accounts => l.cloudSectionAccounts,
      CloudSection.projects => l.cloudSectionProjects,
      CloudSection.monitoring => l.cloudSectionMonitoring,
      CloudSection.settings => l.cloudSectionSettings,
      CloudSection.log => l.cloudSectionLog,
    };

/// The page of [location]; [notFound] for a person the area is not for.
class CloudPage extends ConsumerWidget {
  /// Creates the page.
  const CloudPage({
    super.key,
    required this.location,
    required this.notFound,
    this.phone = false,
  });

  /// The section, and the session if one is open.
  final CloudLocation location;

  /// "Not found or no access" (01 6.7).
  final Widget notFound;

  /// Whether the page is one of the phone's stack.
  final bool phone;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final available = ref.watch(cloudAvailableProvider);
    final port = ref.watch(cloudPortProvider);
    if (available.value == null && available.isLoading) {
      return const SizedBox.expand();
    }
    if (port == null || !(available.value ?? false)) return notFound;
    final l = AppLocalizations.of(context);
    final section = location.section;
    final session = location.sessionId;
    final body = switch (section) {
      CloudSection.overview => CloudOverview(port: port),
      CloudSection.sessions when session != null => CloudSessionView(
        key: ValueKey('cloud.session.$session'),
        port: port,
        sessionId: session,
        notFound: notFound,
      ),
      CloudSection.sessions => CloudSessionsView(port: port),
      CloudSection.accounts => CloudAccountsView(port: port),
      CloudSection.projects => CloudProjectsView(port: port),
      CloudSection.monitoring => CloudMonitoringView(port: port),
      CloudSection.settings => CloudSettingsView(port: port),
      CloudSection.log => CloudLogView(port: port),
    };
    final title = phone && section != CloudSection.overview
        ? cloudSectionLabel(l, section)
        : l.cloudTitle;
    return Material(
      color: context.dsColors.surfaceCanvas,
      child: SingleChildScrollView(
        key: ValueKey('cloud.page.${section.name}'),
        padding: const EdgeInsets.all(DsSpace.s16),
        child: Align(
          alignment: Alignment.topLeft,
          child: ConstrainedBox(
            constraints: const BoxConstraints(
              maxWidth: DsLayout.messageMaxWidth,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (session == null || !phone)
                  Padding(
                    padding: const EdgeInsets.only(bottom: DsSpace.s12),
                    child: Semantics(
                      header: true,
                      child: Text(
                        title,
                        style: dsTextStyle(DsType.title)
                            .copyWith(color: context.dsColors.textPrimary),
                      ),
                    ),
                  ),
                if (!phone)
                  Padding(
                    padding: const EdgeInsets.only(bottom: DsSpace.s16),
                    child: Wrap(
                      spacing: DsSpace.s8,
                      runSpacing: DsSpace.s8,
                      children: [
                        for (final s in CloudSection.values)
                          FilterChipButton(
                            key: ValueKey('cloud.section.${s.name}'),
                            label: cloudSectionLabel(l, s),
                            selected: s == section,
                            onTap: () => context.go(CloudLocation(s).path),
                          ),
                      ],
                    ),
                  ),
                body,
                if (phone && section == CloudSection.overview)
                  for (final s in CloudSection.values.skip(1))
                    ListTile(
                      key: ValueKey('cloud.section.${s.name}'),
                      contentPadding: EdgeInsets.zero,
                      title: Text(cloudSectionLabel(l, s)),
                      trailing: DsIcon(
                        DsIcons.actionExpand,
                        size: DsIconSizeRole.sm,
                        color: context.dsColors.textSecondary,
                        decorative: true,
                      ),
                      onTap: () => context.go(CloudLocation(s).path),
                    ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// The entry "Cloud" under Me; none for a person the area is not for.
class CloudEntry extends ConsumerWidget {
  /// Creates the entry.
  const CloudEntry({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (!(ref.watch(cloudAvailableProvider).value ?? false)) {
      return const SizedBox.shrink();
    }
    final l = AppLocalizations.of(context);
    return ListTile(
      key: const ValueKey('phone.me.cloud'),
      title: Text(l.cloudTitle),
      subtitle: Text(l.cloudEntryHint),
      trailing: DsIcon(
        DsIcons.actionExpand,
        size: DsIconSizeRole.sm,
        color: context.dsColors.textSecondary,
        decorative: true,
      ),
      onTap: () => context.go(cloudPath),
    );
  }
}
