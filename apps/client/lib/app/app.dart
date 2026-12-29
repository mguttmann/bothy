// SPDX-License-Identifier: Apache-2.0

/// The app widget: theme, languages, router and deep links (docs/spec/15-client-architecture.md
/// 4 and 11).
library;

import 'dart:async';
import 'dart:ui' show AppExitResponse, SemanticsActionEvent;

import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart' show ChannelId, ChannelKind;
import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:l10n/l10n.dart';

import '../admin/admin_route.dart';
import '../cloud/cloud_bar.dart';
import '../desktop/providers.dart';
import '../keyboard/app_shortcuts.dart' show KeyboardWindowScope;
import '../keyboard/menu_bar.dart';
import '../lock/app_lock_controller.dart';
import '../lock/lock_screen.dart';
import '../lock/providers.dart';
import '../notifications/in_app_banner.dart';
import '../notifications/providers.dart';
import '../notifications/push_provider.dart';
import '../onboarding/onboarding_controller.dart';
import '../onboarding/onboarding_screen.dart';
import '../phone/phone_shell.dart';
import '../phone/privacy_cover.dart';
import '../platform/lifecycle.dart';
import '../settings/settings_providers.dart';
import '../settings/settings_shell.dart';
import '../share/providers.dart';
import '../share/share_route.dart';
import '../status/status_route.dart';
import '../telemetry/telemetry_providers.dart';
import 'app_platform.dart';
import 'code_block_preference.dart';
import 'deep_links.dart';
import 'form_factor.dart';
import 'layout/desktop_shell.dart';
import 'providers/ports.dart';
import 'providers/session.dart';
import 'providers/settings.dart';
import 'rich_clipboard.dart';
import 'router.dart';

/// The app on the desktop and on the phone.
///
/// Builds one [GoRouter] whose redirect follows the [OnboardingController] (`redirectFor`):
/// signed out, every content path leads to the current onboarding screen and is kept until the
/// login; signed in, the main view shows the path: the columns of [DesktopShell] on the
/// desktop, the tabs and stacks of [PhoneShell] on the phone (the same paths of 15 11, the
/// layout by the form factor of the build; brief M5-02 Design note 2). Links of the URL scheme
/// from the runner ([DeepLinkSource]) go to the router. The window title is the product name of
/// the instance after discovery and the build's app name before (fixed requirement 20). On the
/// phone the privacy cover hides the content while the app is not in front (01 5.6 E6), the
/// app lock of M5-08 sends every route to E6 while it is closed, and a hint of the gateway
/// shows as a banner over the content (13 4.6 item 1, `InAppBannerHost`).
class ClientApp extends ConsumerStatefulWidget {
  /// Creates the app.
  const ClientApp({super.key});

  @override
  ConsumerState<ClientApp> createState() => _ClientAppState();
}

class _ClientAppState extends ConsumerState<ClientApp> {
  final ValueNotifier<OnboardingStep> _step = ValueNotifier(
    OnboardingStep.server,
  );
  late final GoRouter _router;
  StreamSubscription<Uri>? _links;
  StreamSubscription<String>? _notificationTargets;
  StreamSubscription<String>? _pushTargets;
  StreamSubscription<Object?>? _shares;
  String? _kept;
  late final FormFactor _formFactor = ref.read(appPortsProvider).formFactor;

  /// The privacy cover of the phone; the desktop has none (a window without focus stays
  /// visible and shows its content).
  late final PrivacyCover? _cover = _formFactor.isPhone ? PrivacyCover() : null;

  /// The app lock of the signed-in phone, or null (brief M5-08).
  AppLockController? _lock;

  /// Sends the collected app metrics when the app moves to the background, where iOS and
  /// Android may end the process without asking, and before the app quits (brief M4-31 Design
  /// note 2).
  late final AppLifecycleListener _exit = AppLifecycleListener(
    onHide: () => unawaited(ref.read(metricsSenderProvider)?.flush()),
    onExitRequested: () async {
      await ref.read(metricsSenderProvider)?.flush();
      return AppExitResponse.exit;
    },
  );

  @override
  void initState() {
    super.initState();
    _syncStep(rebuild: false);
    ref.listenManual(appLockProvider, (_, _) => _syncStep());
    // A start that shows an onboarding screen waits for a person: no cold start (15 19).
    ref.listenManual(
      onboardingControllerProvider.select(
        (s) => s.starting || s.step == OnboardingStep.signedIn,
      ),
      (_, straight) {
        if (!straight) ref.read(appMeasurementsProvider).coldStartWaited();
      },
      fireImmediately: true,
    );
    HardwareKeyboard.instance.addHandler(_onKey);
    SemanticsBinding.instance.addSemanticsActionListener(_onSemanticsAction);
    ServicesBinding.instance.accessibilityFocus.addListener(_onAssistiveUse);
    _router = GoRouter(
      // The navigator of the ports: the step-up dialog of the auth session opens over it.
      navigatorKey: ref.read(appPortsProvider).navigatorKey,
      initialLocation: _step.value == OnboardingStep.signedIn
          ? '/'
          : _step.value.path,
      refreshListenable: _step,
      redirect: (context, state) => redirectFor(
        state.uri,
        _step.value,
        keep: (path) => _kept = path,
        takeKept: () {
          final kept = _kept;
          _kept = null;
          return kept;
        },
      ),
      routes: appRoutes(phone: _formFactor.isPhone),
      // Every unknown path: the shell parses it and shows "Not found or no access"
      // (01 6.7).
      errorPageBuilder: _formFactor.isPhone ? _phonePage : null,
      errorBuilder: _formFactor.isPhone ? null : _shell,
    );
    _exit;
    _cover;
    // A clicked notification, on the phone a tapped banner, opens its thread at the message
    // through the router (15 11, brief M4-30 Design note 2).
    _notificationTargets = ref
        .read(desktopNotificationsProvider)
        .targets
        .listen((path) {
          if (!mounted) return;
          // The window may be hidden in the notification area; the click brings it back.
          unawaited(ref.read(windowBehaviorProvider).open());
          _router.go(path, extra: const ExternalLink());
        });
    // iOS, macOS (M5-04) and Android (M5-05): a tapped push opens its thread at the message
    // (15 11); the first history the person opens is the moment to ask for the notification
    // permission.
    final push = ref.read(pushPlatformProvider);
    if (push != null) {
      _pushTargets = push.targets.listen((path) {
        if (mounted) _router.go(path, extra: const ExternalLink());
      });
      unawaited(push.listen());
      _router.routerDelegate.addListener(_onRoute);
    }
    // Android (M5-06): a share from another app opens the target sheet; the share waits there
    // until the person sends or cancels it, also through a login.
    final android = ref.read(appPortsProvider).androidShare;
    if (android != null) {
      _shares = android.shares.listen((content) {
        ref.read(pendingShareProvider.notifier).put(content);
        if (mounted) _router.go('/share');
      });
      unawaited(android.listen());
    }
    final deepLinks = ref.read(appPortsProvider).deepLinks;
    _links = deepLinks.links.listen(_open);
    unawaited(
      deepLinks.takePending().then((links) {
        for (final link in links) {
          _open(link);
        }
      }),
    );
  }

  /// The person opened a history, the moment to ask for the notification permission: a thread
  /// under `/t/<id>`, and the main history a text channel shows under `/c/<id>` (the post list
  /// of a forum is none; docs/decisions.d/AUD-client-app-01.md).
  void _onRoute() {
    final uri = _router.routerDelegate.currentConfiguration.uri;
    if (uri.path.startsWith('/t/')) {
      unawaited(ref.read(pushPlatformProvider)?.threadOpened());
    } else if (parseLocation(uri) case ChannelLocation(:final channelId)) {
      unawaited(_textChannelOpened(channelId));
    }
  }

  Future<void> _textChannelOpened(ChannelId channelId) async {
    final db = ref.read(localDatabaseProvider);
    final channel = await db?.structureDao.channelById(channelId);
    if (!mounted || channel == null) return;
    if (channel.kind == ChannelKind.forum || channel.mainThreadId == null) {
      return;
    }
    await ref.read(pushPlatformProvider)?.threadOpened();
  }

  /// The onboarding step for the router: E6 while the lock of the signed-in phone is closed
  /// (`routeStep`); follows the lock's changes. A new lock rebuilds the app at once, so a lock
  /// that is still deciding at a cold start covers the content in the same frame as the
  /// signed-in route ([rebuild] is false only in `initState`, before the first build).
  void _syncStep({bool rebuild = true}) {
    final lock = ref.read(appLockProvider);
    final changed = !identical(lock, _lock);
    if (changed) {
      _lock?.removeListener(_onLock);
      _lock = lock?..addListener(_onLock);
    }
    _step.value = routeStep(ref.read(onboardingControllerProvider).step, lock);
    if (_step.value == OnboardingStep.locked) {
      ref.read(appMeasurementsProvider).coldStartWaited();
    }
    if (changed && rebuild && mounted) setState(() {});
  }

  void _onLock() {
    _syncStep();
    if (mounted) setState(() {});
  }

  /// A key event is activity of the person for the app lock (Design note 2).
  bool _onKey(KeyEvent event) {
    _lock?.recordActivity();
    return false;
  }

  /// What a person does through a screen reader or a switch control is activity as well and
  /// never arrives as a pointer event (docs/decisions.d/AUD-client-app-01.md): an action for a
  /// node (a double tap, a swipe that scrolls) is a semantics action, and the focus of the
  /// screen reader moving to another node changes `ServicesBinding.accessibilityFocus`.
  void _onSemanticsAction(SemanticsActionEvent event) => _onAssistiveUse();

  void _onAssistiveUse() => _lock?.recordActivity();

  void _open(Uri link) {
    final ports = ref.read(appPortsProvider);
    final path = pathOfExternalLink(
      link,
      ports.branding.urlScheme,
      // Only an Android build declares App Links of its public domain (D-M5-03-2).
      appLinksHost: ports.platform == AppPlatform.android
          ? ports.branding.associatedDomain
          : '',
    );
    if (path != null && mounted) _router.go(path, extra: const ExternalLink());
  }

  @override
  void dispose() {
    unawaited(_links?.cancel());
    unawaited(_notificationTargets?.cancel());
    unawaited(_pushTargets?.cancel());
    unawaited(_shares?.cancel());
    if (_pushTargets != null) _router.routerDelegate.removeListener(_onRoute);
    HardwareKeyboard.instance.removeHandler(_onKey);
    SemanticsBinding.instance.removeSemanticsActionListener(_onSemanticsAction);
    ServicesBinding.instance.accessibilityFocus.removeListener(_onAssistiveUse);
    _lock?.removeListener(_onLock);
    _exit.dispose();
    _cover?.dispose();
    _router.dispose();
    _step.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    ref.listen(
      onboardingControllerProvider.select((s) => s.step),
      (_, _) => _syncStep(),
    );
    // The sender while signed in and the crash path by the privacy switches (M4-31).
    ref.watch(appTelemetryProvider);
    // The window in the notification area and the tray icon on Windows (M4-30).
    ref.watch(desktopShellProvider);
    // The tray entry that stops the owner's computer sessions (CU-07, 27 11 item 4).
    ref.watch(computerTrayProvider);
    // The accounts in the menu bar or the notification area (28 18.9), when turned on.
    ref.watch(cloudBarProvider);
    ref.listen(cloudBarOpenedProvider, (_, _) {
      unawaited(ref.read(windowBehaviorProvider).open());
      _router.go(cloudPath);
    });
    // An account chosen in that panel: the page of the accounts asks for the confirmation.
    ref.listen(cloudWishProvider, (_, wish) {
      if (wish == null) return;
      unawaited(ref.read(windowBehaviorProvider).open());
      _router.go(const CloudLocation(CloudSection.accounts).path);
    });
    // Push on iOS, macOS and Android follows the signed-in account (M5-04, M5-05).
    ref.watch(pushPlatformProvider);
    // Sharing on iOS and macOS follows the signed-in account (M5-06).
    ref.watch(appleShareProvider);
    // The phone shows the hints of the gateway as a banner over its content (13 4.6 item 1).
    final banners = ref.watch(inAppBannersProvider);
    final instance = ref.watch(currentInstanceProvider);
    final branding = ref.watch(appPortsProvider).branding;
    final media = MediaQuery.maybeOf(context);
    final dsContext = ref.watch(
      appearanceProvider(
        media?.platformBrightness ?? Brightness.light,
        media?.disableAnimations ?? false,
      ),
    );
    // 01 9: the language follows `users.locale`; without one the system language applies.
    final userLocale = ref.watch(profileControllerProvider).value?.locale;
    return MaterialApp.router(
      locale: userLocale == null
          ? null
          : resolveAppLocale(userLocale: userLocale, systemLocales: const []),
      title: instance?.productName ?? branding.appName,
      debugShowCheckedModeBanner: false,
      localizationsDelegates: AppLocalizations.localizationsDelegates,
      supportedLocales: AppLocalizations.supportedLocales,
      localeListResolutionCallback: (locales, supported) =>
          resolveAppLocale(systemLocales: locales ?? const []),
      theme: buildDsTheme(dsContext),
      routerConfig: _router,
      // M4-24: one menu bar of macOS for the whole app; its items run in the shell on screen.
      builder: (context, child) {
        // One visible focus ring for every control at one place (01 8, WCAG 2.4.7), and the
        // keyboard closes on a tap outside a text field on every screen, dialogs included.
        final page = child ?? const SizedBox.shrink();
        final content = DsFocusRing(
          child: DsKeyboardDismiss(
            // The shells of this window register their shortcut handlers here, and the menu
            // bar runs its items in the newest of them.
            child: KeyboardWindowScope(
              child: AppMenuBar(
                appName: instance?.productName ?? branding.appName,
                // No banner while signed out or behind the closed app lock (E6): its title and
                // text are content. The step is the one the router's redirect follows.
                child: banners == null
                    ? page
                    : ValueListenableBuilder<OnboardingStep>(
                        valueListenable: _step,
                        child: page,
                        builder: (context, step, page) => InAppBannerHost(
                          banners: banners,
                          visible: step == OnboardingStep.signedIn,
                          child: page!,
                        ),
                      ),
              ),
            ),
          ),
        );
        final cover = _cover;
        return FormFactorScope(
          formFactor: _formFactor,
          // M4-48: a quote block copies as plain text and HTML (01 6.12 item 4).
          child: DsClipboardScope(
            clipboard: const PlatformRichClipboard(),
            // M4-49: code blocks wrap or scroll by the choice of this device (01 6.14).
            child: CodeBlockPreferenceScope(
              child: DsThemeScope(
                dsContext: dsContext,
                child: cover == null
                    ? content
                    : PrivacyCoverHost(
                        cover: cover,
                        productName: instance?.productName ?? branding.appName,
                        logo: instance?.logo,
                        hidden: lockHidesContent(_lock),
                        // Every pointer event is activity of the person for the app lock.
                        child: Listener(
                          behavior: HitTestBehavior.translucent,
                          onPointerDown: (_) => _lock?.recordActivity(),
                          onPointerMove: (_) => _lock?.recordActivity(),
                          onPointerSignal: (_) => _lock?.recordActivity(),
                          child: content,
                        ),
                      ),
              ),
            ),
          ),
        );
      },
    );
  }
}

/// The onboarding screens. E6 comes without a page transition: a transition would keep the
/// content it replaces painted while it runs (brief M5-08, fixed requirement 12).
GoRoute _onboardingRoute() => GoRoute(
  path: '/onboarding/:step',
  pageBuilder: (context, state) {
    final location = parseLocation(state.uri);
    final step = location is OnboardingLocation
        ? location.step
        : OnboardingStep.server;
    final screen = OnboardingScreen(step: step);
    return step == OnboardingStep.locked
        ? NoTransitionPage<void>(key: state.pageKey, child: screen)
        : MaterialPage<void>(key: state.pageKey, child: screen);
  },
);

/// The routes of the app: the phone's or the desktop's. Every path [parseLocation] knows has a
/// route here, so none goes through the error builder, which is only for unknown paths.
///
/// [desktopShell] builds the desktop shell for a location; a test passes a probe.
@visibleForTesting
List<RouteBase> appRoutes({
  required bool phone,
  Widget Function(Uri location) desktopShell = _desktopShell,
}) => phone ? _phoneRoutes() : _desktopRoutes(desktopShell);

/// The phone: every content path, the settings and the administration show the one
/// [PhoneShell] under one page key, so the shell and its tabs stay while the path changes.
List<RouteBase> _phoneRoutes() => [
  _onboardingRoute(),
  for (final path in const [
    '/',
    '/s/:id',
    '/c/:id',
    '/c/:id/new',
    '/t/:id',
    '/running',
    '/running/:id',
    '/mentions',
    // "Live" of the sidebar (D12).
    '/live',
    // The area Cloud of an owner (28 18).
    '/cloud',
    '/cloud/:section',
    '/cloud/:section/:id',
    '/search',
    // The terminal view of a host and the hint without one (01 D11, M4-36).
    '/hosts',
    '/hosts/:id',
    '/settings',
    '/settings/:section',
    '/status',
    '/admin',
    '/admin/:section',
    '/admin/:section/:id',
  ])
    GoRoute(path: path, pageBuilder: _phonePage),
  GoRoute(
    path: '/share',
    pageBuilder: (context, state) =>
        const NoTransitionPage<void>(child: ShareRoute()),
  ),
];

Page<void> _phonePage(BuildContext context, GoRouterState state) =>
    NoTransitionPage<void>(
      key: const ValueKey('phone.shell.page'),
      child: PhoneShell(
        location: state.uri,
        external: state.extra is ExternalLink,
      ),
    );

/// The desktop: every content path shows the one [DesktopShell] under one page key, so a
/// change from `/c/<id>` to `/t/<id>` keeps the shell's element tree, focus, scroll positions
/// and shortcut registry with no page transition between them (client-shell-7). Settings,
/// status and the administration are pages of their own.
List<RouteBase> _desktopRoutes(Widget Function(Uri location) shell) {
  Page<void> page(BuildContext context, GoRouterState state) => MaterialPage(
    key: const ValueKey('desktop.shell.page'),
    child: shell(state.uri),
  );
  return [
    GoRoute(path: '/', pageBuilder: page),
    _onboardingRoute(),
    GoRoute(path: '/share', builder: (context, state) => const ShareRoute()),
    GoRoute(
      path: '/settings',
      redirect: (context, state) => SettingsSection.appearance.path,
    ),
    GoRoute(
      path: '/settings/:section',
      builder: (context, state) =>
          SettingsShell(segment: state.pathParameters['section']),
    ),
    // The status page of 16 12 (M7-21).
    GoRoute(
      path: '/status',
      builder: (context, state) => const DesktopStatusRoute(),
    ),
    // The administration of admin_ui (brief M4-26): the shell parses the rest of the
    // path and shows "Not found or no access" for a path without a screen.
    for (final path in const [
      '/admin',
      '/admin/:section',
      '/admin/:section/:id',
    ])
      GoRoute(
        path: path,
        builder: (context, state) => AdminRoute(uri: state.uri),
      ),
    for (final path in const [
      '/s/:id',
      '/c/:id',
      // The new chat view of a forum (01 6.8 item 8, M4-41).
      '/c/:id/new',
      '/t/:id',
      '/running',
      '/running/:id',
      '/mentions',
      // "Live" of the sidebar (D12).
      '/live',
      // The area Cloud of an owner (28 18).
      '/cloud',
      '/cloud/:section',
      '/cloud/:section/:id',
      '/search',
      // The terminal view of a host and the hint without one (01 D11, M4-36).
      '/hosts',
      '/hosts/:id',
    ])
      GoRoute(path: path, pageBuilder: page),
  ];
}

Widget _desktopShell(Uri location) => DesktopShell(location: location);

Widget _shell(BuildContext context, GoRouterState state) =>
    _desktopShell(state.uri);
