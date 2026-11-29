// SPDX-License-Identifier: Apache-2.0

/// The text of a code of `AgentRuntimeStatus.degraded_reasons` (docs/spec/09-agents.md 4.8).
library;

import 'generated/app_localizations.dart';

/// The interface text for the degraded reason [code] an adapter reports, in the language of [l].
///
/// The list of codes is open: a code this build does not know is shown as the code, so a reason
/// a newer adapter reports is still visible to support.
///
/// Example: `degradedReasonText(l, 'runtime_unreachable')`.
String degradedReasonText(AppLocalizations l, String code) => switch (code) {
  'runtime_unreachable' => l.agentDegradedRuntimeUnreachable,
  'runtime_version_untested' => l.agentDegradedRuntimeVersionUntested,
  'runtime_version_unsupported' => l.agentDegradedRuntimeVersionUnsupported,
  'background_unavailable' => l.agentDegradedBackgroundUnavailable,
  'busy_mode_invalid' => l.agentDegradedBusyModeInvalid,
  'billing_evidence_unknown' => l.agentDegradedBillingEvidenceUnknown,
  _ => code,
};

/// The line "Reason: ..." for the degraded reasons [codes], or null when there is none.
String? degradedReasonsLine(AppLocalizations l, List<String> codes) =>
    codes.isEmpty
    ? null
    : l.agentDegradedReasons(
        codes.map((c) => degradedReasonText(l, c)).join('; '),
      );
