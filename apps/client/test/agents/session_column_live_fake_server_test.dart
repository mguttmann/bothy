// SPDX-License-Identifier: Apache-2.0

// The session column follows the thread (issue 775): `agent_session.changed` reads the agent
// sessions again, and a run that ends reads the thread's cost and run count again. Headless
// against the fake server through the app's providers.

import 'dart:io';

import 'package:client/agents/providers.dart';
import 'package:client/app/providers/ports.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sync_engine/testing.dart';

import '../support/app_scenario_client.dart';
import '../support/fake_instance.dart';
import '../support/fakes.dart';

void main() {
  test('agent_session.changed reloads the sessions; a run end reloads the cost '
      'and the run count', () async {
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
    final world = f.server.world;
    int reads(String op) =>
        f.server.rest.requests.where((r) => r.operationId == op).length;
    try {
      await client.start();
      final thread = w.releaseNotes;
      final sessions = c.listen(agentSessionsProvider(thread), (_, _) {});
      final costs = c.listen(threadCostsProvider(thread), (_, _) {});
      final count = c.listen(threadRunCountProvider(thread), (_, _) {});
      await eventually(
        'the first reads',
        () =>
            sessions.read().hasValue &&
            costs.read().hasValue &&
            count.read().hasValue,
      );
      final runsBefore = count.read().value?.count ?? 0;
      final costReads = reads('getThreadCosts');

      // `/new` on another device: the fake ends the current row and starts a new one.
      FakeAgentInterface.of(world)
          .replaceSession(thread, w.robin.id, reason: 'reset');
      await eventually(
        'the new session',
        () => sessions.read().value?.any((s) => s.current) ?? false,
      );

      final trigger = w.post(w.alex, thread, '@robin run the tests');
      final run = world.createRun(
        agentId: w.robin.id,
        triggeringMessageId: trigger['id']! as String,
        triggeredBy: w.alex.id,
      );
      final id = run['id']! as String;
      world.setRunState(id, 'running');
      world.setRunState(id, 'completed');
      await eventually(
        'the run counted after its end',
        () => count.read().value?.count == runsBefore + 1,
      );
      expect(reads('getThreadCosts'), greaterThan(costReads));
      sessions.close();
      costs.close();
      count.close();
    } finally {
      await client.stop();
      c.dispose();
      await f.stop();
      HttpOverrides.global = saved;
    }
  });
}
