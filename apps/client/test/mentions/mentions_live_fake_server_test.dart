// SPDX-License-Identifier: Apache-2.0

// The open mentions view loads again when a new mention arrives through the sync (issue 785):
// the signal is the rising mention counter of the sidebar. Headless against the fake server
// through the app's providers.

import 'dart:io';

import 'package:client/app/providers/ports.dart';
import 'package:client/mentions/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/app_scenario_client.dart';
import '../support/fake_instance.dart';
import '../support/fakes.dart';

void main() {
  test(
    'a new mention reloads the open view; another message does not',
    () async {
      final saved = HttpOverrides.current;
      HttpOverrides.global = null;
      final f = await FakeInstance.start();
      final c = ProviderContainer(
        overrides: [appPortsProvider.overrideWithValue(f.ports)],
      );
      final client = AppScenarioClient(
        c,
        f.server,
        f.ports.network as SwitchNetwork,
      );
      final w = f.seed;
      int reads() => f.server.rest.requests
          .where((r) => r.operationId == 'listMyMentions')
          .length;
      try {
        await client.start();
        final sub = c.listen(mentionsControllerProvider, (_, _) {});
        await eventually('the first page', () => sub.read().hasValue);
        final before = sub.read().value!.entries.length;
        final first = reads();

        w.post(w.sam, w.releaseNotes, 'Build is green');
        f.server.world.createMessage(w.sam.id, w.releaseNotes, {
          'client_msg_id': f.server.world.nextId(),
          'content_md': '@alex please check',
          'mention_ids': [w.alex.id],
        });
        await eventually(
          'the new mention in the open view',
          () => sub.read().value?.entries.length == before + 1,
        );
        expect(
          sub.read().value!.entries.first.message.contentMd,
          '@alex please check',
        );
        expect(reads(), first + 1, reason: 'only the mention reloads');
        sub.close();
      } finally {
        await client.stop();
        c.dispose();
        await f.stop();
        HttpOverrides.global = saved;
      }
    },
  );
}
