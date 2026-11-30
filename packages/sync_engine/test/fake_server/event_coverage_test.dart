// SPDX-License-Identifier: Apache-2.0

// Which event types the fake writes (#1648): the types of the catalogue it never emits are a
// fixed list with a reason each, so a new type or a newly emitted one is a conscious change;
// and the events of people, agents, devices and the instance appear at their write paths as
// the server writes them.

import 'dart:io';
import 'dart:isolate';

import 'package:api_client/api_client.dart' hide File;
import 'package:auth/auth.dart';
import 'package:dio/dio.dart';
import 'package:domain/domain.dart' show EventCatalog;
import 'package:sync_engine/testing.dart';
import 'package:test/test.dart';

import 'support.dart';

/// The catalogue types the fake never emits, each with the reason.
const Map<String, String> neverEmitted = {
  'access.expiring': 'the reminder job of authz is not modelled; listExpiringAccess answers by REST',
  'agent.config_changed': 'agent consumer side, not modelled',
  'agent.definition_changed': 'runner consumer side, not modelled',
  'agent.followup': 'agent consumer side, not modelled',
  'agent.hosting_changed': 'runner consumer side, not modelled',
  'agent.interview_requested': 'builder agent consumer side; interviewAgent answers from world.interviewAnswers',
  'agent.invocation': 'agent consumer side, not modelled',
  'agent.wake_input': 'agent consumer side, not modelled',
  'agent_session.changed':
      'not modelled yet; PR #1832 adds it (remove this entry with that merge)',
  'channel.settings_changed':
      'the fake has no channel behaviour writes (putChannelBehavior)',
  'command.autocomplete_requested': 'agent consumer side; autocomplete answers from the function a test registers',
  'command.invoked': 'agent consumer side; invokeCommand only records',
  'gdpr.request_due': 'GDPR requests are not modelled',
  'gdpr.request_updated': 'GDPR requests are not modelled',
  'grant.changed': 'grants change access through access.changed only; the client skips the type',
  'group.changed': 'groups change access through access.changed only; the client skips the type',
  'import.progress': 'imports are not modelled',
  'interaction.created':
      'agent consumer side; createInteraction delivers nothing to the agent',
  'run.cancel_requested': 'agent consumer side; cancelRun ends the run at once',
  'search.assist_requested': 'agent consumer side, not modelled',
};

/// The event types the sources of the fake write: the first argument of `append` and
/// `publishEphemeral`, the type of the gateway's own ephemeral events and every envelope
/// literal with a `type`.
Future<Set<String>> emittedBySources() async {
  final out = <String>{};
  final literal = RegExp(r"'([a-z_]+\.[a-z_.]+)'");
  // The package's own sources, wherever the test runs from.
  final library = await Isolate.resolvePackageUri(
    Uri.parse('package:sync_engine/testing.dart'),
  );
  final files = Directory.fromUri(library!.resolve('src/testing/'))
      .listSync(recursive: true)
      .whereType<File>();
  for (final file in files.where((f) => f.path.endsWith('.dart'))) {
    final text = file.readAsStringSync();
    for (final m in RegExp(
      r'(?:append|publishEphemeral)\(\s*([^,]+?),',
    ).allMatches(text)) {
      out.addAll(literal.allMatches(m[1]!).map((x) => x[1]!));
    }
    for (final m in RegExp(
      r"_ephemeral\(\s*\w+,\s*'([a-z_.]+)'",
    ).allMatches(text)) {
      out.add(m[1]!);
    }
    for (final m in RegExp(
      r"'type':\s*'([a-z_]+\.[a-z_.]+)'",
    ).allMatches(text)) {
      out.add(m[1]!);
    }
  }
  return out;
}

void main() {
  test('the types the fake never emits are the listed ones', () async {
    final catalogue = EventCatalog.types.toSet();
    final emitted = (await emittedBySources()).intersection(catalogue);
    expect(
      emitted,
      containsAll(['user.updated', 'agent.updated', 'device.pending']),
      reason: 'the scan finds the write paths',
    );
    expect(
      catalogue.difference(emitted),
      neverEmitted.keys.toSet(),
      reason:
          'a type missing here is new in the catalogue or no longer emitted; '
          'an extra one is emitted now: update neverEmitted',
    );
  });

  group('write paths', () {
    late FakeWorldHarness h;
    late FakeWorld world;

    setUp(() async {
      h = await FakeWorldHarness.start();
      world = h.server.world;
    });
    tearDown(() async {
      expect(h.server.violations, isEmpty);
      await h.stop();
    });

    List<Map<String, Object?>> events(String type) => [
      for (final e in world.log)
        if (e.type == type) e.envelope,
    ];

    test('every change of a person appends user.updated', () async {
      final alex = h.device();
      await signedIn(h, alex);
      final users = alex.api.getUsersApi();
      final why = ReasonBody((b) => b..reason = 'Check');
      final created = (await users.createUser(
        userCreate: UserCreate(
          (b) => b
            ..handle = 'robin.k'
            ..displayName = 'Robin K',
        ),
      )).data!.user;
      await users.updateUser(
        userId: created.id,
        userUpdate: UserUpdate((b) => b..locale = 'de'),
      );
      await users.disableUser(userId: created.id, reasonBody: why);
      await users.enableUser(userId: created.id, reasonBody: why);
      await users.addOwner(
        ownerAdd: OwnerAdd(
          (b) => b
            ..userId = h.seed.sam.id
            ..reason = 'Deputy',
        ),
      );
      await users.revokeOwner(userId: h.seed.sam.id, reasonBody: why);
      await alex.api.getMeApi().updateMyProfile(
        profileUpdate: ProfileUpdate((b) => b..timeZone = 'Europe/Berlin'),
      );
      final updated = events('user.updated');
      expect(
        [
          for (final e in updated)
            ((e['payload']! as Map)['user']! as Map)['status'],
        ],
        [
          'pending',
          'pending',
          'disabled',
          'active',
          'active',
          'active',
          'active',
        ],
      );
      expect(
        [for (final e in updated) (e['resource']! as Map)['id']],
        [
          ...List.filled(4, created.id),
          h.seed.sam.id,
          h.seed.sam.id,
          h.seed.alex.id,
        ],
      );
      expect(updated.first['scope'], isEmpty);
      expect(
        (updated.first['resource']! as Map).containsKey('version'),
        isFalse,
      );
    });

    test(
      'an agent change appends agent.updated, a refused one nothing',
      () async {
        final alex = h.device();
        await signedIn(h, alex);
        final agents = alex.api.getAgentsApi();
        final helper = world.addAgent(
          handle: 'helper',
          displayName: 'Helper',
          billingMode: 'personal',
          credentialHolderId: h.seed.alex.id,
        );
        await agents.setAgentBillingMode(
          agentId: helper.id,
          ifMatch: '"${helper.version}"',
          billingModeSet: BillingModeSet(
            (b) => b
              ..billingMode = BillingMode.organization
              ..reason = 'Team uses it',
          ),
        );
        final updated = events('agent.updated').single;
        expect((updated['resource']! as Map)['version'], 2);
        expect(
          ((updated['payload']! as Map)['agent']! as Map)['billing_mode'],
          'organization',
        );

        // Personal to Sam, who triggers nothing in a channel Robin does not serve: I1 holds;
        // then Sam as holder of an agent that Alex (an owner) triggers violates I1 and is
        // rolled back without an event.
        final refused = await agents
            .setAgentBillingMode(
              agentId: helper.id,
              ifMatch: '"2"',
              billingModeSet: BillingModeSet(
                (b) => b
                  ..billingMode = BillingMode.personal
                  ..credentialHolderId = h.seed.sam.id
                  ..reason = 'Sam pays',
              ),
            )
            .then<DioException?>(
              (_) => null,
              onError: (Object e) => e as DioException,
            );
        expect(refused?.response?.statusCode, 409);
        expect(events('agent.updated'), hasLength(1));
      },
    );

    test('a heartbeat that changes the presence publishes it live; the '
        'snapshot holds the agents', () async {
      final alex = h.device();
      final s = await signedIn(h, alex);
      final raw = RawClient(h.server.baseUri, alex.key);
      final g = await RawGateway.connect(h.server.gatewayUri, raw);
      await g.identify(s.token, s.deviceId);
      await g.waitFor('ready');
      world.agentHeartbeat(h.seed.robin.id, state: 'online');
      world.agentHeartbeat(h.seed.robin.id, state: 'degraded');
      await g.waitFor('dispatch');
      final presence = g.data('dispatch').single;
      expect(presence['type'], 'agent.presence_changed');
      expect(presence['payload'], {
        'agent_id': h.seed.robin.id,
        'state': 'degraded',
        'reported_billing_mode': ?world
            .agentOf(h.seed.robin.id)!
            .reportedBillingMode,
      });
      expect(world.snapshot(h.seed.alex.id)['agents'], [
        {
          'agent_id': h.seed.robin.id,
          'state': 'degraded',
          'reported_billing_mode': ?world
              .agentOf(h.seed.robin.id)!
              .reportedBillingMode,
        },
      ]);
      await g.close();
      raw.close();
    });

    test('a pending device appends device.pending for its person', () async {
      h.seed.sam.newDevicesPending = true;
      final laptop = h.device(login: WorldSeed.samLogin, keySeed: 4);
      final pending = await laptop.signIn();
      expect(pending, isA<LoginPending>());
      final event = events('device.pending').single;
      final deviceId = (pending as LoginPending).device.deviceId.value;
      expect(event['audience'], 'self');
      expect(event['payload'], {'device_id': deviceId, 'platform': 'macos'});
      expect(world.log.last.audience, h.seed.sam.id);
    });

    test('instanceUpdated appends the changed keys', () {
      world.instanceUpdated(['branding.product_name']);
      expect(events('instance.updated').single['payload'], {
        'changed_keys': ['branding.product_name'],
      });
    });
  });
}
