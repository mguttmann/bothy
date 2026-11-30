// SPDX-License-Identifier: Apache-2.0

// The typed payloads of the app's outbox operations (#1289): each map below is the payload the
// writer of the operation stored before the classes existed (an entry an older app queued). It
// decodes with the class of its kind, and the class writes it back unchanged, so the writer and
// the executor share one key list and the stored JSON stays what it was.

import 'package:client/sync/agent_ops.dart';
import 'package:client/sync/message_ops_app.dart';
import 'package:client/sync/notify_ops.dart';
import 'package:client/sync/op_payload.dart';
import 'package:client/sync/sidebar_ops.dart';
import 'package:client/sync/thread_ops.dart';
import 'package:client/sync/wake_ops.dart';
import 'package:domain/domain.dart';
import 'package:flutter_test/flutter_test.dart';

const String _a = '0192f4a0-7b1c-78f9-8074-000000000101';
const String _b = '0192f4a0-7b1c-78f9-8074-000000000102';

/// A stored payload of an older version of the app, with the class that reads it.
typedef _Old = ({
  String kind,
  Map<String, Object?> json,
  OpPayload Function(Map<String, Object?>) decode,
});

void main() {
  final List<_Old> old = [
    (
      kind: NotifyOps.putNotificationPreference,
      json: {
        'target_kind': 'channel',
        'target_id': _a,
        'level': 'mute',
        'muted_until': '2026-12-01T08:00:00.000Z',
      },
      decode: PutNotificationPreferencePayload.fromJson,
    ),
    (
      kind: NotifyOps.putNotificationPreference,
      json: {'target_kind': 'space', 'target_id': _a, 'level': 'all'},
      decode: PutNotificationPreferencePayload.fromJson,
    ),
    (
      kind: NotifyOps.deleteNotificationPreference,
      json: {'target_kind': 'thread', 'target_id': _a},
      decode: DeleteNotificationPreferencePayload.fromJson,
    ),
    (
      kind: NotifyOps.createQuietHoursRule,
      json: {
        'local_id': _a,
        'weekdays': 31,
        'start_local': '19:00',
        'end_local': '07:00',
        'time_zone': 'Europe/Berlin',
        'enabled': true,
      },
      decode: CreateQuietHoursRulePayload.fromJson,
    ),
    (
      kind: NotifyOps.putQuietHoursRule,
      json: {
        'rule_id': null,
        'weekdays': 96,
        'start_local': '00:00',
        'end_local': '00:00',
        'enabled': false,
      },
      decode: PutQuietHoursRulePayload.fromJson,
    ),
    (
      kind: NotifyOps.deleteQuietHoursRule,
      json: {'rule_id': _a},
      decode: QuietHoursRuleIdPayload.fromJson,
    ),
    (
      kind: SidebarOps.putMySidebarSpace,
      json: {
        'space_id': _a,
        'collapsed': true,
        'sort_key': 'a0V',
        'channel_order': [_b, _a],
      },
      decode: SidebarSpacePayload.fromJson,
    ),
    (
      kind: SidebarOps.putMySidebarSpace,
      json: {'space_id': _a, 'collapsed': false, 'channel_order': <String>[]},
      decode: SidebarSpacePayload.fromJson,
    ),
    (
      kind: SidebarOps.putMySidebarChannel,
      json: {
        'channel_id': _a,
        'thread_order': [_b],
      },
      decode: SidebarChannelPayload.fromJson,
    ),
    (
      kind: SidebarOps.putMySidebarChannel,
      json: {'channel_id': _a, 'hidden': true},
      decode: SidebarChannelPayload.fromJson,
    ),
    (
      kind: SidebarOps.putMySidebarChannel,
      json: {'channel_id': _a, 'pinned': false},
      decode: SidebarChannelPayload.fromJson,
    ),
    (
      kind: SidebarOps.putMySidebarChannel,
      json: {
        'channel_id': _a,
        'pinned_threads': [_b],
      },
      decode: SidebarChannelPayload.fromJson,
    ),
    (
      kind: AppMessageOps.markThreadUnread,
      json: {'last_read_seq': 41},
      decode: MarkThreadUnreadPayload.fromJson,
    ),
    (
      kind: AppMessageOps.pinMessage,
      json: {'message_id': _a},
      decode: (j) => PinMessagePayload.fromJson(j, pinned: true),
    ),
    (
      kind: AppMessageOps.unpinMessage,
      json: {'message_id': _a},
      decode: (j) => PinMessagePayload.fromJson(j, pinned: false),
    ),
    (
      kind: AppMessageOps.setThreadTitle,
      json: {'title': 'Release notes'},
      decode: SetThreadTitlePayload.fromJson,
    ),
    (
      kind: AppMessageOps.moveThread,
      json: {'target_channel_id': _b, 'reason': 'Belongs to support'},
      decode: MoveThreadPayload.fromJson,
    ),
    (
      kind: AppMessageOps.createPersonalTemplate,
      json: {'name': 'Standup', 'content_md': 'Yesterday, today'},
      decode: CreatePersonalTemplatePayload.fromJson,
    ),
    (
      kind: AppMessageOps.cancelRun,
      json: {'run_id': _a},
      decode: CancelRunPayload.fromJson,
    ),
    (
      kind: AppMessageOps.retryRun,
      json: {'run_id': _a},
      decode: RetryRunPayload.fromJson,
    ),
    (
      kind: AppMessageOps.retriggerMessage,
      json: {'message_id': _a},
      decode: RetriggerMessagePayload.fromJson,
    ),
    (
      kind: AgentOps.createInteraction,
      json: {
        'component_id': _a,
        'message_id': _b,
        'custom_id': 'approve',
        'values': {
          'choice': ['yes'],
        },
      },
      decode: InteractionPayload.fromJson,
    ),
    (
      kind: AgentOps.invokeCommand,
      json: {
        'channel_id': _a,
        'command_id': _b,
        'thread_id': _a,
        'options': [
          {'name': 'branch', 'value': 'main'},
        ],
      },
      decode: InvokeCommandPayload.fromJson,
    ),
    (
      kind: AgentOps.bindAgentSession,
      json: {
        'external_session_ref': 'session-7',
        'expected_current_session_id': _a,
      },
      decode: BindAgentSessionPayload.fromJson,
    ),
    (
      kind: WakeOps.cancelRunWake,
      json: {'wake_id': _a},
      decode: CancelRunWakePayload.fromJson,
    ),
    (
      kind: WakeOps.setChannelAutonomousRuns,
      json: {'channel_id': _a, 'allow_autonomous_runs': true},
      decode: AutonomousRunsPayload.fromJson,
    ),
    (
      kind: ThreadOps.createThread,
      json: {
        'channel_id': _a,
        'title': 'Plan',
        'content_md': 'First',
        'tag_ids': [_b],
        'clear_draft': true,
        'attachment_keys': ['k1'],
        'attachment_preview': [
          {'name': 'plan.txt'},
        ],
      },
      decode: CreateThreadPayload.fromJson,
    ),
    (
      kind: ThreadOps.createThread,
      json: {'channel_id': _a, 'parent_message_id': _b},
      decode: CreateThreadPayload.fromJson,
    ),
    (
      kind: ThreadOps.putChannelDraft,
      json: {'channel_id': _a, 'content_md': 'Draft', 'base_version': 3},
      decode: ChannelDraftPayload.fromJson,
    ),
    (
      kind: ThreadOps.deleteChannelDraft,
      json: {'channel_id': _a},
      decode: DeleteChannelDraftPayload.fromJson,
    ),
  ];

  for (final o in old) {
    test('${o.kind} ${o.json.keys.join(', ')}: an old payload decodes and '
        'writes back unchanged', () {
      final payload = o.decode(o.json);
      expect(payload.kind, o.kind);
      expect(payload.toJson(), o.json);
      expect(payload.request().payload, o.json);
    });
  }

  test('the writers build the old payloads', () {
    expect(
      ThreadOps.postRequest(
        forum: ChannelId.parse(_a),
        title: 'Plan',
        contentMd: 'First',
        clearDraft: true,
      ).payload,
      {
        'channel_id': _a,
        'title': 'Plan',
        'content_md': 'First',
        'tag_ids': <String>[],
        'clear_draft': true,
      },
    );
    expect(
      ThreadOps.channelDraftRequest(
        forum: ChannelId.parse(_a),
        contentMd: '',
      ).payload,
      {'channel_id': _a, 'content_md': ''},
    );
    expect(
      ThreadOps.deleteChannelDraftRequest(ChannelId.parse(_a)).kind,
      ThreadOps.deleteChannelDraft,
    );
    expect(const ThreadDonePayload(reopen: true).toJson(), isEmpty);
    expect(const ResetAgentSessionPayload().toJson(), isEmpty);
  });

  test('a payload without a required member fails as a StateError', () {
    expect(
      () => RetryRunPayload.fromJson(const {}),
      throwsA(
        isA<StateError>().having(
          (e) => e.message,
          'message',
          contains('run_id'),
        ),
      ),
    );
    expect(
      () => const QuietHoursRuleIdPayload(null).requireRuleId(),
      throwsStateError,
    );
  });
}
