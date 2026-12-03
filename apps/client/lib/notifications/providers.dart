// SPDX-License-Identifier: Apache-2.0

/// The wiring of the local notifications (brief M4-30; docs/spec/13-push-notifications.md
/// 4.6 and 5.3): the events of the signed-in engine go through the [NotificationRouter] to the
/// presenter of the ports on the desktop and to the in-app banner on the phone, and the
/// targets of clicked notifications go to the app's router.
library;

import 'dart:async';

import 'package:domain/domain.dart';
import 'package:flutter/widgets.dart';
import 'package:l10n/l10n.dart';
import 'package:riverpod_annotation/riverpod_annotation.dart';
import 'package:sync_engine/sync_engine.dart';

import '../app/providers/ports.dart';
import '../app/providers/session.dart';
import '../settings/settings_providers.dart';
import 'in_app_banner.dart';
import 'notification_router.dart';
import 'push_provider.dart';

part 'providers.g.dart';

/// The app paths of clicked notifications and tapped banners, for the app's router.
final class DesktopNotifications {
  /// Creates the value over [targets].
  const DesktopNotifications(this.targets);

  /// The app path of every clicked notification, for example `/t/<thread>?m=<message>`.
  final Stream<String> targets;
}

/// Whether the app reports a hint it showed to the push runner (13 4.7): only while the sync
/// engine acknowledged it too, so the desktop always and a phone only in the foreground. A phone
/// in the background did not acknowledge the hint, and its fallback push must still show.
bool reportsShownHints({required bool phone, required AppActivity activity}) =>
    !phone || activity == AppActivity.foreground;

/// The banners of the phone app, or null on the desktop: a phone is connected only while it is
/// in front, so it shows the hints of the gateway inside the app instead of as notifications
/// of the system (13 4.6 item 1; docs/decisions.d/AUD-client-app-01.md). The app widget lays
/// them over its content with an `InAppBannerHost`.
@Riverpod(keepAlive: true)
InAppBanners? inAppBanners(Ref ref) {
  if (!ref.watch(appPortsProvider).formFactor.isPhone) return null;
  final banners = InAppBanners();
  ref.onDispose(() => unawaited(banners.dispose()));
  return banners;
}

/// Shows `notification.created` of the signed-in engine while the app is connected: as local
/// notifications on Windows and macOS (13 5.3, D-M4-30-5), as the in-app banner on iOS and
/// Android ([inAppBanners], with the same rules of the [NotificationRouter]), and removes the
/// notification or the banner of a thread once the person has read it (01 10.3,
/// [NotificationRouter.onCountChange]); the app widget listens to its
/// [DesktopNotifications.targets].
@Riverpod(keepAlive: true)
DesktopNotifications desktopNotifications(Ref ref) {
  final ports = ref.watch(appPortsProvider);
  final banners = ref.watch(inAppBannersProvider);
  final targets = StreamController<String>.broadcast();
  final router = NotificationRouter(
    presenter: banners ?? ports.notifications,
    texts: () => lookupAppLocalizations(
      resolveAppLocale(
        userLocale: ref.read(profileControllerProvider).value?.locale,
        systemLocales: WidgetsBinding.instance.platformDispatcher.locales,
      ),
    ),
    appName: () =>
        ref.read(currentInstanceProvider)?.productName ??
        ports.branding.appName,
    // Open in the focused window that is not idle: the focus the app sends (04 6.2).
    isOpenAndFocused: (thread) {
      final engine = ref.read(syncEngineProvider);
      return engine != null &&
          !engine.focus.idle &&
          engine.focus.threads.contains(thread);
    },
    unreadOf: (thread) =>
        ref.read(syncEngineProvider)?.catchUp.countsOf(thread).unread ?? 0,
    navigate: targets.add,
    localChannelName: (thread) async {
      final db = ref.read(localDatabaseProvider);
      final t = await db?.threadsDao.byId(thread);
      if (db == null || t == null) return null;
      return (await db.structureDao.channelById(t.channelId))?.name;
    },
    // 15 16.1: the notable steps go to the local diagnostic log, without content.
    log: ports.diagnostics.sink('notifications'),
    // 13 4.7: the fallback push of a hint the app showed itself shows no second notification.
    // Only while the engine acknowledges too (desktop always, phone in front): a phone in the
    // background did not acknowledge, so its push must still show.
    onShown: (n) {
      if (!reportsShownHints(
        phone: ports.formFactor.isPhone,
        activity: ports.lifecycle.current,
      )) {
        return;
      }
      unawaited(
        ref.read(pushPlatformProvider)?.hintShown(n.nid) ??
            Future<void>.value(),
      );
    },
  );
  final clicks = router.listen();
  StreamSubscription<NotificationCreated>? events;
  StreamSubscription<ThreadId>? counts;
  void bind(SyncEngine? engine) {
    unawaited(events?.cancel());
    unawaited(counts?.cancel());
    events = engine?.notifications.listen((n) => unawaited(router.onEvent(n)));
    // The counts say when a thread was read, here or on another device (`read_state.updated`,
    // or the snapshot after a time without a connection): the router then removes its
    // notification or its banner (01 10.3). They are also reported without a read, so the
    // router decides.
    counts = engine?.catchUp.countChanges.listen(
      (thread) => unawaited(router.onCountChange(thread)),
    );
    // A banner of the account that ended names its content: it goes with the engine.
    if (engine == null) banners?.clear();
  }

  ref.listen(syncEngineProvider, (_, engine) => bind(engine));
  bind(ref.read(syncEngineProvider));
  ref.onDispose(() {
    unawaited(events?.cancel());
    unawaited(counts?.cancel());
    unawaited(clicks.cancel());
    unawaited(targets.close());
  });
  return DesktopNotifications(targets.stream);
}
