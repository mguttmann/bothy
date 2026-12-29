// SPDX-License-Identifier: Apache-2.0

// The fake never drifts from the contract (brief M4-17 Design note 5): every handler's
// response and every frame validate against docs/api/; an invalid body or frame sent to the
// fake fails with the JSON Pointer.

import 'dart:convert';
import 'dart:typed_data';

import 'package:api_client/api_client.dart';
import 'package:auth/auth.dart';
import 'package:built_collection/built_collection.dart';
import 'package:built_value/json_object.dart';
import 'package:crypto/crypto.dart';
import 'package:dio/dio.dart';
import 'package:domain/domain.dart' show EventCatalog;
import 'package:fake_server/testing.dart';
import 'package:test/test.dart';

import 'support.dart';

void main() {
  late FakeWorldHarness h;

  setUp(() async => h = await FakeWorldHarness.start());
  tearDown(() => h.stop());

  test('discovery lists the local driver like the server does', () async {
    final discovery =
        (await h.device().api.getDiscoveryApi().getDiscovery()).data!;
    expect(
      discovery.authProviders.map((p) => p.kind),
      contains(IdentityProviderKind.local),
    );
    expect(discovery.localPasswordEnabled, isTrue);
  });

  test(
    'getInstance reports the app lock policy of the world (M5-08)',
    () async {
      final alex = h.device();
      await signedIn(h, alex);
      final admin = alex.api.getAdminApi();
      final defaults = (await admin.getInstance()).data!.appLock;
      expect(defaults.required_, isFalse);
      expect(defaults.afterMs, 300000);
      h.server.world
        ..appLockRequired = true
        ..appLockAfterMs = 1000;
      final required = (await admin.getInstance()).data!.appLock;
      expect(required.required_, isTrue);
      expect(required.afterMs, 1000);
      expect(h.server.violations, isEmpty);
    },
  );

  /// [call] fails with [status] and the problem [code], and `x-problem-codes` gives the code
  /// this status; the contract check of the fake holds that the operation lists the status.
  Future<void> refused(Future<Object?> call, int status, String code) async {
    final e = await call.then<DioException?>(
      (_) => null,
      onError: (Object e) => e as DioException,
    );
    expect(e?.response?.statusCode, status);
    expect((e?.response?.data as Map?)?['code'], code);
    expect(ContractSchemas.load().problemStatus(code), status);
  }

  // Every handler answers within the contract: one test per handler group, each on a fresh
  // world with a signed-in Alex, a 2xx walk and at least one documented error answer whose
  // status and code the contract check holds against the operation and `x-problem-codes`. The
  // last test checks that the groups together reached every handler with a 2xx.
  group('every handler answers within the contract', () {
    final served = <String>{};
    final passed = <String>{};
    const groups = <String>[
      'sign-in, reads, the share extension session and logout',
      'messages',
      'read states, drafts, settings, the sidebar and a forum',
      'the thread view',
      'runs and wake-ups',
      'devices, pairing, sessions and the profile',
      'administration',
      'grants and permission hints',
      'agents and tokens',
      'audit, notification levels and the channel export',
      'hosts',
      'terminal sessions',
      'files and the cross-cutting views',
      'the agent interface',
      'statistics and the status page',
      'deletion and undo',
      'built-in agents',
      'computer use',
      'cloud agents',
    ];

    void walk(
      String name,
      Future<void> Function(TestDevice alex, ApiClient api) body,
    ) {
      assert(groups.contains(name), name);
      test(name, () async {
        final alex = h.device();
        await signedIn(h, alex);
        await body(alex, alex.api);
        // 04 9.3: resource.version is present exactly for the types the catalogue marks.
        for (final e in h.server.world.log) {
          final info = EventCatalog.lookup(e.type)!;
          expect(
            (e.envelope['resource']! as Map).containsKey('version'),
            info.carriesResourceVersion,
            reason: e.type,
          );
        }
        expect(h.server.violations, isEmpty);
        served.addAll([
          for (final r in h.server.requests)
            if (r.status >= 200 && r.status < 300) r.operationId,
        ]);
        passed.add(name);
      });
    }

    walk('sign-in, reads, the share extension session and logout', (
      alex,
      api,
    ) async {
      final w = h.seed;
      final world = h.server.world;
      expect((await api.getDiscoveryApi().getDiscovery()).statusCode, 200);

      await api.getMeApi().getMe();
      await api.getAdminApi().getInstance();
      await api.getSyncApi().getSnapshot();
      await api.getSyncApi().listEvents(
        after: 0,
        epoch: h.server.world.syncEpoch,
      );
      await api.getSpacesApi().listSpaces();
      await api.getSpacesApi().getSpace(spaceId: w.space);
      await api.getChannelsApi().listSpaceChannels(spaceId: w.space);
      await api.getChannelsApi().getChannel(channelId: w.general);
      await api.getThreadsApi().listChannelThreads(channelId: w.general);
      await api.getThreadsApi().getThread(threadId: w.releaseNotes);

      // M5-06: the child session of the Share Extension (08 7.4).
      await api.getDevicesApi().createExtensionSession(
        extensionSessionCreate: ExtensionSessionCreate(
          (b) => b
            ..clientComponent =
                ExtensionSessionCreateClientComponentEnum.shareExt,
        ),
      );

      await refused(
        api.getThreadsApi().getThread(threadId: world.nextId()),
        404,
        'not_found',
      );
      await alex.auth.refresh.refreshNow();
      await api.getMeApi().getMe();
      await alex.auth.login.logout();
    });

    walk('messages', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      final messages = api.getMessagesApi();
      final created = (await messages.createMessage(
        threadId: w.releaseNotes,
        messageCreate: MessageCreate(
          (b) => b
            ..clientMsgId = h.server.world.nextId()
            ..contentMd = 'Hello Sam',
        ),
      )).data!;
      await messages.listThreadMessages(threadId: w.releaseNotes);
      await messages.listThreadMessages(threadId: w.releaseNotes, afterSeq: 0);
      await messages.getMessage(messageId: created.id);
      final edited = (await messages.updateMessage(
        messageId: created.id,
        ifMatch: '"${created.version}"',
        messageUpdate: MessageUpdate(
          (b) => b..contentMd = 'Hello Sam and Robin',
        ),
      )).data!;
      await messages.addReaction(messageId: created.id, emoji: 'thumbsup');
      await messages.removeReaction(messageId: created.id, emoji: 'thumbsup');
      final stale = await messages
          .updateMessage(
            messageId: created.id,
            ifMatch: '"${created.version}"',
            messageUpdate: MessageUpdate((b) => b..contentMd = 'old'),
          )
          .then<DioException?>(
            (_) => null,
            onError: (Object e) => e as DioException,
          );
      expect(stale?.response?.statusCode, 412);
      expect((stale?.response?.data as Map?)?['current'], isNotNull);
      await messages.deleteMessage(messageId: created.id);
      await messages.deleteMessage(messageId: created.id);
      final gone = await messages
          .updateMessage(
            messageId: created.id,
            ifMatch: '"${edited.version}"',
            messageUpdate: MessageUpdate((b) => b..contentMd = 'too late'),
          )
          .then<DioException?>(
            (_) => null,
            onError: (Object e) => e as DioException,
          );
      expect((gone?.response?.data as Map?)?['code'], 'message_deleted');
      await refused(
        messages.getMessage(messageId: world.nextId()),
        404,
        'not_found',
      );
    });

    walk('read states, drafts, settings, the sidebar and a forum', (
      alex,
      api,
    ) async {
      final w = h.seed;
      final prefs = api.getPreferencesApi();
      w.post(w.alex, w.releaseNotes, 'Hello Sam');
      await prefs.putReadState(
        threadId: w.releaseNotes,
        readStatePut: ReadStatePut((b) => b..lastReadSeq = 1),
      );
      await prefs.listMyReadStates(channelId: w.general);
      await prefs.putThreadDraft(
        threadId: w.releaseNotes,
        draftPut: DraftPut((b) => b..contentMd = 'A draft'),
      );
      await prefs.listMyDrafts();
      await prefs.deleteThreadDraft(threadId: w.releaseNotes);
      await prefs.putMySetting(
        key: 'locale.default',
        userSettingPut: UserSettingPut((b) => b..value = JsonObject('en')),
      );
      await prefs.listMySettings();
      await prefs.deleteMySetting(key: 'locale.default');

      // The sidebar, a forum post and the logo (M4-19).
      await prefs.putMySidebarSpace(
        spaceId: w.space,
        sidebarStatePut: SidebarStatePut(
          (b) => b
            ..collapsed = true
            ..sortKey = 'a0V',
        ),
      );
      await prefs.putMySidebarChannel(
        channelId: w.general,
        sidebarChannelPut: SidebarChannelPut(
          (b) => b..threadOrder = ListBuilder([w.releaseNotes]),
        ),
      );
      await prefs.getMySidebar();
      final forum = h.server.world.addForum(w.space, 'questions', {
        w.alex.id: 'write',
      });
      h.server.world.addForumTag(forum, 'bug', color: 'rowan');
      await api.getChannelsApi().listForumTags(channelId: forum);
      await api.getThreadsApi().createThread(
        channelId: forum,
        threadCreate: ThreadCreate(
          (b) => b
            ..title = 'Printer jams'
            ..firstMessage.clientMsgId = h.server.world.nextId()
            ..firstMessage.contentMd = 'Since Monday',
        ),
      );
      // The draft of a new post and an untitled post that clears it (M4-41).
      await prefs.putChannelDraft(
        channelId: forum,
        draftPut: DraftPut((b) => b..contentMd = 'Scanner jams'),
      );
      await prefs.listMyDrafts();
      await api.getThreadsApi().createThread(
        channelId: forum,
        threadCreate: ThreadCreate(
          (b) => b
            ..firstMessage.clientMsgId = h.server.world.nextId()
            ..firstMessage.contentMd = 'Scanner jams'
            ..firstMessage.clearDraft = true,
        ),
      );
      await prefs.deleteChannelDraft(channelId: forum);
      await refused(
        prefs.putReadState(
          threadId: w.releaseNotes,
          readStatePut: ReadStatePut((b) => b..lastReadSeq = 999),
        ),
        400,
        'validation_failed',
      );
    });

    walk('the thread view', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      final messages = api.getMessagesApi();
      // The thread view (M4-20): revisions, read position back, pins, state, title, move,
      // templates and a thread from a message.
      final revised = w.post(w.alex, w.releaseNotes, 'first draft');
      await messages.updateMessage(
        messageId: revised['id']! as String,
        ifMatch: '"1"',
        messageUpdate: MessageUpdate((b) => b..contentMd = 'second draft'),
      );
      await messages.listMessageRevisions(messageId: revised['id']! as String);
      final personal = api.getPreferencesApi();
      final read = (await personal.putReadState(
        threadId: w.releaseNotes,
        readStatePut: ReadStatePut(
          (b) => b..lastReadSeq = revised['thread_seq']! as int,
        ),
      )).data!;
      await personal.markThreadUnread(
        threadId: w.releaseNotes,
        ifMatch: '"${read.version}"',
        readStatePut: ReadStatePut((b) => b..lastReadSeq = 0),
      );
      world
        ..grantCapability(w.alex.id, w.general, 'manage')
        ..grantCapability(w.alex.id, w.support, 'manage');
      await messages.pinMessage(messageId: revised['id']! as String);
      await messages.listPins(threadId: w.releaseNotes);
      await messages.unpinMessage(messageId: revised['id']! as String);
      final threadsApi = api.getThreadsApi();
      await threadsApi.closeThread(threadId: w.releaseNotes);
      await threadsApi.reopenThread(threadId: w.releaseNotes);
      await threadsApi.setThreadTitle(
        threadId: w.releaseNotes,
        ifMatch: '"${world.threads[w.releaseNotes]!['version']}"',
        threadTitlePut: ThreadTitlePut((b) => b..title = 'Release plan'),
      );
      final movable = world.addThread(
        w.general,
        'Wrong place',
        createdBy: w.alex.id,
      );
      await threadsApi.moveThread(
        threadId: movable,
        threadMove: ThreadMove(
          (b) => b
            ..targetChannelId = w.support
            ..reason = 'Belongs to support',
        ),
      );
      world.addTemplate(
        scope: 'channel',
        channelId: w.general,
        name: 'Escalation',
        contentMd: 'Please escalate.',
      );
      await api.getChannelsApi().listTemplates(channelId: w.general);
      await api.getMeApi().createPersonalTemplate(
        templateCreate: TemplateCreate(
          (b) => b
            ..name = 'Greeting'
            ..contentMd = 'Hello Sam',
        ),
      );
      await api.getMeApi().listMyTemplates();
      final main = world.addMainThread(w.general, createdBy: w.alex.id);
      final parent = w.post(w.alex, main, 'A question');
      await threadsApi.createThread(
        channelId: w.general,
        threadCreate: ThreadCreate(
          (b) => b..parentMessageId = parent['id']! as String,
        ),
      );
      h.server.world.logo = Uint8List.fromList([137, 80, 78, 71]);
      await api.getDiscoveryApi().getBrandingLogo();
      // 409 operator_mismatch (not 422): Robin operates `support`, nobody `general`.
      world.setChannelOperator(w.support, w.robin.id);
      await refused(
        threadsApi.moveThread(
          threadId: world.addThread(
            w.general,
            'Elsewhere',
            createdBy: w.alex.id,
          ),
          threadMove: ThreadMove(
            (b) => b
              ..targetChannelId = w.support
              ..reason = 'Support',
          ),
        ),
        409,
        'operator_mismatch',
      );
    });

    walk('runs and wake-ups', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      final messages = api.getMessagesApi();
      // A run of Robin, then its document and its cancellation.
      h.server.addAgent(
        w.robin.id,
        const AgentScript([AgentStep.queue(), AgentStep.start()]),
      );
      await messages.createMessage(
        threadId: w.releaseNotes,
        messageCreate: MessageCreate(
          (b) => b
            ..clientMsgId = h.server.world.nextId()
            ..contentMd = 'Robin, please look'
            ..mentionIds.add(w.robin.id),
        ),
      );
      final run = h.server.world.activeRunOf(w.releaseNotes)!;
      await api.getRunsApi().getRun(runId: run['id']! as String);
      await api.getRunsApi().cancelRun(
        runId: run['id']! as String,
        runCancel: RunCancel(),
      );
      // The cancelled run started again for the same message (09 5.7), once.
      final retried = await api.getRunsApi().retryRun(
        runId: run['id']! as String,
      );
      expect(retried.statusCode, 202);
      expect(retried.data!.id, isNot(run['id']));
      final again = await api.getRunsApi().retryRun(
        runId: run['id']! as String,
      );
      expect(again.data!.id, retried.data!.id);

      // AR-08: the wake-ups of a thread, a cancel and the channel switch (09 5.8.2, 07 2.14).
      world.grantCapability(w.alex.id, w.general, 'manage');
      final wake = h.server.world.addWake(
        threadId: w.releaseNotes,
        agentId: w.robin.id,
        sourceRunId: run['id']! as String,
        triggeredBy: w.alex.id,
        label: 'CI of #123',
      );
      await api.getRunsApi().listThreadWakes(threadId: w.releaseNotes);
      await api.getRunsApi().cancelRunWake(
        wakeId: wake['id']! as String,
        runWakeCancel: RunWakeCancel(),
      );
      await api.getChannelsApi().setChannelAutonomousRuns(
        channelId: w.general,
        ifMatch: '"${h.server.world.channels[w.general]!.json['version']}"',
        channelAutonomousRunsSet: ChannelAutonomousRunsSet(
          (b) => b..allowAutonomousRuns = true,
        ),
      );
      await refused(
        api.getRunsApi().getRun(runId: world.nextId()),
        404,
        'not_found',
      );
    });

    walk('devices, pairing, sessions and the profile', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      // A second device of Alex through a pairing.
      final tablet = h.device(keySeed: 2);
      final ticket = await tablet.auth.login.beginPairing();
      await api.getDevicesApi().approvePairing(
        pairingApprove: PairingApprove((b) => b..pairingCode = ticket.code),
      );
      expect(
        await tablet.auth.login.pollPairing(ticket.pairingId),
        isA<LoginSignedIn>(),
      );

      // A waiting device of Sam, approved from Sam's first device, which has no step-up key and
      // confirms with password and TOTP (Windows, 08 6.2).
      final samPhone = h.device(
        login: WorldSeed.samLogin,
        keySeed: 3,
        stepUpKey: false,
      );
      await signedIn(h, samPhone);
      w.sam.newDevicesPending = true;
      final samLaptop = h.device(login: WorldSeed.samLogin, keySeed: 4);
      final pending = await samLaptop.signIn();
      expect(pending, isA<LoginPending>());
      final waiting = (pending as LoginPending).device;
      final denied = await samLaptop.api
          .getSyncApi()
          .getSnapshot()
          .then<DioException?>(
            (_) => null,
            onError: (Object e) => e as DioException,
          );
      expect((denied?.response?.data as Map?)?['code'], 'device_pending');
      await samPhone.api.getDevicesApi().approveDevice(
        deviceId: waiting.deviceId.value,
        deviceApprove: DeviceApprove(
          (b) => b..verificationCode = waiting.verificationCode,
        ),
      );
      expect(
        await samLaptop.auth.login.pollPendingDevice(waiting.deviceId),
        isA<LoginSignedIn>(),
      );

      // Own devices, sessions and profile (M4-25): end the tablet's session, revoke the tablet.
      final devicesApi = api.getDevicesApi();
      final tabletSession = (await devicesApi.listMySessions()).data!.items
          .firstWhere((s) => !(s.current ?? false));
      await devicesApi.listMyDevices();
      await devicesApi.revokeSession(sessionId: tabletSession.id);
      await devicesApi.revokeDevice(
        deviceId: tabletSession.deviceId,
        reasonBody: ReasonBody((b) => b..reason = 'Not needed'),
      );
      await api.getMeApi().updateMyProfile(
        profileUpdate: ProfileUpdate((b) => b..locale = 'en'),
      );
      await refused(
        devicesApi.revokeSession(sessionId: world.nextId()),
        404,
        'not_found',
      );
    });

    walk('administration', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      final why = ReasonBody((b) => b..reason = 'Check');
      final devicesApi = api.getDevicesApi();
      // Administration (M4-26): people, owners, credentials, devices and sessions of another
      // person, groups with members.
      final users = api.getUsersApi();
      final robin = (await users.createUser(
        userCreate: UserCreate(
          (b) => b
            ..handle = 'robin.k'
            ..displayName = 'Robin K'
            ..localAccount = true,
        ),
      )).data!.user;
      await users.listUsers(q: 'rob');
      await users.getUser(userId: robin.id);
      await users.updateUser(
        userId: robin.id,
        userUpdate: UserUpdate((b) => b..email = 'robin@example.com'),
      );
      await users.createEnrollmentCode(userId: robin.id);
      await users.disableUser(userId: robin.id, reasonBody: why);
      await users.enableUser(userId: robin.id, reasonBody: why);
      final passkey = world.addPasskey(w.sam.id, name: 'Sam laptop');
      final identity = world.addIdentity(w.sam.id, subject: 'sam');
      await users.getUserCredentials(userId: w.sam.id);
      await users.revokePasskey(userId: w.sam.id, passkeyId: passkey);
      await users.unlinkIdentity(userId: w.sam.id, identityId: identity);
      await devicesApi.listUserDevices(userId: w.sam.id);
      await devicesApi.listUserSessions(userId: w.sam.id);
      await users.listOwners();
      await users.addOwner(
        ownerAdd: OwnerAdd(
          (b) => b
            ..userId = w.sam.id
            ..reason = 'Deputy',
        ),
      );
      await users.revokeOwner(userId: w.sam.id, reasonBody: why);
      final groups = api.getGroupsApi();
      final group = (await groups.createGroup(
        groupCreate: GroupCreate((b) => b..name = 'Support'),
      )).data!;
      await groups.listGroups();
      await groups.getGroup(groupId: group.id);
      await groups.updateGroup(
        groupId: group.id,
        groupUpdate: GroupUpdate((b) => b..name = 'Help desk'),
      );
      await groups.addGroupMember(
        groupId: group.id,
        groupMemberAdd: GroupMemberAdd(
          (b) => b
            ..userId = w.sam.id
            ..expiresAt = DateTime.utc(2026, 12, 31),
        ),
      );
      await groups.listGroupMembers(groupId: group.id);
      await groups.removeGroupMember(groupId: group.id, userId: w.sam.id);
      await groups.deleteGroup(groupId: group.id);
      await refused(groups.getGroup(groupId: world.nextId()), 404, 'not_found');
    });

    walk('grants and permission hints', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      final why = ReasonBody((b) => b..reason = 'Check');
      // Grants (M4-27): preview, create, list, read, explain, view as, revoke.
      final access = api.getAccessApi();
      await api.getAgentsApi().listAgents();
      final request = GrantCreate(
        (b) => b
          ..subjectKind = GrantSubjectKind.user
          ..subjectId = w.sam.id
          ..targetKind = TargetKind.channel
          ..targetId = w.general
          ..level = Level.trigger
          ..reason = 'Release',
      );
      await access.previewGrant(grantCreate: request);
      final grant = (await access.createGrant(grantCreate: request)).data!;
      await access.listGrants(
        targetKind: TargetKind.channel,
        targetId: w.general,
      );
      await access.getGrant(grantId: grant.id);
      await access.explainChannelAccess(channelId: w.general);
      await access.explainSpaceAccess(spaceId: w.space);
      await access.viewAsUser(userId: w.sam.id);
      await api.getAuthApi().startViewAs(
        viewAsStart: ViewAsStart((b) => b..userId = w.sam.id),
        xConsoleRequest: '1',
      );
      await access.revokeGrant(grantId: grant.id, reasonBody: why);

      // Permission hints and expiring access (M6-07): a personal agent of Alex and a grant that
      // expires within `authz.expiry_reminder_lead`, so the contract check sees real items.
      world.addAgent(
        handle: 'texter',
        displayName: 'Texter',
        billingMode: 'personal',
        credentialHolderId: w.alex.id,
      );
      final expiring = (await access.createGrant(
        grantCreate: GrantCreate(
          (b) => b
            ..subjectKind = GrantSubjectKind.user
            ..subjectId = w.sam.id
            ..targetKind = TargetKind.channel
            ..targetId = w.support
            ..level = Level.read
            ..expiresAt = world.now().add(const Duration(hours: 1))
            ..reason = 'Cover',
        ),
      )).data!;
      final hints = (await access.listPermissionHints()).data!;
      expect(
        hints.items.map((x) => x.kind),
        contains(PermissionHintKind.agentPersonal),
      );
      await access.listPermissionHints(
        spaceId: w.space,
        kind: PermissionHintKind.grantToDisabled,
        limit: 1,
      );
      final soon = (await access.listExpiringAccess()).data!;
      expect([for (final x in soon.items) x.grant?.id], contains(expiring.id));
      await access.listExpiringAccess(spaceId: w.space, limit: 1);
      await refused(access.getGrant(grantId: world.nextId()), 404, 'not_found');
    });

    walk('agents and tokens', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      // Agents (M4-28): the card, the backend policy per agent and for all, the holder, and the
      // agent tokens. Sam holds the personal agent first, so moving it to Alex, the only owner
      // and so the only triggerer, keeps I1 (10 5.4).
      final agentsApi = api.getAgentsApi();
      final helper = world.addAgent(
        handle: 'helper',
        displayName: 'Helper',
        billingMode: 'personal',
        credentialHolderId: w.sam.id,
      );
      await agentsApi.getAgent(agentId: helper.id);
      await agentsApi.setCredentialHolder(
        agentId: helper.id,
        ifMatch: '"${helper.version}"',
        credentialHolderSet: CredentialHolderSet(
          (b) => b
            ..credentialHolderId = w.alex.id
            ..reason = 'Alex pays',
        ),
      );
      await agentsApi.setAgentBillingMode(
        agentId: helper.id,
        ifMatch: '"${helper.version}"',
        billingModeSet: BillingModeSet(
          (b) => b
            ..billingMode = BillingMode.organization
            ..reason = 'Team uses it',
        ),
      );
      await agentsApi.setAllAgentsBillingMode(
        billingModeSetAll: BillingModeSetAll(
          (b) => b
            ..billingMode = BillingMode.organization
            ..reason = 'Company key',
        ),
      );
      final tokensApi = api.getTokensApi();
      final token = (await tokensApi.createToken(
        principalId: helper.id,
        apiTokenCreate: ApiTokenCreate(
          (b) => b
            ..name = 'Adapter production'
            ..dpopJkt = 'NzbLsXh8uDCcd-6MNwXF4W_7noWXFZAfHkxZsRGC9Xs'
            ..expiresAt = DateTime.utc(2027, 10, 10),
        ),
      )).data!;
      await tokensApi.listTokens(principalId: helper.id);
      await tokensApi.revokeToken(tokenId: token.token.id);
      await refused(
        agentsApi.getAgent(agentId: world.nextId()),
        404,
        'not_found',
      );
    });

    walk('audit, notification levels and the channel export', (
      alex,
      api,
    ) async {
      final w = h.seed;
      final world = h.server.world;
      // Audit log (M4-29): list, NDJSON export and chain check.
      h.server.audit.add(world, action: 'grant.create', actor: w.alex.id);
      final audit = api.getAuditApi();
      await audit.listAuditEvents(decision: AuditDecision.allow);
      await api.dio.get<List<int>>(
        '/audit/export',
        queryParameters: {
          'from': '2000-01-01T00:00:00.000Z',
          'to': '2100-01-01T00:00:00.000Z',
        },
        options: Options(
          responseType: ResponseType.bytes,
          extra: {
            'secure': [
              {'type': 'http', 'scheme': 'DPoP', 'name': 'dpopAuth'},
            ],
          },
        ),
      );
      await audit.verifyAuditChain(auditVerifyRequest: AuditVerifyRequest());
      // Notification levels, quiet hours and the channel export (M4-33).
      final notify = api.getPreferencesApi();
      await notify.putNotificationPreference(
        targetKind: 'channel',
        targetId: h.seed.general,
        notificationPreferencePut: NotificationPreferencePut(
          (b) => b..level = NotificationLevel.mute,
        ),
      );
      await notify.listMyNotificationPreferences();
      await notify.deleteNotificationPreference(
        targetKind: 'channel',
        targetId: h.seed.general,
      );
      QuietHoursRuleInput quiet(String end) => QuietHoursRuleInput(
        (b) => b
          ..weekdays = 31
          ..startLocal = '19:00'
          ..endLocal = end
          ..enabled = true,
      );
      final rule = (await notify.createQuietHoursRule(
        quietHoursRuleInput: quiet('07:00'),
      )).data!;
      await notify.listMyQuietHours();
      await notify.putQuietHoursRule(
        ruleId: rule.id,
        quietHoursRuleInput: quiet('06:00'),
      );
      await notify.deleteQuietHoursRule(ruleId: rule.id);
      h.server.world.grantCapability(h.seed.alex.id, h.seed.general, 'export');
      await api.dio.get<List<int>>(
        '/channels/${h.seed.general}/export',
        queryParameters: {
          'from': '2000-01-01T00:00:00.000Z',
          'to': '2100-01-01T00:00:00.000Z',
        },
        options: Options(
          responseType: ResponseType.bytes,
          extra: {
            'secure': [
              {'type': 'http', 'scheme': 'DPoP', 'name': 'dpopAuth'},
            ],
          },
        ),
      );
      await refused(
        notify.deleteQuietHoursRule(ruleId: world.nextId()),
        404,
        'not_found',
      );
    });

    walk('hosts', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      final why = ReasonBody((b) => b..reason = 'Check');
      final access = api.getAccessApi();
      // Hosts (M4-37): create, pair, a wrong and a right fingerprint, session users, the
      // declaration, the state, a grant `terminal`, the audit and the sessions.
      final hosts = api.getHostsApi();
      final code = (await hosts.createHost(
        hostCreate: HostCreate(
          (b) => b
            ..name = 'Build host'
            ..reason = 'Builds',
        ),
      )).data!;
      await hosts.listHosts();
      h.server.world.pairHost(code.hostId, ['term-alex', 'term-sam']);
      var host = (await hosts.getHost(hostId: code.hostId)).data!;
      HostConfirm confirm(String prefix) => HostConfirm(
        (b) => b
          ..fingerprintPrefix = prefix
          ..llmCredentials = LlmCredentials.organization
          ..declaredServerHost = false
          ..sessionUsers.add(
            HostSessionUserAssign(
              (u) => u
                ..userId = w.sam.id
                ..osUser = 'term-sam',
            ),
          )
          ..reason = 'Builds',
      );
      final mismatch = await hosts
          .confirmHost(
            hostId: host.id,
            ifMatch: '"${host.version}"',
            hostConfirm: confirm('ZZZZ-ZZZZ'),
          )
          .then<DioException?>(
            (_) => null,
            onError: (Object e) => e as DioException,
          );
      expect(mismatch?.response?.statusCode, 409);
      expect((mismatch?.response?.data as Map)['attempts_remaining'], 2);
      host = (await hosts.confirmHost(
        hostId: host.id,
        ifMatch: '"${host.version}"',
        hostConfirm: confirm('7kq2 9xta'),
      )).data!;
      expect(host.state, HostState.active);
      host = (await hosts.updateHost(
        hostId: host.id,
        ifMatch: '"${host.version}"',
        hostUpdate: HostUpdate(
          (b) => b
            ..assignedUserId = w.sam.id
            ..revokeSessionUsers.add(w.sam.id)
            ..reason = 'Rotate',
        ),
      )).data!;
      host = (await hosts.setHostLlmCredentials(
        hostId: host.id,
        ifMatch: '"${host.version}"',
        hostLlmCredentialsSet: HostLlmCredentialsSet(
          (b) => b
            ..llmCredentials = LlmCredentials.none
            ..reason = 'No login',
        ),
      )).data!;
      host = (await hosts.setHostState(
        hostId: host.id,
        ifMatch: '"${host.version}"',
        hostStateSet: HostStateSet(
          (b) => b
            ..state = HostStateSetStateEnum.disabled
            ..reason = 'Maintenance',
        ),
      )).data!;
      final onHost = GrantCreate(
        (b) => b
          ..subjectKind = GrantSubjectKind.user
          ..subjectId = w.sam.id
          ..targetKind = TargetKind.host
          ..targetId = host.id
          ..capabilities.add(Capability.terminal)
          ..reason = 'Builds',
      );
      final preview = (await access.previewGrant(grantCreate: onHost)).data!;
      expect(preview.text, contains('no session user (SR12)'));
      await access.createGrant(grantCreate: onHost);
      final events = (await api.getAuditApi().listAuditEvents(
        action: 'host.manage',
        resourceId: host.id,
      )).data!;
      expect(
        [for (final e in events.items) e.details['change']?.value],
        ['revoked', 'assigned'],
      );
      await api.getTerminalApi().listTerminalSessions(hostId: host.id);
      await hosts.issueHostPairingCode(hostId: host.id, reasonBody: why);
      await refused(hosts.getHost(hostId: world.nextId()), 404, 'not_found');
    });

    walk('terminal sessions', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      // The terminal sessions of M4-36 (24 6): open, read, attach again and close.
      final terminalHost = h.server.world.addTerminalHost(
        name: 'Linux VM',
        noisePublicKey: 'Zm9vYmFyZm9vYmFyZm9vYmFyZm9vYmFyZm9vYmFyMTI',
        sessionUsers: {w.alex.id: 'term-alex'},
        grantees: [w.alex.id],
      );
      final terminal = api.getTerminalApi();
      final opened = (await terminal.openTerminalSession(
        hostId: terminalHost.id,
        terminalSessionOpen: TerminalSessionOpen(
          (b) => b
            ..profile = 'shell'
            ..cols = 80
            ..rows = 24
            ..clientEphemeralKeyHash = 'A' * 43,
        ),
      )).data!;
      await terminal.getTerminalSession(sessionId: opened.session.id);
      await terminal.attachTerminalSession(
        sessionId: opened.session.id,
        terminalSessionAttach: TerminalSessionAttach(
          (b) => b
            ..cols = 100
            ..rows = 30
            ..clientEphemeralKeyHash = 'E' * 43,
        ),
      );
      await terminal.closeTerminalSession(
        sessionId: opened.session.id,
        reasonBody: ReasonBody((b) => b.reason = 'Done'),
      );
      await refused(
        terminal.getTerminalSession(sessionId: world.nextId()),
        404,
        'not_found',
      );
    });

    walk('files and the cross-cutting views', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      // The file operations of M4-22 (12 3, 8, 9): a PNG in one part, a second session that is
      // aborted, a third file that is deleted before it is attached.
      final fileApi = api.getFilesApi();
      final png = base64.decode(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
      );
      Future<UploadSession> startUpload(List<int> bytes) async =>
          (await fileApi.createUpload(
            channelId: w.general,
            idempotencyKey: h.server.world.nextId(),
            uploadCreate: UploadCreate(
              (b) => b
                ..name = 'shot.png'
                ..sizeBytes = bytes.length
                ..sha256 = sha256.convert(bytes).toString()
                ..declaredMimeType = 'image/png',
            ),
          )).data!;
      final upload = await startUpload(png);
      final part = (await fileApi.uploadPart(
        fileId: upload.fileId,
        partNumber: 1,
        contentDigest: 'sha-256=:${base64.encode(sha256.convert(png).bytes)}:',
        body: MultipartFile.fromBytes(png),
      )).data!;
      await fileApi.getUpload(fileId: upload.fileId);
      await fileApi.completeUpload(
        fileId: upload.fileId,
        idempotencyKey: h.server.world.nextId(),
        uploadComplete: UploadComplete((b) => b.parts.replace([part])),
      );
      await fileApi.getFile(fileId: upload.fileId);
      await fileApi.downloadFile(fileId: upload.fileId);
      await fileApi.downloadThumbnail(fileId: upload.fileId, variant: 'small');
      await fileApi.createFileTicket(
        fileId: upload.fileId,
        fileTicketCreate: FileTicketCreate(
          (b) => b..variant = FileTicketCreateVariantEnum.original,
        ),
      );
      h.server.world.fileSettings.transcriptionMode = 'service';
      await fileApi.requestTranscription(
        fileId: upload.fileId,
        idempotencyKey: h.server.world.nextId(),
      );
      await fileApi.getTranscript(fileId: upload.fileId);

      // The cross-cutting views of M4-23 (14 4, 4.9, 01 3.5 and D10).
      final search = api.getSearchApi();
      await search.search(q: 'release', type: 'threads');
      await search.searchThreadTitles(q: 'rel');
      await api.getMeApi().listMyMentions();
      await api.getRunsApi().listActiveRuns();
      await api.getRunsApi().listRunHistory();
      await fileApi.abortUpload(fileId: (await startUpload(png)).fileId);
      await fileApi.deleteFile(fileId: (await startUpload(png)).fileId);
      await refused(fileApi.getFile(fileId: world.nextId()), 404, 'not_found');
    });

    walk('the agent interface', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      // The agent interface of M4-21 (09 9, 10, 11).
      final agentWorld = h.server.world;
      final ui = FakeAgentInterface.of(agentWorld)
        ..currentSession(w.releaseNotes, w.robin.id);
      agentWorld.setChannelOperator(w.general, w.robin.id);
      final trigger = w.post(w.alex, w.releaseNotes, '@robin check');
      final cardRun = agentWorld.createRun(
        agentId: w.robin.id,
        triggeringMessageId: trigger['id']! as String,
        triggeredBy: w.alex.id,
      );
      final card = ui.postCard(w.robin.id, w.releaseNotes, 'Approve?', [
        {
          'custom_id': 'ok',
          'type': 'button',
          'definition': {'label': 'OK', 'value': 'ok'},
        },
      ], runId: cardRun['id']! as String);
      final component =
          ((agentWorld.messages[card]!['components']! as List<Object?>).single
                  as Map)['id']!
              as String;
      await api.getInteractionsApi().createInteraction(
        componentId: component,
        interactionCreate: InteractionCreate(
          (b) => b..clientInteractionId = agentWorld.nextId(),
        ),
      );
      final command = ui.registerCommand(
        w.robin.id,
        'model',
        options: [
          {
            'name': 'name',
            'description': 'Model',
            'type': 'string',
            'required': true,
            'autocomplete': true,
          },
        ],
        autocomplete: (_, _, _) => [
          {'name': 'model-large', 'value': 'model-large'},
        ],
      );
      final commandsApi = api.getCommandsApi();
      await commandsApi.listChannelCommands(channelId: w.general);
      await commandsApi.autocompleteCommand(
        channelId: w.general,
        commandId: command,
        autocompleteQuery: AutocompleteQuery(
          (b) => b
            ..option = 'name'
            ..value = 'm',
        ),
      );
      await commandsApi.invokeCommand(
        channelId: w.general,
        commandId: command,
        commandInvoke: CommandInvoke(),
        idempotencyKey: agentWorld.nextId(),
      );
      await api.getRunsApi().listThreadRuns(threadId: w.releaseNotes);
      await api.getStatsApi().getThreadCosts(threadId: w.releaseNotes);
      final sessionsApi = api.getThreadsApi();
      await sessionsApi.listAgentSessions(threadId: w.releaseNotes);
      await sessionsApi.resetAgentSession(
        threadId: w.releaseNotes,
        idempotencyKey: agentWorld.nextId(),
      );
      await sessionsApi.bindAgentSession(
        threadId: w.releaseNotes,
        agentSessionBind: AgentSessionBind(
          (b) => b..externalSessionRef = 'sess-earlier',
        ),
        idempotencyKey: agentWorld.nextId(),
      );
      await refused(
        api.getInteractionsApi().createInteraction(
          componentId: world.nextId(),
          interactionCreate: InteractionCreate(
            (b) => b..clientInteractionId = world.nextId(),
          ),
        ),
        404,
        'not_found',
      );
    });

    walk('statistics and the status page', (alex, api) async {
      // The statistics of M6-06 answer what the world holds, within the contract.
      h.server.world.stats['getUsageStats'] = {
        'buckets': [
          {
            'start': '2026-10-12T00:00:00.000Z',
            'group_key': '0192f4a0-7b1c-7000-8a00-000000000001',
            'metrics': {'messages': 3.0},
            'below_min_group': ['active_people'],
          },
        ],
      };
      h.server.world.stats['getCostStats'] = {
        'currency': 'EUR',
        'buckets': [
          {
            'start': '2026-10-12T00:00:00.000Z',
            'billing_mode': 'personal',
            'amount_micros': 600000,
            'is_estimate': true,
          },
        ],
      };
      final stats = api.getStatsApi();
      final from = DateTime.utc(2026, 10, 10);
      final to = DateTime.utc(2026, 10, 17);
      await stats.getUsageStats(from: from, to: to);
      await stats.getRunStats(from: from, to: to);
      await stats.getToolCallStats(from: from, to: to);
      await stats.getErrorStats(from: from, to: to);
      await stats.getCostStats(from: from, to: to, groupBy: 'agent');
      // The views of M6-16 answer an empty body without a stored one, within the contract.
      await stats.getStatsLive();
      await stats.getStatsTimeline(
        from: to.subtract(const Duration(hours: 1)),
        to: to,
      );
      await stats.getStatsSlo();
      await stats.getStatsBackends(from: from, to: to);

      // The status page of M7-21: the seven operations within the contract.
      final statusApi = api.getStatusApi();
      final statusComponent = (await statusApi.createStatusComponent(
        statusComponentInput: StatusComponentInput(
          (b) => b
            ..name = 'Messages'
            ..description = 'Messages and sync',
        ),
        idempotencyKey: h.server.world.nextId(),
      )).data!;
      await statusApi.updateStatusComponent(
        componentId: statusComponent.id,
        statusComponentInput: StatusComponentInput(
          (b) => b
            ..name = 'Messages'
            ..state = StatusComponentState.degraded,
        ),
        idempotencyKey: h.server.world.nextId(),
      );
      final incident = (await statusApi.createStatusIncident(
        statusIncidentCreate: StatusIncidentCreate(
          (b) => b
            ..title = 'Messages delayed'
            ..kind = StatusIncidentKind.incident
            ..impact = StatusIncidentImpact.minor
            ..startedAt = DateTime.utc(2026, 10, 20, 9)
            ..componentIds.add(statusComponent.id)
            ..bodyMd = 'We are looking into it.',
        ),
        idempotencyKey: h.server.world.nextId(),
      )).data!;
      await statusApi.addStatusIncidentUpdate(
        incidentId: incident.id,
        statusIncidentUpdateCreate: StatusIncidentUpdateCreate(
          (b) => b
            ..state = StatusIncidentState.resolved
            ..bodyMd = 'Delays are resolved.',
        ),
        idempotencyKey: h.server.world.nextId(),
      );
      expect(
        (await statusApi.getStatus()).data!.overallState,
        StatusComponentState.degraded,
      );
      h.server.world.statusPublicEnabled = true;
      await statusApi.getPublicStatus();
      await statusApi.deleteStatusComponent(componentId: statusComponent.id);
      await refused(
        stats.getStatsTimeline(
          from: to.subtract(const Duration(seconds: 30)),
          to: to,
        ),
        400,
        'validation_failed',
      );
    });

    walk('deletion and undo', (alex, api) async {
      final w = h.seed;
      final world = h.server.world;
      // FEAT-delete-spaces-chats: delete and undo a chat, a channel and a space (01 6.18).
      final deleteThreads = api.getThreadsApi();
      await deleteThreads.getThreadDeletion(threadId: w.releaseNotes);
      await deleteThreads.deleteThread(threadId: w.releaseNotes);
      await deleteThreads.restoreThread(threadId: w.releaseNotes);
      h.server.world.grantCapability(w.alex.id, w.support, 'manage');
      final deleteChannels = api.getChannelsApi();
      await deleteChannels.getChannelDeletion(channelId: w.support);
      await deleteChannels.deleteChannel(
        channelId: w.support,
        channelDelete: ChannelDelete((b) => b..trashProjectFolder = false),
      );
      await deleteChannels.restoreChannel(channelId: w.support);
      final deleteSpaces = api.getSpacesApi();
      await deleteSpaces.getSpaceDeletion(spaceId: w.space);
      await deleteSpaces.deleteSpace(spaceId: w.space);
      await deleteSpaces.restoreSpace(spaceId: w.space);
      await refused(
        deleteThreads.getThreadDeletion(threadId: world.nextId()),
        404,
        'not_found',
      );
    });

    walk('built-in agents', (alex, api) async {
      final w = h.seed;
      // A1-08: the built-in agent operations of "New agent" (26 8.2).
      final hostRunner = h.server.world.addAgent(
        handle: 'contract-runner',
        displayName: 'Contract runner',
        adapterKind: 'code_runner',
        hostsAgents: 'host',
      );
      final builtin = api.getAgentsApi();
      await builtin.listAgentTemplates();
      await builtin.interviewAgent(
        agentInterviewRequest: AgentInterviewRequest((b) => b.turns.clear()),
      );
      final hosted = (await builtin.createAgent(
        idempotencyKey: h.server.world.nextId(),
        agentCreate: AgentCreate(
          (b) => b
            ..handle = 'contract-notes'
            ..displayName = 'Notes'
            ..adapterKind = 'claude_agent'
            ..hostedBy = hostRunner.id,
        ),
      )).data!;
      final raised = (await builtin.setAgentToolClass(
        agentId: hosted.id,
        ifMatch: '"${hosted.version}"',
        toolClassSet: ToolClassSet(
          (b) => b
            ..toolClass = ToolClass.scoped
            ..reason = 'New agent',
        ),
      )).data!;
      expect(raised.toolClass, ToolClass.scoped);
      await builtin.putAgentDefinition(
        agentId: hosted.id,
        agentDefinition: AgentDefinition(
          (b) => b
            ..instructions = 'Keep notes.'
            ..settings.toolClassWish = ToolClass.scoped
            ..origin.kind = AgentDefinitionOriginKindEnum.manual,
        ),
      );
      await builtin.getAgentDefinition(agentId: hosted.id);
      final hostedChannel = (await api.getChannelsApi().createChannel(
        spaceId: w.space,
        idempotencyKey: h.server.world.nextId(),
        channelCreate: ChannelCreate(
          (b) => b
            ..kind = ChannelCreateKindEnum.text
            ..name = 'contract-notes',
        ),
      )).data!;
      await api.getChannelsApi().setChannelOperator(
        channelId: hostedChannel.id,
        ifMatch: '"${hostedChannel.version}"',
        operatorSet: OperatorSet(
          (b) => b
            ..mode = OperatorMode.agent
            ..agentId = hosted.id
            ..reason = 'New agent',
        ),
      );

      // A1-09: the versions, Change runner and Disable of a built-in agent (26 8.4).
      await builtin.listAgentDefinitionVersions(agentId: hosted.id);
      await builtin.getAgentDefinition(agentId: hosted.id, version: 1);
      final secondRunner = h.server.world.addAgent(
        handle: 'contract-runner-2',
        displayName: 'Second runner',
        adapterKind: 'code_runner',
        hostsAgents: 'host',
      );
      final current = (await builtin.getAgent(agentId: hosted.id)).data!;
      final moved = (await builtin.setAgentHost(
        agentId: hosted.id,
        ifMatch: '"${current.version}"',
        hostSet: HostSet(
          (b) => b
            ..hostedBy = secondRunner.id
            ..reason = 'Move agent Notes',
        ),
      )).data!;
      expect(moved.hostedBy, secondRunner.id);
      await builtin.disableAgent(
        agentId: hosted.id,
        reasonBody: ReasonBody((b) => b..reason = 'Not needed'),
      );
      await refused(
        builtin.setAgentToolClass(
          agentId: hosted.id,
          ifMatch: '"${hosted.version}"',
          toolClassSet: ToolClassSet(
            (b) => b
              ..toolClass = ToolClass.scoped
              ..reason = 'Stale',
          ),
        ),
        412,
        'version_conflict',
      );
    });

    walk('computer use', (alex, api) async {
      final world = h.server.world;
      // CU-07: the owner's computer sessions, a stop and the switch-off (27 12.2).
      final desk = h.server.world.addTerminalHost(
        name: 'Desk',
        noisePublicKey: 'Zm9vYmFyZm9vYmFyZm9vYmFyZm9vYmFyZm9vYmFyMTI',
      );
      h.server.world.reportComputer(desk.id, enabled: true, generation: 1);
      final computerSession = h.server.world.openComputerSession(
        hostId: desk.id,
        userId: h.seed.alex.id,
      );
      final computer = api.getTerminalApi();
      await computer.listComputerSessions();
      await computer.stopComputerSession(sessionId: computerSession.id);
      await computer.disableComputerDevice(hostId: desk.id);
      await refused(
        computer.stopComputerSession(sessionId: world.nextId()),
        404,
        'not_found',
      );
    });

    walk('cloud agents', (alex, api) async {
      final world = h.server.world;
      final account = world.cloud.addAccount(
        label: 'Account A',
        fiveHour: 42,
        sevenDay: 100,
        loginExpiresAt: world.now().add(const Duration(days: 30)),
      );
      world.cloud.usage[account] = [
        {'hour': '2026-10-10T09:00:00.000Z', 'five_hour_percent': 42},
      ];
      final session = world.cloud.addSession(
        state: 'working',
        runState: 'running',
        threadId: h.seed.releaseNotes,
        accountId: account,
        branch: 'feat/example',
        sessionRef: 'session_example',
      );
      world.cloud
        ..addLog(
          action: 'started',
          subject: 'session',
          code: 'session_launched',
          subjectId: session,
        )
        ..addService(name: 'Cloud service', lastSeen: world.now());
      final cloud = api.getCloudApi();
      final settings = (await cloud.getCloudSettings()).data!;
      final put = CloudSettingsPut(
        (b) => b
          ..startsPaused = true
          ..defaultPlace = CloudPlaceValue.cloud
          ..maxSessions = 4,
      );
      await cloud.putCloudSettings(
        ifMatch: '"${settings.version}"',
        cloudSettingsPut: put,
      );
      await refused(
        cloud.putCloudSettings(
          ifMatch: '"${settings.version}"',
          cloudSettingsPut: put,
        ),
        412,
        'version_conflict',
      );
      await cloud.listCloudAccounts();
      await cloud.setCloudAccountPause(
        accountId: account,
        cloudAccountPausePut: CloudAccountPausePut((b) => b..paused = true),
      );
      await cloud.listCloudAccountUsage(
        accountId: account,
        from: world.now().subtract(const Duration(days: 7)),
        to: world.now(),
      );
      await cloud.listCloudSessions(open: true, actor: CloudActor.nobody);
      await cloud.getCloudSession(cloudSessionId: session);
      const message = '0123456789abcdef0123456789abcdef';
      final unclear = world.cloud.addSession(
        state: 'message_unclear',
        runState: 'running',
        actor: 'owner',
        unclearMessageId: message,
      );
      Future<Object?> answer(String messageId) => cloud.answerCloudSession(
        cloudSessionId: unclear,
        cloudSessionAnswer: CloudSessionAnswer(
          (b) => b
            ..messageId = messageId
            ..sendAgain = true,
        ),
      );
      await answer(message);
      await refused(answer('f' * 32), 409, 'conflict');
      await cloud.stopCloudSession(cloudSessionId: unclear);
      await cloud.listCloudLog(subjectId: session);
      final failed = world.cloud.addSession(
        state: 'out_of_time',
        runState: 'failed',
        actor: 'owner',
        pullRequestUrl: 'https://git.example.com/pulls/1',
      );
      final seen = (await cloud.getCloudSession(cloudSessionId: failed))
          .data!
          .stateSince;
      Future<Object?> dismiss(String id, DateTime since) =>
          cloud.dismissCloudSession(
            cloudSessionId: id,
            cloudSessionDismissal: CloudSessionDismissal(
              (b) => b..stateSince = since,
            ),
            idempotencyKey: world.nextId(),
          );
      await refused(dismiss(session, seen), 409, 'conflict');
      await refused(
        dismiss(failed, seen.subtract(const Duration(minutes: 1))),
        409,
        'conflict',
      );
      await dismiss(failed, seen);
      final together = await cloud.dismissCloudSessions(
        idempotencyKey: world.nextId(),
        cloudSessionsDismissal: CloudSessionsDismissal(
          (b) => b.sessions.addAll([
            for (final id in [failed, session])
              CloudSeenSession(
                (b) => b
                  ..id = id
                  ..stateSince = seen,
              ),
          ]),
        ),
      );
      expect(together.data!.items.single.dismissedAt, isNotNull);
      await cloud.activateCloudAccount(
        accountId: account,
        idempotencyKey: world.nextId(),
      );
      await cloud.removeCloudAccount(
        accountId: account,
        idempotencyKey: world.nextId(),
      );
      await cloud.signInCloudAccount(
        accountId: account,
        idempotencyKey: world.nextId(),
      );
      final added = (await cloud.addCloudAccount(
        cloudAccountAdd: CloudAccountAdd((b) => b..label = 'Account C'),
        idempotencyKey: world.nextId(),
      )).data!;
      Future<Object?> code() => cloud.answerCloudAccountTask(
        accountTaskId: added.id,
        cloudAccountTaskAnswer: CloudAccountTaskAnswer(
          (b) => b..answer = 'example-code',
        ),
      );
      await refused(code(), 409, 'conflict');
      world.cloud.accountTasks[added.id]!
        ..['state'] = 'link'
        ..['link'] = 'https://login.example.com/start'
        ..['link_expires_at'] = world.stamp(
          world.now().add(const Duration(minutes: 10)),
        );
      await code();
      await refused(code(), 409, 'conflict');
      expect((await cloud.listCloudAccountTasks()).data!.items, hasLength(4));
      world.cloud.reportService(
        world.cloud.services.keys.single,
        version: '1.4.0',
        alerts: [('login_expires_soon', account)],
      );
      expect(
        (await cloud.listCloudServices()).data!.items.single.alerts,
        hasLength(1),
      );
      final thread = h.seed.releaseNotes;
      final channel = world.threads[thread]!['channel_id']! as String;
      final local = CloudPlacePut(
        (b) => b
          ..place = CloudPlaceChoice.local
          ..reason = 'Needs the local network',
      );
      await cloud.setChannelCloudPlace(
        channelId: channel,
        cloudPlacePut: local,
      );
      final inherited = (await cloud.getThreadCloudPlace(threadId: thread))
          .data!;
      expect(inherited.effective, CloudPlaceValue.local);
      expect(inherited.source_, CloudPlaceSource.channel);
      await cloud.setThreadCloudPlace(threadId: thread, cloudPlacePut: local);
      await cloud.getChannelCloudPlace(channelId: channel);
      expect((await cloud.listCloudPlaces()).data!.items, hasLength(2));
      await refused(
        cloud.setThreadCloudPlace(
          threadId: thread,
          cloudPlacePut: local.rebuild(
            (b) => b..reason = 'bothy_app_EXAMPLE0123456789',
          ),
        ),
        400,
        'validation_failed',
      );
      final app = (await api.getAppsApi().listApps()).data!.items.single;
      expect(
        (await api.getTokensApi().listTokens(principalId: app.id))
            .data!
            .items
            .single
            .lastUsedAt,
        isNotNull,
      );
      await refused(
        cloud.getCloudSession(cloudSessionId: world.nextId()),
        404,
        'not_found',
      );
    });

    test('the groups together answered every handler with a 2xx', () {
      if (passed.length != groups.length) {
        markTestSkipped(
          'needs every group of this file to pass in this run; '
          'passed ${passed.length} of ${groups.length}',
        );
        return;
      }
      expect(h.server.rest.handled.difference(served), isEmpty);
    });
  });

  test('every frame of a gateway session validates', () async {
    final alex = h.device();
    final s = await signedIn(h, alex);
    final raw = RawClient(h.server.baseUri, alex.key);
    final w = h.seed;
    w.post(w.sam, w.releaseNotes, 'Before the catch-up');
    h.server.world.catchupPageSize = 1;
    final g = await RawGateway.connect(h.server.gatewayUri, raw);
    await g.identify(
      s.token,
      s.deviceId,
      cursor: 0,
      epoch: h.server.world.syncEpoch,
    );
    await g.waitFor('catchup.complete');
    final robin = h.server.addAgent(
      w.robin.id,
      const AgentScript([
        AgentStep.queue(),
        AgentStep.start(),
        AgentStep.patch([
          {'op': 'add', 'path': '/status_line', 'value': 'Working'},
        ]),
      ], pause: Duration(milliseconds: 5)),
    );
    g
      ..send('heartbeat', {'last_seq': 0})
      ..send('focus', {
        'thread_ids': [w.releaseNotes],
      })
      ..send('focus', {
        'thread_ids': [for (var i = 0; i < 21; i++) w.releaseNotes],
      })
      ..send('ack', {'seq': 1});
    await g.waitFor('heartbeat_ack');
    await g.waitFor('error', count: 2);
    w.post(w.sam, w.releaseNotes, 'Live');
    h.server.world.createMessage(w.alex.id, w.releaseNotes, {
      'client_msg_id': h.server.world.nextId(),
      'content_md': 'Robin, look',
      'mention_ids': [w.robin.id],
    });
    h.server.world.setAccess(w.alex.id, w.support, 'read');
    await g.waitFor('dispatch', count: 8);
    final types = {for (final d in g.data('dispatch')) d['type']};
    expect(
      types,
      containsAll([
        'message.created',
        'message.updated',
        'run.state_changed',
        'access.changed',
      ]),
    );
    // The script ended: its patch went out (an event, no fixed wait).
    await robin.done;
    expect(types.length, greaterThan(3));
    expect(
      g.ops,
      containsAll([
        'ready',
        'cursor',
        'catchup.complete',
        'heartbeat_ack',
        'error',
      ]),
    );
    final other = await RawGateway.connect(h.server.gatewayUri, raw);
    h.server.faults.resyncRequired('retention');
    await other.identify(s.token, s.deviceId, cursor: 0);
    await other.waitFor('resync_required');
    await g.waitClosed();
    expect(g.closeCode, 4017, reason: 'one connection per device');
    await other.close();
    raw.close();
    expect(h.server.violations, isEmpty);
  });

  test('the snapshot and read states carry the unread and mention counts', () {
    final w = h.seed;
    final world = h.server.world;
    w.post(w.sam, w.releaseNotes, 'One');
    world.createMessage(w.sam.id, w.releaseNotes, {
      'client_msg_id': world.nextId(),
      'content_md': 'Alex, look',
      'mention_ids': [w.alex.id],
    });
    w.post(w.alex, w.releaseNotes, 'Mine');
    final unread =
        world.snapshot(w.alex.id)['unread_threads']! as List<Object?>;
    expect(unread, [
      {
        'thread_id': w.releaseNotes,
        'channel_id': w.general,
        'unread_count': 2,
        'mention_count': 1,
        'last_message_seq': 3,
        'last_read_seq': 0,
      },
    ]);
    expect(
      world.putReadState(w.alex.id, w.releaseNotes, 1)['mention_count'],
      1,
    );
    world.putReadState(w.alex.id, w.releaseNotes, 3);
    expect(world.snapshot(w.alex.id)['unread_threads'], isEmpty);
    expect(
      ContractSchemas.load().validate(world.snapshot(w.sam.id), 'Snapshot'),
      isEmpty,
    );
  });

  test('a reaction does not raise the message version (04 9.3)', () async {
    final w = h.seed;
    final m = w.post(w.alex, w.releaseNotes, 'Hello Sam');
    h.server.world.react(w.sam.id, m['id']! as String, 'thumbsup', add: true);
    final edited = h.server.world.updateMessage(
      w.alex.id,
      m['id']! as String,
      1,
      {'content_md': 'Hello Sam and Robin'},
    );
    expect(edited['version'], 2);
  });

  test('an invalid body fails with the pointer', () async {
    final alex = h.device();
    final s = await signedIn(h, alex);
    final raw = RawClient(h.server.baseUri, alex.key);
    final path = '/api/v1/threads/${h.seed.releaseNotes}/messages';
    final r = await raw.send(
      'POST',
      path,
      headers: {
        'Authorization': 'DPoP ${s.token}',
        'DPoP': await raw.proof(
          method: 'POST',
          htu: '${h.server.baseUri.origin}$path',
          accessToken: s.token,
          nonce: h.server.verifier.currentNonce,
        ),
      },
      body: {
        'client_msg_id': h.server.world.nextId(),
        'content_md': 'x',
        'colour': 'red',
      },
    );
    raw.close();
    expect(r.status, 400);
    expect(r.code, 'validation_failed');
    expect((r.body! as Map)['errors'], [
      {'pointer': '/colour', 'code': 'unknown_member'},
    ]);
    expect(h.server.violations.single, contains('/colour'));
    expect(h.server.world.messagesOf(h.seed.releaseNotes), isEmpty);
  });

  test('an invalid frame closes with 4002 and names the pointer', () async {
    final alex = h.device();
    final s = await signedIn(h, alex);
    final raw = RawClient(h.server.baseUri, alex.key);
    final g = await RawGateway.connect(h.server.gatewayUri, raw);
    await g.identify(s.token, s.deviceId);
    await g.waitFor('ready');
    g.send('heartbeat', {'last_seq': 'seven'});
    await g.waitClosed();
    raw.close();
    expect(g.closeCode, 4002);
    expect(h.server.violations.single, contains('/d/last_seq'));
  });

  test('the embedded copy equals docs/api (D-M4-18-17)', () {
    final files = ContractSchemas.load();
    final copy = ContractSchemas.embedded();
    List<String> facts(ContractSchemas c) => [
      for (final o in c.operations)
        '${o.operationId} ${o.method} ${o.path} ${o.requestSchema} '
            '${o.responseSchemas}',
    ];
    expect(facts(copy), facts(files));
    expect(copy.validate({'last_read_seq': -1}, 'ReadStatePut'), hasLength(1));
    expect(identical(ContractSchemas.embedded(), copy), isTrue);
  });

  test('the validator reports each rule with its pointer', () {
    final contract = ContractSchemas.load();
    String codes(Object? value, String schema) => [
      for (final v in contract.validate(value, schema))
        '${v.pointer} ${v.code}',
    ].join(', ');
    expect(codes({'kind': 'thread'}, 'EventResource'), isEmpty);
    expect(
      codes({'id': 'x'}, 'EventResource'),
      '/kind required, /id invalid_format',
    );
    expect(
      codes({'last_read_seq': -1}, 'ReadStatePut'),
      '/last_read_seq too_small',
    );
    expect(
      codes({'last_read_seq': 1, 'x': 1}, 'ReadStatePut'),
      '/x unknown_member',
    );
    expect(
      codes({
        'thread_ids': [1],
      }, 'GatewayFocus'),
      '/thread_ids/0 invalid_type',
    );
    expect(codes('2026-13', 'Timestamp'), ' invalid_format');
    expect(codes('queued', 'RunState'), isEmpty);
    expect(codes('lost', 'RunState'), ' invalid_enum');
    expect(
      codes({'type': 'nothing.happened'}, 'Event'),
      '/type invalid_enum',
      reason: 'oneOf with a discriminator',
    );
    expect(contract.response('logout', 204, {'a': 1}).single.code, 'invalid');
    expect(
      [for (final v in contract.response('getMe', 418, null)) v.code],
      ['invalid_type', 'invalid'],
      reason: 'default needs a problem body, and a 4xx must be listed',
    );
    expect(contract.request('getMe', {'a': 1}).single.code, 'invalid');
    expect(
      contract
          .serverFrame({'op': 'nothing', 'd': <String, Object?>{}})
          .single
          .pointer,
      '/op',
    );
    expect(() => contract.operation('noSuchOperation'), throwsArgumentError);
  });

  test('path, query and header parameters are checked with the pointers of the server '
      '(06 5)', () async {
    final alex = h.device();
    final s = await signedIn(h, alex);
    final raw = RawClient(h.server.baseUri, alex.key);
    Future<RawResponse> get(String path, String query) async => raw.send(
      'GET',
      '$path$query',
      headers: {
        'Authorization': 'DPoP ${s.token}',
        'DPoP': await raw.proof(
          method: 'GET',
          htu: '${h.server.baseUri.origin}$path',
          accessToken: s.token,
          nonce: h.server.verifier.currentNonce,
        ),
      },
    );
    List<Object?> errors(RawResponse r) => (r.body! as Map)['errors']! as List;

    final bad = await get('/api/v1/threads/not-a-uuid/messages', '?limit=many');
    expect(bad.status, 400);
    expect(bad.code, 'validation_failed');
    expect(errors(bad), [
      {'pointer': '#path/thread_id', 'code': 'invalid_format'},
      {'pointer': '#query/limit', 'code': 'invalid_type'},
    ]);
    final missing = await get('/api/v1/search', '?type=threads');
    expect(errors(missing), [
      {'pointer': '#query/q', 'code': 'required'},
    ]);
    final list = await get(
      '/api/v1/search',
      '?q=release&channel_id=${h.seed.general}&channel_id=x',
    );
    expect(errors(list), [
      {'pointer': '#query/channel_id', 'code': 'invalid_format'},
    ]);
    raw.close();
    expect(h.server.violations, hasLength(3));
    expect(h.server.violations.first, contains('#path/thread_id'));
  });

  test(
    'a problem answer is held against the operation and x-problem-codes',
    () {
      final contract = ContractSchemas.load();
      JsonMap problem(int status, String code) => {
        'type': '/api/v1/problems/$code',
        'title': code,
        'status': status,
        'code': code,
        'correlation_id': '0192f4a0-7b1c-7577-8bf0-c4f4ee4f887e',
      };
      String check(String op, int status, JsonMap body) => [
        for (final v in contract.response(op, status, body))
          '${v.pointer} ${v.code}',
      ].join(', ');
      expect(
        check('moveThread', 409, problem(409, 'operator_mismatch')),
        isEmpty,
      );
      expect(
        check('moveThread', 422, problem(422, 'operator_mismatch')),
        '/code invalid',
        reason: 'x-problem-codes gives operator_mismatch 409',
      );
      expect(
        check('moveThread', 409, problem(409, 'no_such_code')),
        '/code invalid_enum',
      );
      expect(
        check('getMe', 404, problem(404, 'not_found')),
        ' invalid',
        reason: 'getMe lists no 404; only a 5xx falls to default',
      );
      expect(check('getMe', 503, problem(503, 'unavailable')), isEmpty);
      expect(
        check('getMe', 403, {...problem(403, 'forbidden'), 'status': 400}),
        '/status invalid',
      );
      expect(
        contract.response(
          'createGrant',
          404,
          problem(404, 'not_found'),
          alsoListed: const {404},
        ),
        isEmpty,
      );
    },
  );

  test('every status of undocumentedServerStatuses is still missing in the contract', () {
    final contract = ContractSchemas.load();
    for (final MapEntry(key: op, value: statuses)
        in undocumentedServerStatuses.entries) {
      for (final status in statuses) {
        expect(
          contract.operation(op).responseSchemas.keys,
          isNot(contains('$status')),
          reason: 'openapi.yaml lists $status for $op now: remove the entry',
        );
      }
    }
  });

  test('the validator knows every keyword and format docs/api uses', () {
    expect(ContractSchemas.load().unknownKeywords(), isEmpty);
    final probe = ContractSchemas.fromDocuments({
      'components': {
        'schemas': {
          'Probe': {
            'type': 'object',
            'description': 'An annotation passes.',
            'x-note': 'An extension passes.',
            'properties': {
              'tags': {
                'type': 'array',
                'contains': {'type': 'string'},
              },
              'host': {'type': 'string', 'format': 'hostname'},
            },
          },
        },
      },
    }, const {});
    expect(probe.unknownKeywords(), [
      'openapi.yaml/components/schemas/Probe/properties/tags: contains',
      'openapi.yaml/components/schemas/Probe/properties/host: format hostname',
    ]);
  });

  test('uniqueItems, minProperties and the formats are checked', () {
    final contract = ContractSchemas.load();
    String codes(Object? value, String schema) => [
      for (final v in contract.validate(value, schema))
        '${v.pointer} ${v.code}',
    ].join(', ');
    expect(codes(<String, Object?>{}, 'SidebarChannelPut'), ' invalid');
    final probe = ContractSchemas.fromDocuments({
      'components': {
        'schemas': {
          'Probe': {
            'type': 'object',
            'properties': {
              'ids': {'type': 'array', 'uniqueItems': true},
              'mail': {'type': 'string', 'format': 'email'},
              'link': {'type': 'string', 'format': 'uri'},
              'small': {'type': 'integer', 'format': 'int32'},
            },
          },
        },
      },
    }, const {});
    expect(
      [
        for (final v in probe.validate({
          'ids': [1, 1],
          'mail': 'alex',
          'link': 'no scheme',
          'small': 1 << 40,
        }, 'Probe'))
          '${v.pointer} ${v.code}',
      ],
      [
        '/ids invalid',
        '/mail invalid_format',
        '/link invalid_format',
        '/small invalid_format',
      ],
    );
    expect(
      probe.validate({
        'ids': [1, 2],
        'mail': 'alex@example.com',
        'link': 'https://example.com/a',
        'small': 7,
      }, 'Probe'),
      isEmpty,
    );
  });
}
