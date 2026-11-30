// SPDX-License-Identifier: Apache-2.0

/// The texts of outgoing webhook subscriptions and their deliveries (11 6, 7; D-M2-26-6; brief
/// M6-08 Ruling 4): states, statuses, error codes and why the server disabled or paused a
/// subscription.
library;

import 'package:l10n/l10n.dart';

import '../data/apps_repository.dart';

/// The text of the subscription state [state].
String subscriptionStateText(AppLocalizations l, SubscriptionState state) =>
    switch (state) {
      SubscriptionState.active => l.adminHookStateActive,
      SubscriptionState.paused => l.adminHookStatePaused,
      SubscriptionState.disabled => l.adminHookStateDisabled,
      SubscriptionState.unknown => l.adminHookStateUnknown,
    };

/// The text of the delivery status [status].
String deliveryStatusText(AppLocalizations l, DeliveryStatus status) =>
    switch (status) {
      DeliveryStatus.pending => l.adminHookDeliveryPending,
      DeliveryStatus.succeeded => l.adminHookDeliverySucceeded,
      DeliveryStatus.failed => l.adminHookDeliveryFailed,
      DeliveryStatus.dead => l.adminHookDeliveryDead,
      DeliveryStatus.unknown => l.adminHookDeliveryUnknown,
    };

/// The text of the `last_error` code [code] of a delivery (the closed list of D-M2-26-6); a
/// code of a newer server is shown as the code, so support can still read it.
///
/// Example: `deliveryErrorText(l, 'timeout')` is "timed out" in English.
String deliveryErrorText(AppLocalizations l, String code) => switch (code) {
  'timeout' => l.adminHookErrorTimeout,
  'connection_failed' => l.adminHookErrorConnectionFailed,
  'tls_failed' => l.adminHookErrorTlsFailed,
  'address_blocked' => l.adminHookErrorAddressBlocked,
  'host_not_allowed' => l.adminHookErrorHostNotAllowed,
  'http_status' => l.adminHookErrorHttpStatus,
  'throttled' => l.adminHookErrorThrottled,
  'gone' => l.adminHookErrorGone,
  'not_authorized' => l.adminHookErrorNotAuthorized,
  'not_subscribed' => l.adminHookErrorNotSubscribed,
  'event_expired' => l.adminHookErrorEventExpired,
  _ => code,
};

/// Why the server set the state of [subscription], from its `state_cause` (11 6; brief M6-08
/// point 14): the receiver's `410`, the failures in a row, the retry period, a gap with its lost
/// range when the server names it, the delivery quota or the uninstall. Null when the owner set
/// the state of an active or paused subscription; a disabled one without a cause (an older
/// server) gets the neutral text that the server names no reason.
String? stateReasonText(AppLocalizations l, AppSubscription subscription) {
  final from = subscription.gapFromSeq, to = subscription.gapToSeq;
  return switch (subscription.stateCause) {
    SubscriptionCause.gone => l.adminHookReasonGone,
    SubscriptionCause.maxConsecutiveFailures => l.adminHookReasonFailures(
      subscription.consecutiveFailures,
    ),
    SubscriptionCause.retryMaxAge => l.adminHookReasonRetryMaxAge,
    SubscriptionCause.gap when from != null && to != null =>
      l.adminHookReasonGapRange(from, to),
    SubscriptionCause.gap => l.adminHookReasonGap,
    SubscriptionCause.maxPending => l.adminHookReasonMaxPending,
    SubscriptionCause.appUninstalled => l.adminHookReasonUninstalled,
    SubscriptionCause.unknown || null =>
      subscription.state == SubscriptionState.disabled
          ? l.adminHookReasonNone
          : null,
  };
}
