// SPDX-License-Identifier: Apache-2.0

/// The typed day of the administration with a date picker next to it: the expiry of a
/// membership, the last day of a grant and the period of the audit filter
/// (docs/spec/07-permissions.md 2.1, 2.5; finding admin-ui-access-audit-stats-16).
library;

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import 'member_editor.dart' show parseDay;

/// The calendar day that [now] falls on in [timeZone], as a UTC date.
///
/// Example: for 2026-10-17 23:30 UTC in `Europe/Berlin` it is `DateTime.utc(2026, 10, 18)`.
DateTime dayIn(L10nFormat format, DateTime now, String timeZone) {
  final utc = DateTime.utc(now.year, now.month, now.day);
  for (final offset in const [-1, 0, 1]) {
    final day = DateTime.utc(utc.year, utc.month, utc.day + offset);
    final start = format.dayStart(
      day.year,
      day.month,
      day.day,
      timeZone: timeZone,
    );
    final next = format.dayStart(
      day.year,
      day.month,
      day.day + 1,
      timeZone: timeZone,
    );
    if (!now.isBefore(start) && now.isBefore(next)) return day;
  }
  return utc;
}

/// [day] as `YYYY-MM-DD`, the text [parseDay] reads.
String dayText(DateTime day) =>
    '${day.year.toString().padLeft(4, '0')}-'
    '${day.month.toString().padLeft(2, '0')}-'
    '${day.day.toString().padLeft(2, '0')}';

/// A text field for a day typed as `YYYY-MM-DD` with a "Pick a day" button that opens the
/// date picker and fills it.
///
/// The picker starts at [firstDay] when given (a validity offers no day before today), else
/// it offers past days too (the audit filter). The check of the text stays with the caller,
/// which shows its message as [errorText].
///
/// Example:
/// ```dart
/// DayField(fieldKey: 'member.until', controller: until, label: l.adminMemberUntil,
///     firstDay: today);
/// ```
class DayField extends StatelessWidget {
  /// Creates the field.
  const DayField({
    super.key,
    required this.fieldKey,
    required this.controller,
    required this.label,
    this.errorText,
    this.firstDay,
    this.onSubmitted,
    this.fieldWidth,
  });

  /// The width of the text field next to the button, or null to fill the width.
  final double? fieldWidth;

  /// The key of the text field; the picker button gets `<fieldKey>.pick`.
  final String fieldKey;

  /// The typed day.
  final TextEditingController controller;

  /// The label of the field.
  final String label;

  /// The message below the field, or null.
  final String? errorText;

  /// The first day the picker offers (a UTC date), or null for past days too.
  final DateTime? firstDay;

  /// Runs on Enter in the field and after a day was picked.
  final VoidCallback? onSubmitted;

  Future<void> _pick(BuildContext context) async {
    final first = firstDay ?? DateTime(2000);
    final last = DateTime(2100);
    final typed = parseDay(controller.text);
    var initial = typed ?? firstDay ?? DateTime.now();
    if (initial.isBefore(first)) initial = first;
    if (initial.isAfter(last)) initial = last;
    final picked = await showDatePicker(
      context: context,
      initialDate: DateTime(initial.year, initial.month, initial.day),
      firstDate: DateTime(first.year, first.month, first.day),
      lastDate: last,
    );
    if (picked == null) return;
    controller.text = dayText(picked);
    onSubmitted?.call();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final field = TextField(
      key: ValueKey(fieldKey),
      controller: controller,
      keyboardType: TextInputType.datetime,
      decoration: InputDecoration(labelText: label, errorText: errorText),
      onSubmitted: onSubmitted == null ? null : (_) => onSubmitted!(),
    );
    final width = fieldWidth;
    return Row(
      mainAxisSize: width == null ? MainAxisSize.max : MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (width == null)
          Expanded(child: field)
        else
          SizedBox(width: width, child: field),
        Padding(
          padding: const EdgeInsets.only(left: DsSpace.s4, top: DsSpace.s8),
          child: TextButton(
            key: ValueKey('$fieldKey.pick'),
            onPressed: () => _pick(context),
            child: Text(l.adminDayPick),
          ),
        ),
      ],
    );
  }
}
