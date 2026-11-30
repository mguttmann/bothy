// SPDX-License-Identifier: Apache-2.0

/// The details of one audit entry: correlation ID, deny reason, the details the server returns
/// and the hash links (docs/spec/01-product.md 5.2 A6; 03 `audit_events`; brief M4-29 Scope).
/// Read only: an audit entry is never changed or deleted from the interface.
library;

import 'dart:convert';

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import '../data/audit_repository.dart';
import 'audit_filters.dart' show auditResultText;

/// The action IDs that have a label in `l10n`, with their labels: the known actions the
/// action filter offers besides the loaded ones (finding admin-ui-access-audit-stats-13).
final Map<String, String Function(AppLocalizations l)> _actionLabels = {
  'audit.read': (l) => l.auditActionAuditRead,
  'audit.verify': (l) => l.auditActionAuditVerify,
  'grant.create': (l) => l.auditActionGrantCreate,
  'grant.revoke': (l) => l.auditActionGrantRevoke,
  'owner.add': (l) => l.auditActionOwnerAdd,
  'owner.remove': (l) => l.auditActionOwnerRemove,
  'user.create': (l) => l.auditActionUserCreate,
  'user.disable': (l) => l.auditActionUserDisable,
  'user.enable': (l) => l.auditActionUserEnable,
  'device.approve': (l) => l.auditActionDeviceApprove,
  'device.revoke': (l) => l.auditActionDeviceRevoke,
  'group.create': (l) => l.auditActionGroupCreate,
  'auth.step_up': (l) => l.auditActionStepUp,
};

/// The action IDs that have a label in `l10n`, sorted.
List<String> get auditLabelledActions => _actionLabels.keys.toList()..sort();

/// The translated label of the action [id] where `l10n` has one, else null (the screen then
/// shows the ID alone; brief M4-29 Design note 1).
String? auditActionLabel(AppLocalizations l, String id) =>
    _actionLabels[id]?.call(l);

/// The resource of [entry] as its kind and ID (the `AuditEvent` carries no name), or an
/// empty text without a resource.
String auditResourceText(AuditEntry entry) =>
    [?entry.resourceKind, ?entry.resourceId].join(' ');

/// The dialog with every field of [entry]; [actor] is the name of its actor (or its ID) and
/// [time] its time in the person's time zone, as the list shows them.
class AuditEntryDetail extends StatelessWidget {
  /// Creates the dialog.
  const AuditEntryDetail({
    super.key,
    required this.entry,
    required this.actor,
    required this.time,
  });

  /// The entry.
  final AuditEntry entry;

  /// The actor's name or ID, or empty for the system.
  final String actor;

  /// The time of the entry, formatted.
  final String time;

  /// Shows the dialog over [context].
  static Future<void> show(
    BuildContext context, {
    required AuditEntry entry,
    required String actor,
    required String time,
  }) => showDialog<void>(
    context: context,
    builder: (_) => AuditEntryDetail(entry: entry, actor: actor, time: time),
  );

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final e = entry;
    final label = auditActionLabel(l, e.action);
    final rows = <(String, String)>[
      (l.auditColTime, time),
      (l.auditColWho, actor),
      (l.auditFilterAction, label == null ? e.action : '$label (${e.action})'),
      (l.auditColResult, auditResultText(l, e.result)),
      (l.auditColResource, auditResourceText(e)),
      (l.auditDetailDenyReason, e.denyReason ?? ''),
      (l.auditDetailCorrelation, e.correlationId ?? ''),
      (l.auditDetailHash, e.hash),
      (l.auditDetailPrevHash, e.prevHash),
    ];
    final mono = dsTextStyle(DsType.code).copyWith(color: colors.textPrimary);
    return AlertDialog(
      key: const ValueKey('audit.detail'),
      title: Text(l.auditDetailTitle(e.seq)),
      content: SizedBox(
        width: 560,
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              for (final (name, value) in rows)
                if (value.isNotEmpty)
                  Padding(
                    padding: const EdgeInsets.only(bottom: DsSpace.s8),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          name,
                          style: dsTextStyle(DsType.bodySm)
                              .copyWith(color: colors.textSecondary),
                        ),
                        SelectableText(
                          value,
                          style: dsTextStyle(DsType.body)
                              .copyWith(color: colors.textPrimary),
                        ),
                      ],
                    ),
                  ),
              Text(
                l.auditDetailDetails,
                style: dsTextStyle(DsType.bodySm)
                    .copyWith(color: colors.textSecondary),
              ),
              SelectableText(
                const JsonEncoder.withIndent('  ').convert(e.details),
                key: const ValueKey('audit.detail.details'),
                style: mono,
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          key: const ValueKey('audit.detail.close'),
          onPressed: () => Navigator.of(context).pop(),
          child: Text(l.auditDetailClose),
        ),
      ],
    );
  }
}
