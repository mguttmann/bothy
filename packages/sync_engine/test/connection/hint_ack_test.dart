// SPDX-License-Identifier: Apache-2.0

// The acknowledgement of a hint (13 4.7, V3-NOTIFY-FALLBACK): `notification.ack` goes out only
// while the app can show the hint, so a phone in the background never stops the fallback push.

import 'package:sync_engine/sync_engine.dart';
import 'package:test/test.dart';

import '../support/fakes.dart';

void main() {
  late Harness h;
  tearDown(() => h.dispose());

  test('a phone in the foreground acknowledges the nid', () async {
    h = Harness();
    final ch = await h.goLive();
    expect(h.connection.acknowledgeHint('n-1'), isTrue);
    final ack = ch.sentJson.last;
    expect(ack['op'], 'notification.ack');
    expect(ack['d'], {'nid': 'n-1'});
  });

  test('a phone in the background does not acknowledge', () async {
    h = Harness();
    final ch = await h.goLive();
    // The lifecycle already says background while the close of the socket is still pending.
    h.lifecycle.current = AppActivity.background;
    expect(h.connection.acknowledgeHint('n-1'), isFalse);
    expect(ch.sentOps, isNot(contains('notification.ack')));
  });

  test('a desktop acknowledges in the background', () async {
    h = Harness(keepConnectedInBackground: true);
    final ch = await h.goLive();
    h.lifecycle.set(AppActivity.background);
    await settle();
    expect(h.connection.acknowledgeHint('n-1'), isTrue);
    expect(ch.sentOps.last, 'notification.ack');
  });

  test('nothing is sent without a connection', () {
    h = Harness();
    expect(h.connection.acknowledgeHint('n-1'), isFalse);
  });
}
