// SPDX-License-Identifier: Apache-2.0

/// The profile of another person: the display name an owner corrects (05 `user.update` with
/// step-up; finding fn-permissions-audit-12).
library;

import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import '../common/confirm_change.dart';
import '../data/admin_repository.dart';

/// The confirmation of "Edit profile" for [person] with the display name ([ConfirmChange]).
/// Pops the new display name, or null for "Cancel"; "Save" stays disabled while the name is
/// empty or unchanged.
///
/// Example: `final name = await PersonProfileDialog.show(context, person: sam);`
class PersonProfileDialog extends StatefulWidget {
  /// Creates the dialog.
  const PersonProfileDialog({super.key, required this.person});

  /// The person whose profile changes.
  final AdminPerson person;

  /// Shows the dialog over [context]; returns the new display name or null.
  static Future<String?> show(
    BuildContext context, {
    required AdminPerson person,
  }) => showDialog<String>(
    context: context,
    builder: (_) => PersonProfileDialog(person: person),
  );

  @override
  State<PersonProfileDialog> createState() => _PersonProfileDialogState();
}

class _PersonProfileDialogState extends State<PersonProfileDialog> {
  late final TextEditingController _name = TextEditingController(
    text: widget.person.displayName,
  );

  @override
  void initState() {
    super.initState();
    _name.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final name = _name.text.trim();
    return ConfirmChange(
      title: l.adminPersonProfileTitle(widget.person.displayName),
      body: l.adminPersonProfileBody,
      confirmLabel: l.adminPersonProfileSave,
      canConfirm: name.isNotEmpty && name != widget.person.displayName,
      onConfirm: (_) => Navigator.of(context).pop(name),
      fields: TextField(
        key: const ValueKey('personProfile.name'),
        controller: _name,
        autofocus: true,
        decoration: InputDecoration(labelText: l.adminCreatePersonName),
      ),
    );
  }
}
