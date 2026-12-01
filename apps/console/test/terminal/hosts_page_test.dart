// SPDX-License-Identifier: Apache-2.0

import 'package:admin_ui/admin_ui.dart';
import 'package:console/console.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:terminal_ui/terminal_ui.dart';

import '../admin/admin_fakes.dart';
import '../support/fakes.dart';
import 'terminal_fakes.dart';

const _openKey = ValueKey('console.terminal.open');
const _paneKey = ValueKey('console.terminal.pane');

/// A signed-in console with "Build host" and the passkey step-up.
TestBrowser _signedIn() {
  final b = TestBrowser();
  adminRoutes(b.server);
  terminalRoutes(b.server);
  b.server.routes['GET /api/v1/console/session'] = (_) =>
      Answer(200, adminSession());
  b.server.routes['POST /api/v1/auth/step-up/challenge'] = (_) => Answer(200, {
    'challenge_id': '0192f4a0-7b1c-747c-835d-13eca158d3c0',
    'challenge': 'Zm9vYmFy',
    'passkey_options': {'challenge': 'Zm9vYmFy', 'rpId': 'chat.example.com'},
    'expires_at': '2026-10-10T09:35:00.000Z',
  });
  b.server.routes['POST /api/v1/auth/step-up/passkey'] = (_) =>
      const Answer(200, stepUpResult);
  return b;
}

Future<ConsoleController> _pump(
  WidgetTester tester,
  TestBrowser b,
  FakeSockets sockets,
  FakePinDatabase pins, {
  required String location,
}) async {
  tester.view.physicalSize = const Size(1600, 1200);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(
    ConsoleApp(
      environment: b.environment,
      initialLocation: Uri.parse(location),
      locale: const Locale('en'),
      terminalPorts: ConsoleTerminalPorts(
        connect: sockets.connect,
        pins: pins,
        openLink: (_) {},
      ),
    ),
  );
  await tester.pumpAndSettle();
  return ConsoleApp.controllerOf(tester.element(find.byType(Navigator).first));
}

/// A TerminalSession body on "Build host": [id] of [userId] in [state].
Map<String, Object?> _session(
  String id, {
  String userId = '0192f4a0-7b1c-7f89-8d6b-6960453241bc',
  String state = 'detached',
}) => {
  ...(grantBody()['session']! as Map<String, Object?>),
  'id': id,
  'user_id': userId,
  'state': state,
  if (state == 'detached') 'detached_at': '2026-10-10T09:40:00.000Z',
};

/// Lists the own detached session [terminalSessionId], a closed own one and one of Sam.
void _listedSessions(TestBrowser b) {
  b.server.routes['GET /api/v1/terminal/sessions'] = (_) => Answer(200, {
    'items': [
      _session(terminalSessionId),
      _session('0192f4a0-7b1c-7b22-9d4f-5a6b7c8d9e10', state: 'closed'),
      _session('0192f4a0-7b1c-7b22-9d4f-5a6b7c8d9e11', userId: samId),
    ],
  });
}

void main() {
  group('Running sessions (issue 678)', () {
    testWidgets('the page of a host lists the own running sessions; a tap shows '
        'one detached with Reattach, End and the remaining time', (tester) async {
      final b = _signedIn();
      _listedSessions(b);
      await _pump(
        tester,
        b,
        FakeSockets(),
        FakePinDatabase(),
        location: '/hosts/$buildHostId',
      );
      // A8 counts the sessions of the host as well; every read names the host.
      final reads = b.server.to('GET', '/api/v1/terminal/sessions');
      expect(reads, isNotEmpty);
      expect(reads.map((r) => r.query['host_id']), everyElement(buildHostId));
      final list = find.byKey(const ValueKey('console.terminal.sessions'));
      expect(list, findsOneWidget);
      expect(find.text('Running sessions'), findsOneWidget);
      // Only the own session that is not closed.
      expect(find.byKey(const ValueKey('terminal.sessions.0')), findsOneWidget);
      expect(find.byKey(const ValueKey('terminal.sessions.1')), findsNothing);
      expect(find.textContaining('Detached since'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('terminal.sessions.0')));
      await tester.pumpAndSettle();
      final pane = tester.widget<TerminalPane>(find.byKey(_paneKey));
      expect(pane.controller.state.phase, TerminalPhase.detached);
      expect(pane.controller.state.sessionId, terminalSessionId);
      expect(pane.maxSessionDuration, isNotNull);
      bool enabled(String key) =>
          tester.widget<OutlinedButton>(find.byKey(ValueKey(key))).onPressed !=
          null;
      expect(enabled('console.terminal.reattach'), isTrue);
      expect(enabled('console.terminal.end'), isTrue);
      // A detached session keeps running; "Back to host" shows the list again.
      expect(enabled('console.terminal.close'), isTrue);
      expect(enabled('console.terminal.detach'), isFalse);

      await tester.tap(find.byKey(const ValueKey('console.terminal.end')));
      await tester.pumpAndSettle();
      expect(
        b.server.to(
          'POST',
          '/api/v1/terminal/sessions/$terminalSessionId/close',
        ),
        hasLength(1),
      );
      await tester.tap(find.byKey(const ValueKey('console.terminal.close')));
      await tester.pumpAndSettle();
      expect(find.byKey(_paneKey), findsNothing);
      expect(list, findsOneWidget);
    });

    testWidgets('"Reattach" in the list attaches with the passkey step-up', (
      tester,
    ) async {
      final b = _signedIn();
      _listedSessions(b);
      final sockets = FakeSockets();
      // The console needs a fresh passkey for every attach (24 6.2): the first answer asks.
      var attaches = 0;
      b.server.routes['POST /api/v1/terminal/sessions/$terminalSessionId/attach'] =
          (_) => attaches++ == 0
          ? const Answer(401, {
              'code': 'step_up_required',
              'status': 401,
              'reason': 'passkey_required',
            })
          : Answer(200, grantBody());
      await _pump(
        tester,
        b,
        sockets,
        FakePinDatabase(),
        location: '/hosts/$buildHostId',
      );
      await tester.tap(
        find.byKey(const ValueKey('terminal.sessions.0.reattach')),
      );
      await tester.pumpAndSettle();
      final passkey = find.byKey(const ValueKey('consoleStepUp.passkey'));
      expect(passkey, findsOneWidget);
      await tester.tap(passkey);
      await tester.pumpAndSettle();
      expect(b.passkeys.calls.single['userVerification'], 'required');
      expect(
        b.server.to(
          'POST',
          '/api/v1/terminal/sessions/$terminalSessionId/attach',
        ),
        hasLength(2),
      );
      expect(
        sockets.opened.single.url,
        Uri.parse('wss://chat.example.com$streamPath'),
      );
    });

    testWidgets('a list that cannot be read says so and keeps the page', (
      tester,
    ) async {
      final b = _signedIn();
      b.server.routes['GET /api/v1/terminal/sessions'] = (_) =>
          const Answer(503, {'code': 'unavailable', 'status': 503});
      await _pump(
        tester,
        b,
        FakeSockets(),
        FakePinDatabase(),
        location: '/hosts/$buildHostId',
      );
      expect(find.text('The list could not be loaded.'), findsOneWidget);
      expect(find.byKey(_openKey), findsOneWidget);
    });
  });

  group('Hosts and terminal', () {
    test('the hosts page starts at the list of A8 and a host has a path', () {
      expect(
        ConsoleRoute.parse('/hosts')!.admin,
        const AdminLocation(AdminSection.hosts),
      );
      final detail = ConsoleRoute.parse('/hosts/$buildHostId')!;
      expect(detail.page, ConsolePage.hosts);
      expect(
        detail.admin,
        const AdminLocation(AdminSection.hosts, id: buildHostId),
      );
      expect(detail.path, '/hosts/$buildHostId');
    });

    testWidgets('the page shows A8 from admin_ui', (tester) async {
      final b = _signedIn();
      await _pump(
        tester,
        b,
        FakeSockets(),
        FakePinDatabase(),
        location: '/hosts',
      );
      expect(find.byType(HostsList), findsOneWidget);
      expect(find.text('Build host'), findsWidgets);
      // The list has no open action; a host's page has it.
      expect(find.byKey(_openKey), findsNothing);
    });

    testWidgets(
      'a host offers "Open terminal" and opens the pane over the console ports',
      (tester) async {
        final b = _signedIn();
        final sockets = FakeSockets();
        final c = await _pump(
          tester,
          b,
          sockets,
          FakePinDatabase(),
          location: '/hosts/$buildHostId',
        );
        expect(c.path, '/hosts/$buildHostId');
        expect(find.byType(HostDetail), findsOneWidget);
        expect(find.byKey(_openKey), findsOneWidget);
        await tester.tap(find.byKey(_openKey));
        await tester.pumpAndSettle();
        // The open dialog of terminal_ui with the console's pinning statement.
        expect(find.byType(OpenTerminalDialog), findsOneWidget);
        expect(
          find.byKey(const ValueKey('console.terminal.pinningNotice')),
          findsOneWidget,
        );
        await tester.tap(find.text('Confirm with passkey or device key'));
        await tester.pumpAndSettle();
        // The passkey step-up: only the passkey, then the browser asks.
        expect(
          find.byKey(const ValueKey('consoleStepUp.passkey')),
          findsOneWidget,
        );
        expect(
          find.byKey(const ValueKey('consoleStepUp.passwordField')),
          findsNothing,
        );
        await tester.tap(find.byKey(const ValueKey('consoleStepUp.passkey')));
        await tester.pumpAndSettle();
        expect(b.passkeys.calls.single['userVerification'], 'required');
        expect(
          b.server.to('POST', '/api/v1/auth/step-up/passkey'),
          hasLength(1),
        );
        expect(
          b.server.to('POST', '/api/v1/hosts/$buildHostId/terminal/sessions'),
          hasLength(1),
        );
        // The stream goes to the same origin; the pane and its controls are there.
        expect(
          sockets.opened.single.url,
          Uri.parse('wss://chat.example.com$streamPath'),
        );
        expect(find.byKey(_paneKey), findsOneWidget);
        expect(find.byType(TerminalPane), findsOneWidget);
        for (final key in [
          'console.terminal.detach',
          'console.terminal.reattach',
          'console.terminal.end',
          'console.terminal.close',
        ]) {
          expect(find.byKey(ValueKey(key)), findsOneWidget, reason: key);
        }
        // End closes the session on the server; Close returns to the host.
        await tester.tap(find.byKey(const ValueKey('console.terminal.end')));
        await tester.pumpAndSettle();
        expect(
          b.server.to(
            'POST',
            '/api/v1/terminal/sessions/$terminalSessionId/close',
          ),
          hasLength(1),
        );
        await tester.tap(find.byKey(const ValueKey('console.terminal.close')));
        await tester.pumpAndSettle();
        expect(find.byKey(_paneKey), findsNothing);
        expect(find.byType(HostDetail), findsOneWidget);
      },
    );

    testWidgets('an ID that is no host ID opens nothing and leaves no view', (
      tester,
    ) async {
      // console-terminal-ui-11: a typed path /hosts/<anything> left a controller behind.
      final b = _signedIn();
      await _pump(
        tester,
        b,
        FakeSockets(),
        FakePinDatabase(),
        location: '/hosts/not-a-host',
      );
      final terminals = tester
          .widget<ConsoleHostsPage>(find.byType(ConsoleHostsPage))
          .terminals;
      await terminals.open('not-a-host');
      await tester.pumpAndSettle();
      expect(terminals.of('not-a-host'), isNull);
      expect(find.byKey(_paneKey), findsNothing);
      expect(tester.takeException(), isNull);
    });

    testWidgets(
      'the leave keys move the focus from the terminal to its buttons',
      (tester) async {
        // a11y-2, WCAG 2.1.2: the terminal takes Tab, so a key with the platform modifier leaves.
        final b = _signedIn();
        await _pump(
          tester,
          b,
          FakeSockets(),
          FakePinDatabase(),
          location: '/hosts/$buildHostId',
        );
        await tester.tap(find.byKey(_openKey));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Confirm with passkey or device key'));
        await tester.pumpAndSettle();
        await tester.tap(find.byKey(const ValueKey('consoleStepUp.passkey')));
        await tester.pumpAndSettle();
        expect(
          find.byKey(const ValueKey('console.terminal.leaveHint')),
          findsOneWidget,
        );
        expect(find.textContaining('Ctrl+Shift+F6'), findsOneWidget);
        // Into the terminal: the screen takes the focus on a tap.
        await tester.tap(find.byType(TerminalScreenView));
        await tester.pump();
        final inTerminal = FocusManager.instance.primaryFocus!.context!;
        expect(
          find.ancestor(
            of: find.byWidget(inTerminal.widget),
            matching: find.byType(TerminalScreenView),
          ),
          findsOneWidget,
        );
        await tester.sendKeyDownEvent(LogicalKeyboardKey.controlLeft);
        await tester.sendKeyDownEvent(LogicalKeyboardKey.shiftLeft);
        await tester.sendKeyEvent(LogicalKeyboardKey.f6);
        await tester.sendKeyUpEvent(LogicalKeyboardKey.shiftLeft);
        await tester.sendKeyUpEvent(LogicalKeyboardKey.controlLeft);
        await tester.pump();
        // The first button that can act takes the focus: "End" while the stream connects.
        final focused = FocusManager.instance.primaryFocus!.context!;
        expect(
          find.ancestor(
            of: find.byWidget(focused.widget),
            matching: find.byKey(const ValueKey('console.terminal.end')),
          ),
          findsOneWidget,
        );
        // The tap's double-tap timer runs out.
        await tester.pump(const Duration(seconds: 1));
      },
    );

    testWidgets('logout ends the terminal view and deletes the pins', (
      tester,
    ) async {
      final b = _signedIn();
      b.server.routes['POST /api/v1/auth/logout'] = (_) => const Answer(204);
      final pins = FakePinDatabase();
      final sockets = FakeSockets();
      final c = await _pump(
        tester,
        b,
        sockets,
        pins,
        location: '/hosts/$buildHostId',
      );
      await tester.tap(find.byKey(_openKey));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Confirm with passkey or device key'));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('consoleStepUp.passkey')));
      await tester.pumpAndSettle();
      expect(find.byKey(_paneKey), findsOneWidget);
      await tester.tap(find.text('Log out'));
      await tester.pumpAndSettle();
      expect(pins.deletions, 1);
      expect(c.state, isA<ConsoleLoggedOut>());
      // The view is gone and its stream closed with it.
      expect(find.byKey(_paneKey), findsNothing);
      expect(sockets.opened.single.closedWith, isNotNull);
    });
  });
}
