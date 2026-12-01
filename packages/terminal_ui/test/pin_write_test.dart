// SPDX-License-Identifier: Apache-2.0

// The pin of a first contact is written beside the stream, not inside its receive loop: a store
// that hangs (a blocked IndexedDB in the web console) does not stop the terminal (issue 1546).

import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:terminal_ui/terminal_ui.dart';

import 'support/fakes.dart';

void main() {
  test(
    'a pin write that hangs does not stop the output of the session',
    () async {
      final h = await Harness.create();
      final gate = h.pins.writeGate = Completer<void>();
      await h.open();
      await h.connected();
      await h.host.sendData(utf8.encode('still running\r\n'));
      await h.settle();
      h.tick();
      expect(h.controller.screen.visibleText(), contains('still running'));
      expect(h.pins.writes, isEmpty);

      gate.complete();
      await h.settle();
      expect(h.pins.writes, hasLength(1));
      expect(h.controller.state.phase, TerminalPhase.connected);
    },
  );
}
