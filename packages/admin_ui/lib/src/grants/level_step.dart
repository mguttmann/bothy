// SPDX-License-Identifier: Apache-2.0

/// Step 3 of the grant wizard: level, capabilities, validity and reason
/// (docs/spec/01-product.md 5.2 A2; 07 2.2, 2.3, 2.5, 9.5; brief M4-27 Design note 1).
library;

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import '../data/access_repository.dart';
import '../groups/day_field.dart';
import 'grant_labels.dart';

/// The capabilities the wizard offers on a space, channel or the instance; a host target has
/// exactly `terminal` (07 2.12).
const List<AccessCapability> wizardCapabilities = [
  AccessCapability.approveActions,
  AccessCapability.upload,
  AccessCapability.export,
  AccessCapability.manage,
];

/// The level (`read`, `write`, `trigger`), the capabilities, the optional last day
/// (`YYYY-MM-DD`, typed or picked from [today] on; a day in the past shows a message) and the
/// required reason. The text controllers belong to the wizard, which
/// previews the full request after every change. On a [host] target there is no level and the
/// one capability `terminal` is fixed (07 2.12, `GrantCreate`).
class LevelStep extends StatelessWidget {
  /// Creates the step.
  const LevelStep({
    super.key,
    required this.level,
    required this.capabilities,
    required this.until,
    required this.untilValid,
    this.untilPast = false,
    this.today,
    required this.reason,
    required this.onLevel,
    required this.onCapability,
    this.host = false,
  });

  /// Whether the target is a host.
  final bool host;

  /// The chosen level, or null.
  final AccessLevel? level;

  /// The chosen capabilities.
  final Set<AccessCapability> capabilities;

  /// The text of the last day.
  final TextEditingController until;

  /// Whether [until] is empty or a valid day.
  final bool untilValid;

  /// Whether [until] is a day before [today].
  final bool untilPast;

  /// Today in the person's time zone (a UTC date): the first day the picker offers.
  final DateTime? today;

  /// The text of the reason.
  final TextEditingController reason;

  /// Picks the level.
  final ValueChanged<AccessLevel> onLevel;

  /// Turns a capability on or off.
  final void Function(AccessCapability capability, bool on) onCapability;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final colors = context.dsColors;
    final label = dsTextStyle(DsType.label)
        .copyWith(color: colors.textSecondary);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (!host) ...[
          Wrap(
            spacing: DsSpace.s8,
            children: [
              for (final v in const [
                AccessLevel.read,
                AccessLevel.write,
                AccessLevel.trigger,
              ])
                ChoiceChip(
                  key: ValueKey('level.${v.wire}'),
                  label: Text(levelLabel(l, v)),
                  selected: level == v,
                  onSelected: (_) => onLevel(v),
                ),
            ],
          ),
          const SizedBox(height: DsSpace.s12),
        ],
        Text(l.adminWizardCapabilities, style: label),
        Wrap(
          spacing: DsSpace.s8,
          children: [
            if (host)
              FilterChip(
                key: ValueKey('capability.${AccessCapability.terminal.wire}'),
                label: Text(capabilityLabel(l, AccessCapability.terminal)),
                selected: true,
                onSelected: null,
              )
            else
              for (final c in wizardCapabilities)
                FilterChip(
                  key: ValueKey('capability.${c.wire}'),
                  label: Text(capabilityLabel(l, c)),
                  selected: capabilities.contains(c),
                  onSelected: (on) => onCapability(c, on),
                ),
          ],
        ),
        DayField(
          fieldKey: 'wizard.until',
          controller: until,
          label: l.adminWizardUntil,
          errorText: !untilValid
              ? l.adminMemberUntilInvalid
              : untilPast
              ? l.adminDayInPast
              : null,
          firstDay: today,
        ),
        TextField(
          key: const ValueKey('wizard.reason'),
          controller: reason,
          decoration: InputDecoration(labelText: l.adminReasonRequired),
        ),
      ],
    );
  }
}
