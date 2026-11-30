// SPDX-License-Identifier: Apache-2.0

/// The warning before the console session ends (WCAG 2.2.1, #694): above the header of every
/// page while [ConsoleController.sessionWarning] is set. Before the idle end it offers "Stay
/// signed in", which reads the session; before `expires_at` it says that the session cannot
/// be extended. It rebuilds alone, so the page below keeps its open forms.
library;

import 'dart:async';

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import 'console_controller.dart';

/// The banner of [controller]'s [ConsoleController.sessionWarning].
class ConsoleSessionWarningBanner extends StatelessWidget {
  /// Creates the banner.
  const ConsoleSessionWarningBanner({super.key, required this.controller});

  /// The console.
  final ConsoleController controller;

  @override
  Widget build(BuildContext context) =>
      ValueListenableBuilder<SessionEndWarning?>(
        valueListenable: controller.sessionWarning,
        builder: (context, warning, _) {
          if (warning == null) return const SizedBox.shrink();
          final l = AppLocalizations.of(context);
          final time = MaterialLocalizations.of(context)
              .formatTimeOfDay(TimeOfDay.fromDateTime(warning.at.toLocal()));
          final tone = dsToneColors(context, DsTone.warning);
          final idle = warning.kind == SessionEndKind.idle;
          return Semantics(
            container: true,
            liveRegion: true,
            child: Container(
              key: const ValueKey('console.sessionWarning'),
              padding: const EdgeInsets.all(DsSpace.s8),
              decoration: BoxDecoration(
                color: tone.subtle,
                border: Border(bottom: BorderSide(color: tone.border)),
              ),
              child: Wrap(
                spacing: DsSpace.s8,
                runSpacing: DsSpace.s4,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  Text(
                    idle
                        ? l.consoleSessionIdleWarning(time)
                        : l.consoleSessionMaxAgeWarning(time),
                    style: dsTextStyle(DsType.bodyStrong)
                        .copyWith(color: tone.fg),
                  ),
                  if (warning.stayFailed)
                    Text(
                      l.consoleSessionStayFailed,
                      key: const ValueKey('console.sessionWarning.failed'),
                      style: dsTextStyle(DsType.bodySm),
                    ),
                  if (idle)
                    DsButton(
                      key: const ValueKey('console.sessionWarning.stay'),
                      label: l.consoleSessionStay,
                      onPressed: () => unawaited(controller.staySignedIn()),
                    ),
                ],
              ),
            ),
          );
        },
      );
}
