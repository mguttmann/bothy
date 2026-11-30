// SPDX-License-Identifier: Apache-2.0

/// The grants of one person or group with "Revoke": the section of a person's and a group's
/// detail (docs/spec/01-product.md 5.2 A1; 07 2.1, 9.5; finding fn-permissions-audit-7).
library;

import 'package:api_client/api_client.dart' show ApiProblem;
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import '../common/admin_action.dart';
import '../common/problem_banner.dart';
import '../data/access_repository.dart';
import '../data/admin_repository.dart';
import '../hints/hint_texts.dart' show grantLevelText;
import '../self/self_feedback.dart';
import 'grant_labels.dart';
import 'revoke_grant_dialog.dart';

/// The spaces, channels and hosts that name the targets of grants, from `listSpaces`,
/// `listSpaceChannels` and `listHosts`; a list the server refuses stays empty, and its IDs
/// show as they are.
Future<List<AdminTarget>> grantTargets(AdminRepository repository) async {
  Future<List<AdminTarget>> orEmpty(
    Future<List<AdminTarget>> Function() load,
  ) async {
    try {
      return await load();
    } on Object {
      return const [];
    }
  }

  final targets = orEmpty(repository.targets);
  final hosts = orEmpty(
    () async => [for (final h in await repository.hosts()) h.target],
  );
  return [...await targets, ...await hosts];
}

/// The label of the target of [grant], named from [targets] where one matches, for example
/// "Space Support".
String grantTargetText(
  AppLocalizations l,
  AdminGrant grant,
  List<AdminTarget> targets,
) {
  final kind = grant.targetKind;
  if (kind == null) return grant.targetId ?? '';
  if (kind == AdminTargetKind.instance) {
    return targetLabel(l, AdminTarget.instance);
  }
  final known = targets
      .where((t) => t.kind == kind && t.id == grant.targetId)
      .firstOrNull;
  return targetLabel(
    l,
    known ?? AdminTarget(kind, id: grant.targetId, name: grant.targetId ?? ''),
  );
}

/// The valid grants of the subject [subjectId] of kind [kind] (`listGrants` with
/// `subject_kind` and `subject_id`): target, level with capabilities, last day and reason,
/// and "Revoke" per grant through [RevokeGrantDialog] (takes effect immediately, required
/// reason; the step-up of `grant.revoke` comes from the interceptor). The server lists only
/// the grants the caller may read; a refused list shows its reason. [subjectName] names the
/// subject in the dialog, the step-up and the notice; [note] stands below the list.
///
/// Example:
/// ```dart
/// SubjectGrantsSection(repository: admin, kind: AdminSubjectKind.group, subjectId: g.id,
///     subjectName: g.name, timeZone: 'Europe/Berlin');
/// ```
class SubjectGrantsSection extends StatefulWidget {
  /// Creates the section.
  const SubjectGrantsSection({
    super.key,
    required this.repository,
    required this.kind,
    required this.subjectId,
    required this.subjectName,
    required this.timeZone,
    this.clock = DateTime.now,
    this.note,
    this.onChanged,
  });

  /// The administration's calls.
  final AdminRepository repository;

  /// The kind of the subject.
  final AdminSubjectKind kind;

  /// The person or group ID.
  final String subjectId;

  /// The name of the subject.
  final String subjectName;

  /// The time zone of the signed-in person.
  final String timeZone;

  /// The current time.
  final DateTime Function() clock;

  /// A text below the list, or null.
  final String? note;

  /// Runs after a revocation.
  final VoidCallback? onChanged;

  @override
  State<SubjectGrantsSection> createState() => _SubjectGrantsSectionState();
}

class _SubjectGrantsSectionState extends State<SubjectGrantsSection>
    with AdminActionState<SubjectGrantsSection> {
  List<AdminGrant>? _grants;
  List<AdminTarget> _targets = const [];
  ApiProblem? _problem;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void didUpdateWidget(SubjectGrantsSection old) {
    super.didUpdateWidget(old);
    if (old.subjectId != widget.subjectId || old.kind != widget.kind) _load();
  }

  Future<void> _load() async {
    final r = widget.repository;
    final targets = grantTargets(r);
    try {
      final grants = await r.grantsOf(widget.kind, widget.subjectId);
      final names = await targets;
      if (!mounted) return;
      setState(() {
        _grants = grants;
        _targets = names;
        _problem = null;
      });
    } on Object catch (e) {
      await targets;
      if (mounted) setState(() => _problem = loadProblem(e));
    }
  }

  Future<void> _revoke(AdminGrant grant) async {
    final l = AppLocalizations.of(context);
    final name = widget.subjectName;
    final reason = await RevokeGrantDialog.show(context, name: name);
    if (reason == null || !mounted) return;
    final ok = await runChange('revoke.${grant.id}', () async {
      await widget.repository.revokeGrant(
        grant.id,
        reason: reason,
        purpose: l.stepUpPurposeRevokeGrant(name),
      );
      return SelfNotice(l.adminGrantRevoked(name));
    });
    if (ok) widget.onChanged?.call();
    if (mounted) await _load();
  }

  Widget _row(AdminGrant g) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final secondary = dsTextStyle(DsType.bodySm)
        .copyWith(color: colors.textSecondary);
    final expires = g.expiresAt;
    return Padding(
      key: ValueKey('subjectGrant.${g.id}'),
      padding: const EdgeInsets.symmetric(vertical: DsSpace.s8),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  grantTargetText(l, g, _targets),
                  style: dsTextStyle(DsType.bodyStrong)
                      .copyWith(color: colors.textPrimary),
                ),
                Text(
                  [
                    grantLevelText(l, g),
                    if (expires != null)
                      l.adminGrantsUntil(
                        lastDayLabel(
                          context,
                          expires,
                          now: widget.clock(),
                          timeZone: widget.timeZone,
                        ),
                      ),
                  ].join(', '),
                  style: secondary,
                ),
                Text(l.adminGrantsReason(g.reason), style: secondary),
              ],
            ),
          ),
          if (!denied.contains('revoke.${g.id}'))
            TextButton(
              key: ValueKey('subjectGrant.${g.id}.revoke'),
              onPressed: busy ? null : () => _revoke(g),
              child: Text(l.adminRevoke),
            ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final grants = _grants;
    final secondary = dsTextStyle(DsType.body)
        .copyWith(color: colors.textSecondary);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: DsSpace.s24, bottom: DsSpace.s8),
          child: Semantics(
            header: true,
            child: Text(
              l.adminGrantsTitle,
              style: dsTextStyle(DsType.heading)
                  .copyWith(color: colors.textPrimary),
            ),
          ),
        ),
        noticeBanner(),
        if (_problem case final problem?)
          ProblemBanner(problem: problem, onRetry: _load)
        else if (grants != null && grants.isEmpty)
          Text(
            l.adminSubjectGrantsEmpty,
            key: const ValueKey('subjectGrants.empty'),
            style: secondary,
          )
        else if (grants != null)
          for (final g in grants) ...[
            _row(g),
            Divider(height: 1, color: colors.borderSubtle),
          ],
        if (widget.note case final note?)
          Padding(
            padding: const EdgeInsets.only(top: DsSpace.s8),
            child: Text(
              note,
              style: dsTextStyle(DsType.bodySm)
                  .copyWith(color: colors.textSecondary),
            ),
          ),
      ],
    );
  }
}
