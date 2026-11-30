// SPDX-License-Identifier: Apache-2.0

/// The groups: list and "Create group", local or from the group claim of a login provider
/// (docs/spec/07-permissions.md 2.1; 08 3.4; 05 `group.create` with step-up).
library;

import 'package:api_client/api_client.dart' show ApiProblem;
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import '../common/admin_action.dart';
import '../common/confirm_change.dart';
import '../common/problem_banner.dart';
import '../data/admin_repository.dart';
import '../data/instance_repository.dart'
    show IdentityProviderEntry, ProviderKind;
import '../self/self_feedback.dart';

/// The groups of the instance with their member counts; pages follow the API cursor. "Create
/// group" asks once with the name and description ([GroupNameDialog]) and, while the caller
/// may read OpenID Connect login providers (`listIdentityProviders`), offers "From login
/// provider" with the provider and the claim value: such a group gets `source = oidc_claim`,
/// and the provider's group claim manages its members (08 3.4). A `403` of the list shows the
/// server's reason instead. [onOpen] opens a group.
class GroupsList extends StatefulWidget {
  /// Creates the list.
  const GroupsList({
    super.key,
    required this.repository,
    required this.onOpen,
    this.onChanged,
  });

  /// The administration's calls.
  final AdminRepository repository;

  /// Opens a group.
  final ValueChanged<String> onOpen;

  /// Runs after a change.
  final VoidCallback? onChanged;

  @override
  State<GroupsList> createState() => _GroupsListState();
}

class _GroupsListState extends State<GroupsList>
    with AdminActionState<GroupsList> {
  List<AdminGroup>? _groups;
  String? _next;
  ApiProblem? _problem;
  List<IdentityProviderEntry> _providers = const [];

  @override
  void initState() {
    super.initState();
    _load();
    _loadProviders();
  }

  /// The OpenID Connect providers a group can come from; a refused list offers none.
  Future<void> _loadProviders() async {
    try {
      final providers = await widget.repository.identityProviders();
      if (!mounted) return;
      setState(
        () => _providers = [
          for (final p in providers)
            if (p.kind == ProviderKind.oidc) p,
        ],
      );
    } on Object {
      // Without the providers "Create group" offers local groups only.
    }
  }

  /// The number of the newest load: an older answer is dropped, so a late page of an old
  /// search or filter never replaces the list of the new one.
  int _generation = 0;

  /// Whether "Load more" waits for its page; it asks once.
  bool _loadingMore = false;

  Future<void> _load({bool more = false}) async {
    if (more && _loadingMore) return;
    final generation = ++_generation;
    if (more) setState(() => _loadingMore = true);
    try {
      final page = await widget.repository.groups(cursor: more ? _next : null);
      if (!mounted || generation != _generation) return;
      setState(() {
        _groups = [if (more) ...?_groups, ...page.items];
        _next = page.nextCursor;
        _problem = null;
      });
    } on Object catch (e) {
      if (mounted && generation == _generation) {
        setState(() => _problem = loadProblem(e));
      }
    } finally {
      if (more && mounted) setState(() => _loadingMore = false);
    }
  }

  Future<void> _create() async {
    final l = AppLocalizations.of(context);
    final named = await GroupNameDialog.show(context, providers: _providers);
    if (named == null || !mounted) return;
    AdminGroup? created;
    final ok = await runChange('create', () async {
      created = await widget.repository.createGroup(
        named.name,
        description: named.description,
        purpose: l.stepUpPurposeCreateGroup(named.name),
        providerId: named.providerId,
        externalRef: named.externalRef,
      );
      return SelfNotice(l.adminGroupCreated(named.name));
    });
    if (ok) widget.onChanged?.call();
    if (!mounted) return;
    await _load();
    if (created case final group?) widget.onOpen(group.id);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final groups = _groups;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        Row(
          children: [
            Expanded(
              child: Semantics(
                header: true,
                child: Text(
                  l.adminGroupsTitle,
                  style: dsTextStyle(DsType.title)
                      .copyWith(color: colors.textPrimary),
                ),
              ),
            ),
            if (groups != null && !denied.contains('create'))
              FilledButton(
                key: const ValueKey('groups.create'),
                onPressed: busy ? null : _create,
                child: Text(l.adminGroupsCreate),
              ),
          ],
        ),
        const SizedBox(height: DsSpace.s12),
        noticeBanner(),
        if (_problem case final problem?)
          ProblemBanner(problem: problem, onRetry: _load)
        else if (groups == null)
          const Center(child: CircularProgressIndicator())
        else if (groups.isEmpty)
          Text(
            l.adminGroupsEmpty,
            style: dsTextStyle(DsType.body)
                .copyWith(color: colors.textSecondary),
          )
        else
          for (final group in groups) ...[
            // A button for screen readers: an InkWell row has a tap but no role (brief M4-32).
            DsTappable(
              key: ValueKey('group.${group.id}'),
              onTap: () => widget.onOpen(group.id),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: DsSpace.s8),
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            group.name,
                            style: dsTextStyle(DsType.bodyStrong)
                                .copyWith(color: colors.textPrimary),
                          ),
                          if (group.description.isNotEmpty)
                            Text(
                              group.description,
                              style: dsTextStyle(DsType.bodySm)
                                  .copyWith(color: colors.textSecondary),
                            ),
                        ],
                      ),
                    ),
                    Text(
                      l.adminGroupMembers(group.memberCount),
                      style: dsTextStyle(DsType.bodySm)
                          .copyWith(color: colors.textSecondary),
                    ),
                  ],
                ),
              ),
            ),
            Divider(height: 1, color: colors.borderSubtle),
          ],
        if (_next != null)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton(
              key: const ValueKey('groups.more'),
              onPressed: _loadingMore ? null : () => _load(more: true),
              child: Text(l.adminLoadMore),
            ),
          ),
      ],
    );
  }
}

/// What [GroupNameDialog] asks for.
final class GroupName {
  /// Creates the answer.
  const GroupName(
    this.name,
    this.description, {
    this.providerId,
    this.externalRef,
  });

  /// The name.
  final String name;

  /// The description (empty for none).
  final String description;

  /// The login provider whose group claim manages the members, or null for a local group.
  final String? providerId;

  /// The claim value of [providerId], or null for a local group.
  final String? externalRef;
}

/// The confirmation of "Create group" (without [current]) or "Rename" (with [current]) with
/// its fields ([ConfirmChange]). Creating offers the source "From login provider" when
/// [providers] is not empty: then a provider and a claim value are required. Pops a
/// [GroupName] or null.
class GroupNameDialog extends StatefulWidget {
  /// Creates the dialog; [current] is the group to rename, or null to create one.
  const GroupNameDialog({super.key, this.current, this.providers = const []});

  /// The group to rename, or null.
  final AdminGroup? current;

  /// The OpenID Connect providers a new group can come from.
  final List<IdentityProviderEntry> providers;

  /// Shows the dialog over [context].
  static Future<GroupName?> show(
    BuildContext context, {
    AdminGroup? current,
    List<IdentityProviderEntry> providers = const [],
  }) => showDialog<GroupName>(
    context: context,
    builder: (_) => GroupNameDialog(current: current, providers: providers),
  );

  @override
  State<GroupNameDialog> createState() => _GroupNameDialogState();
}

class _GroupNameDialogState extends State<GroupNameDialog> {
  late final TextEditingController _name = TextEditingController(
    text: widget.current?.name ?? '',
  );
  final TextEditingController _description = TextEditingController();
  final TextEditingController _claim = TextEditingController();
  bool _fromProvider = false;
  String? _provider;

  @override
  void initState() {
    super.initState();
    _name.addListener(() => setState(() {}));
    _claim.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _name.dispose();
    _description.dispose();
    _claim.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final current = widget.current;
    final name = _name.text.trim();
    final claim = _claim.text.trim();
    final fromProvider =
        current == null && _fromProvider && widget.providers.isNotEmpty;
    return ConfirmChange(
      title: current == null
          ? l.adminGroupCreateTitle
          : l.adminGroupRenameTitle(current.name),
      body: current == null ? l.adminGroupCreateBody : l.adminGroupRenameBody,
      confirmLabel: current == null ? l.adminGroupsCreate : l.adminGroupRename,
      canConfirm:
          name.isNotEmpty &&
          name != current?.name &&
          (!fromProvider || (_provider != null && claim.isNotEmpty)),
      onConfirm: (_) => Navigator.of(context).pop(
        GroupName(
          name,
          _description.text.trim(),
          providerId: fromProvider ? _provider : null,
          externalRef: fromProvider ? claim : null,
        ),
      ),
      fields: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextField(
            key: const ValueKey('groupName.name'),
            controller: _name,
            autofocus: true,
            decoration: InputDecoration(labelText: l.adminGroupName),
          ),
          if (current == null)
            TextField(
              key: const ValueKey('groupName.description'),
              controller: _description,
              decoration: InputDecoration(labelText: l.adminGroupDescription),
            ),
          if (current == null && widget.providers.isNotEmpty) ...[
            const SizedBox(height: DsSpace.s12),
            SegmentedButton<bool>(
              key: const ValueKey('groupName.source'),
              segments: [
                ButtonSegment(
                  value: false,
                  label: Text(
                    l.adminGroupSourceLocal,
                    key: const ValueKey('groupName.source.local'),
                  ),
                ),
                ButtonSegment(
                  value: true,
                  label: Text(
                    l.adminGroupSourceProvider,
                    key: const ValueKey('groupName.source.provider'),
                  ),
                ),
              ],
              selected: {_fromProvider},
              onSelectionChanged: (s) => setState(() {
                _fromProvider = s.first;
                if (_fromProvider && widget.providers.length == 1) {
                  _provider ??= widget.providers.single.id;
                }
              }),
            ),
            if (fromProvider) ...[
              DropdownButton<String>(
                key: const ValueKey('groupName.provider'),
                isExpanded: true,
                value: _provider,
                hint: Text(l.adminGroupProvider),
                items: [
                  for (final p in widget.providers)
                    DropdownMenuItem(
                      key: ValueKey('groupName.provider.${p.id}'),
                      value: p.id,
                      child: Text(p.name),
                    ),
                ],
                onChanged: (id) => setState(() => _provider = id),
              ),
              TextField(
                key: const ValueKey('groupName.claim'),
                controller: _claim,
                decoration: InputDecoration(
                  labelText: l.adminGroupClaimValue,
                  helperText: l.adminGroupClaimValueHelp,
                  helperMaxLines: 3,
                ),
              ),
            ],
          ],
        ],
      ),
    );
  }
}
