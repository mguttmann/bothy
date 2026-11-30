// SPDX-License-Identifier: Apache-2.0

// The jump of the search in the scrollback (01 7 "In the terminal"; issue 1250,
// AUD-PKG-R2-01/A5): `TerminalScreen.revealLine` scrolls the view to a buffer line and selects
// it; a line the buffer does not have changes nothing.

import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:terminal_ui/terminal_ui.dart';
import 'package:xterm/xterm.dart' as xterm;

import 'support/fakes.dart';
import 'support/widgets.dart';

void main() {
  testWidgets('revealLine scrolls to the line and selects it', (tester) async {
    final h = (await tester.runAsync(Harness.create))!;
    await pumpApp(
      tester,
      TerminalScreenView(controller: h.controller, fontSize: 14),
    );
    await tester.pump();
    h.controller.screen.write(
      Uint8List.fromList(
        utf8.encode(List.generate(300, (i) => 'line $i').join('\r\n')),
      ),
    );
    await tester.pump();
    await tester.pump();
    final view = tester.state<xterm.TerminalViewState>(
      find.byType(xterm.TerminalView),
    );
    final scroll = tester
        .state<ScrollableState>(
          find.descendant(
            of: find.byType(TerminalScreenView),
            matching: find.byType(Scrollable),
          ),
        )
        .position;
    final selection = tester
        .widget<xterm.TerminalView>(find.byType(xterm.TerminalView))
        .controller!;
    expect(scroll.pixels, scroll.maxScrollExtent);

    h.controller.screen.revealLine(10);
    await tester.pump();
    expect(
      (scroll.pixels / view.renderTerminal.lineHeight).round(),
      10,
      reason: 'the line is at the top of the view',
    );
    final range = selection.selection!.normalized;
    expect(range.begin.y, 10);
    expect(range.end.y, 10);

    h.controller.screen.revealLine(100000);
    await tester.pump();
    expect(selection.selection!.normalized.begin.y, 10);
  });
}
