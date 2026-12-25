// SPDX-License-Identifier: Apache-2.0

/// E1 Server address (docs/spec/01-product.md 5.6, R-PR-14).
library;

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import 'onboarding_card.dart';
import 'onboarding_controller.dart';

/// One field for the address of the instance and "Connect".
///
/// The result line follows [status]: no instance, an invalid certificate (no way on, no
/// exception button, R-PR-14), not set up yet with the pointer to the setup wizard, "App too
/// old" with [minVersion] and, when the build has an update path, the action [onUpdate]
/// (18 9 item 2), or local data the device cannot read with the action [onReset]. Enter
/// connects.
class ServerAddressScreen extends StatefulWidget {
  /// Creates the screen.
  const ServerAddressScreen({
    super.key,
    required this.address,
    required this.status,
    required this.onConnect,
    this.minVersion,
    this.onUpdate,
    this.onReset,
    this.onLogInAgain,
  });

  /// The address to show in the field.
  final String address;

  /// The result of the last attempt.
  final ServerStatus status;

  /// The version the instance requires, for [ServerStatus.appTooOld].
  final String? minVersion;

  /// Connects to the typed address.
  final ValueChanged<String> onConnect;

  /// Opens the update path of the build, or null when it has none; offered with
  /// [ServerStatus.appTooOld] only.
  final VoidCallback? onUpdate;

  /// Resets the local data of the instance, or null; offered with
  /// [ServerStatus.localDataUnreadable] only.
  final VoidCallback? onReset;

  /// Ends the stored session, so the person logs in as a new device, or null; offered with
  /// [ServerStatus.deviceKeyUnusable] only.
  final VoidCallback? onLogInAgain;

  @override
  State<ServerAddressScreen> createState() => _ServerAddressScreenState();
}

class _ServerAddressScreenState extends State<ServerAddressScreen> {
  late final TextEditingController _address = TextEditingController(
    text: widget.address,
  );

  @override
  void didUpdateWidget(ServerAddressScreen old) {
    super.didUpdateWidget(old);
    // The suggested or remembered address arrives after the first frame; it never replaces
    // what the person typed meanwhile (issue 1295).
    if (old.address != widget.address && _address.text == old.address) {
      _address.text = widget.address;
    }
  }

  @override
  void dispose() {
    _address.dispose();
    super.dispose();
  }

  bool get _busy => widget.status == ServerStatus.connecting;

  void _connect() {
    if (!_busy) widget.onConnect(_address.text);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final (tone, text) = switch (widget.status) {
      ServerStatus.idle || ServerStatus.connecting => (null, null),
      ServerStatus.invalidAddress => (
        DsTone.danger,
        l.onboardingAddressInvalid,
      ),
      ServerStatus.noInstance => (DsTone.danger, l.onboardingNoInstance),
      ServerStatus.keychainUnavailable => (
        DsTone.danger,
        l.onboardingKeychainUnavailable,
      ),
      ServerStatus.deviceKeyUnusable => (
        DsTone.warning,
        l.onboardingDeviceKeyUnusable,
      ),
      ServerStatus.openFailed => (DsTone.danger, l.onboardingOpenFailed),
      ServerStatus.localDataUnreadable => (
        DsTone.danger,
        l.onboardingLocalDataUnreadable,
      ),
      ServerStatus.certificateInvalid => (
        DsTone.danger,
        l.onboardingCertificateInvalid,
      ),
      ServerStatus.notSetUp => (DsTone.info, l.onboardingNotSetUp),
      ServerStatus.appTooOld => (
        DsTone.warning,
        l.onboardingAppTooOld(widget.minVersion ?? ''),
      ),
    };
    // The one action of the result line: the update path, the reset of the local data or the
    // new registration.
    final (action, actionLabel) = switch (widget.status) {
      ServerStatus.appTooOld => (widget.onUpdate, l.updateGet),
      ServerStatus.localDataUnreadable => (
        widget.onReset,
        l.onboardingResetLocalData,
      ),
      ServerStatus.deviceKeyUnusable => (
        widget.onLogInAgain,
        l.onboardingLogInAgain,
      ),
      _ => (null, null),
    };
    return OnboardingCard(
      onEnter: _connect,
      children: [
        const BrandMark(),
        cardGap,
        CardTitle(l.onboardingConnectTitle),
        cardGap,
        TextField(
          key: const ValueKey('e1.address'),
          controller: _address,
          enabled: !_busy,
          keyboardType: TextInputType.url,
          autocorrect: false,
          decoration: InputDecoration(labelText: l.onboardingServerAddress),
        ),
        cardGap,
        FilledButton(
          key: const ValueKey('e1.connect'),
          onPressed: _busy ? null : _connect,
          child: Text(_busy ? l.onboardingConnecting : l.onboardingConnect),
        ),
        if (tone != null && text != null) ...[
          cardGap,
          DsBanner(
            key: ValueKey('e1.status.${widget.status.name}'),
            tone: tone,
            text: text,
            liveRegion: true,
            actionLabel: action == null ? null : actionLabel,
            onAction: action,
          ),
        ],
      ],
    );
  }
}
