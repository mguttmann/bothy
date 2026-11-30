// SPDX-License-Identifier: Apache-2.0

// The hint of the fake at the engine's stream (brief M4-30; 13 6.3): a mention in a thread the
// person does not look at reaches `SyncEngine.notifications` as `notification.created`. The
// hints of the fake itself are tested in packages/fake_server/test/notify_test.dart.

import 'package:domain/domain.dart';
import 'package:fake_server/testing.dart';
import 'package:sync_engine/sync_engine.dart';
import 'package:test/test.dart';

import 'support.dart' as scenario;

void main() {
  test('the engine streams a hint of the fake (13 6.3)', () async {
    await scenario.withScenario((server, w, client) async {
      server.world.notifyOnMessages = true;
      await client.start();
      final received = <NotificationCreated>[];
      final sub = client.engine.notifications.listen(received.add);
      expect(client.engine.focus.idle, isFalse);
      client.engine.focus.setVisible({}, idle: true);
      expect(client.engine.focus.idle, isTrue);
      w.post(w.sam, w.releaseNotes, 'Alex, ready for review');
      server.world.createMessage(w.sam.id, w.releaseNotes, {
        'client_msg_id': server.world.nextId(),
        'content_md': 'Alex, see above',
        'mention_ids': [w.alex.id],
      });
      await waitFor('the hint', () => received.isNotEmpty);
      final n = received.single;
      expect(n.kind, HintKind.mention);
      expect(n.threadId, ThreadId.parse(w.releaseNotes));
      expect(n.senderDisplayName, 'Sam');
      expect(n.excerpt, 'Alex, see above');
      expect(server.violations, isEmpty);
      await sub.cancel();
    });
  });
}
