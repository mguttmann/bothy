// SPDX-License-Identifier: Apache-2.0

// The events of people, agents and the instance end to end (#1648): the fake writes
// `user.updated`, `agent.updated`, `agent.presence_changed` and `instance.updated` at its write
// paths, and SyncEngine on its local database applies each of them through the gateway.

import 'package:domain/domain.dart';
import 'package:sync_engine/testing.dart';
import 'package:test/test.dart';

import 'support.dart';

void main() {
  test(
    'a disabled person, a changed agent, its presence and an instance change',
    () async {
      await withScenario((server, w, client) async {
        final world = server.world;
        final db = client.db;
        await client.start();

        // user.updated: the person was never sent to this device before.
        final robinK = world.addPerson(
          handle: 'robin.k',
          displayName: 'Robin K',
        );
        world.disablePerson(robinK.id);
        await waitFor(
          'the principal of the disabled person',
          () async =>
              (await db.principalsDao.byId(PrincipalId.parse(robinK.id)))
                  ?.displayName ==
              'Robin K',
        );

        // agent.updated: a new tool class with a higher version.
        final robin = world.agentOf(w.robin.id)!
          ..toolClass = 'scoped'
          ..version += 1;
        world.agentUpdated(robin);
        await waitFor(
          'the scoped agent card',
          () async =>
              (await db.principalsDao.agentById(PrincipalId.parse(w.robin.id)))
                  ?.toolClass ==
              ToolClass.scoped,
        );

        // agent.presence_changed: ephemeral, in memory only.
        world.agentHeartbeat(w.robin.id, state: 'degraded');
        await waitFor(
          'the degraded presence',
          () =>
              client.engine.ephemeral
                  .presenceOf(PrincipalId.parse(w.robin.id))
                  ?.state ==
              AgentRuntimeState.degraded,
        );

        // instance.updated: the keys only, the engine reloads getInstance.
        world.appLockRequired = true;
        world.instanceUpdated(['client.app_lock_required']);
        await waitFor(
          'the reloaded instance',
          () async => (await db.instanceDao.get())?.appLock?.required ?? false,
        );
        expect(server.violations, isEmpty);
      });
    },
  );
}
