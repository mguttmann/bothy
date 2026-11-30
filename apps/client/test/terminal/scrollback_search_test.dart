// SPDX-License-Identifier: Apache-2.0

// The search in the scrollback (01 7 "In the terminal"; issue 1250, AUD-PKG-R2-01/A5): the
// buffer is read once `client.terminal.search_debounce` after the last change of the query,
// not on every rebuild, and a matching line jumps the view to its place.

import 'dart:convert';
import 'dart:typed_data';

import 'package:domain/domain.dart' show AppConfig, AppConfigValues;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:terminal_ui/terminal_ui.dart';

import 'support.dart';

void main() {
  testWidgets('the search waits for the debounce and a match jumps to its '
      'line', (tester) async {
    final w = await TerminalWorld.create(tester);
    final c = await w.pump(tester);
    final tabs = await openShell(tester, c);
    final screen = tabs.current!.screen;
    screen.write(
      Uint8List.fromList(
        utf8.encode(
          List.generate(
            200,
            (i) => i == 40 ? 'needle at forty' : 'line $i',
          ).join('\r\n'),
        ),
      ),
    );
    await tester.pump();
    final revealed = <int>[];
    final shown = screen.onReveal;
    screen.onReveal = (line) {
      revealed.add(line);
      shown?.call(line);
    };

    await tester.tap(find.byType(TerminalScreenView));
    await tester.pump();
    await tester.sendKeyDownEvent(LogicalKeyboardKey.control);
    await tester.sendKeyDownEvent(LogicalKeyboardKey.shift);
    await tester.sendKeyEvent(LogicalKeyboardKey.keyF);
    await tester.sendKeyUpEvent(LogicalKeyboardKey.shift);
    await tester.sendKeyUpEvent(LogicalKeyboardKey.control);
    await tester.pump();
    expect(find.byKey(const ValueKey('terminal.search')), findsOneWidget);

    await tester.enterText(
      find.byKey(const ValueKey('terminal.search.field')),
      'needle',
    );
    await tester.pump();
    final match = find.byKey(const ValueKey('terminal.search.match.40'));
    expect(match, findsNothing, reason: 'not read before the debounce');
    await tester.pump(AppConfig.defaults().terminalSearchDebounce);
    await tester.pump();
    expect(match, findsOneWidget);

    await tester.tap(match);
    await tester.pump();
    expect(revealed, [40]);

    await tester.tap(find.byKey(const ValueKey('terminal.search.close')));
    await tabs.current!.detach();
    await tester.pump(const Duration(seconds: 1));
  });
}
