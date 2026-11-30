// SPDX-License-Identifier: Apache-2.0

/// The outbox executors of the agent interface (brief M4-21 Scope; 04 13.2; 15 7.5; 09 10, 11):
/// the use of a component, the invocation of a registered command and the session actions of
/// `/new` and `/resume`. `cancelRun`, `setThreadTitle` and `closeThread` are those of M4-20
/// (`AppMessageOps`).
library;

import 'package:api_client/api_client.dart';
import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import 'op_payload.dart';

/// The operations of the agent interface and their payloads.
///
/// | Kind | Payload | Thread | Lane |
/// |---|---|---|---|
/// | `createInteraction` | `component_id`, `message_id`, `custom_id`, `values` | yes | thread |
/// | `invokeCommand` | `channel_id`, `command_id`, `thread_id`, `options` | yes | `command:<channel_id>` |
/// | `resetAgentSession` | empty | yes | thread |
/// | `bindAgentSession` | `external_session_ref`, optional `expected_current_session_id` | yes | thread |
///
/// The entry's ID is the `client_interaction_id` of an interaction (idempotent per person and
/// ID, 09 11.4) and the `Idempotency-Key` of the other writes, so a retry never runs a command
/// or resets a session twice (04 5).
///
/// Example: `AgentOps.register(executors, api);`
abstract final class AgentOps {
  /// `POST /components/{component_id}/interactions`.
  static const String createInteraction = 'createInteraction';

  /// `POST /channels/{channel_id}/commands/{command_id}/invoke`.
  static const String invokeCommand = 'invokeCommand';

  /// `POST /threads/{thread_id}/agent-sessions/reset`.
  static const String resetAgentSession = 'resetAgentSession';

  /// `POST /threads/{thread_id}/agent-sessions/bind`.
  static const String bindAgentSession = 'bindAgentSession';

  /// Registers the executors on [registry]; they call [api].
  static void register(OutboxExecutors registry, ApiClient api) {
    final interactions = api.getInteractionsApi();
    final commands = api.getCommandsApi();
    final threads = api.getThreadsApi();
    registry
      ..register(createInteraction, (e, ctx) async {
        final p = InteractionPayload.fromJson(decodePayload(e.payload));
        final response = await interactions.createInteraction(
          componentId: p.componentId,
          interactionCreate: api.serializers.deserializeWith(
            InteractionCreate.serializer,
            {'client_interaction_id': ctx.idempotencyKey, 'values': p.values},
          )!,
        );
        return OutboxResponse(status: response.statusCode, body: response.data);
      })
      ..register(invokeCommand, (e, ctx) async {
        final p = InvokeCommandPayload.fromJson(decodePayload(e.payload));
        final response = await commands.invokeCommand(
          channelId: p.channelId,
          commandId: p.commandId,
          commandInvoke: api.serializers.deserializeWith(
            CommandInvoke.serializer,
            {
              'thread_id': ?p.threadId,
              'options': [for (final o in p.options) o.toJson()],
            },
          )!,
          extra: ctx.extra,
        );
        return OutboxResponse(status: response.statusCode, body: response.data);
      }, lane: (e) => 'command:${lanePart(e, InvokeCommandPayload._channelOf)}')
      ..register(resetAgentSession, (e, ctx) async {
        final response = await threads.resetAgentSession(
          threadId: entryThread(e),
          extra: ctx.extra,
        );
        return OutboxResponse(status: response.statusCode, body: response.data);
      })
      ..register(bindAgentSession, (e, ctx) async {
        final p = BindAgentSessionPayload.fromJson(decodePayload(e.payload));
        final response = await threads.bindAgentSession(
          threadId: entryThread(e),
          agentSessionBind: AgentSessionBind(
            (b) => b
              ..externalSessionRef = p.externalSessionRef
              ..expectedCurrentSessionId = p.expectedCurrentSessionId,
          ),
          extra: ctx.extra,
        );
        return OutboxResponse(status: response.statusCode, body: response.data);
      });
  }

  /// Puts one interaction with [component] of [message] in [thread] into the outbox of
  /// [engine]; [values] is the `InteractionCreate.values` object (09 11.1).
  static Future<OutboxEntry> enqueueInteraction(
    SyncEngine engine, {
    required ThreadId thread,
    required MessageId message,
    required MessageComponent component,
    required Map<String, Object?> values,
  }) => engine.outbox.enqueue(
    InteractionPayload(
      componentId: component.id.value,
      messageId: message.value,
      customId: component.customId,
      values: values,
    ).request(thread: thread),
  );

  /// Puts the invocation of [command] in [channel] from [thread] with the option values
  /// [options] (name to value, in the command's order) into the outbox of [engine].
  ///
  /// The entry belongs to [thread], so a refusal (for example `409 run_active` or
  /// `403 agent_invocation_denied`) shows in that thread's history as a failed write with
  /// "Send again" and "Discard"; its lane stays `command:<channel_id>`.
  static Future<OutboxEntry> enqueueCommand(
    SyncEngine engine, {
    required ChannelId channel,
    required CommandId command,
    required ThreadId thread,
    List<({String name, String value})> options = const [],
  }) => engine.outbox.enqueue(
    InvokeCommandPayload(
      channelId: channel.value,
      commandId: command.value,
      threadId: thread.value,
      options: [for (final o in options) CommandOptionValue(o.name, o.value)],
    ).request(thread: thread),
  );

  /// Puts `/new` of [thread] into the outbox of [engine] (`agent_session.reset`).
  static Future<OutboxEntry> enqueueReset(SyncEngine engine, ThreadId thread) =>
      engine.outbox.enqueue(
        const ResetAgentSessionPayload().request(thread: thread),
      );

  /// Puts `/resume` of [thread] with [externalSessionRef] into the outbox of [engine]
  /// (`agent_session.bind`); [expectedCurrent] guards against a session changed meanwhile.
  static Future<OutboxEntry> enqueueBind(
    SyncEngine engine,
    ThreadId thread, {
    required String externalSessionRef,
    String? expectedCurrent,
  }) => engine.outbox.enqueue(
    BindAgentSessionPayload(
      externalSessionRef,
      expectedCurrentSessionId: expectedCurrent,
    ).request(thread: thread),
  );
}

/// The payload of `createInteraction`: the [componentId] used, its [messageId] and
/// [customId], and the `InteractionCreate.values` object [values] (09 11.1).
final class InteractionPayload extends OpPayload {
  /// Creates the payload.
  const InteractionPayload({
    required this.componentId,
    required this.messageId,
    required this.customId,
    required this.values,
  });

  /// Reads the stored payload [json]; absent `values` are empty.
  factory InteractionPayload.fromJson(Map<String, Object?> json) =>
      InteractionPayload(
        componentId: member<String>(json, 'component_id'),
        messageId: member<String>(json, 'message_id'),
        customId: optionalMember<String>(json, 'custom_id'),
        values:
            optionalMember<Map<Object?, Object?>>(
              json,
              'values',
            )?.cast<String, Object?>() ??
            const {},
      );

  /// The component.
  final String componentId;

  /// The message of the component.
  final String messageId;

  /// The `custom_id` of the component, shown as pending meanwhile.
  final String? customId;

  /// The values.
  final Map<String, Object?> values;

  @override
  String get kind => AgentOps.createInteraction;

  @override
  Map<String, Object?> toJson() => {
    'component_id': componentId,
    'message_id': messageId,
    'custom_id': customId,
    'values': values,
  };
}

/// One option value of a command invocation.
final class CommandOptionValue {
  /// Creates the value [value] of the option [name].
  const CommandOptionValue(this.name, this.value);

  /// Reads the stored option [json].
  factory CommandOptionValue.fromJson(Map<String, Object?> json) =>
      CommandOptionValue(
        member<String>(json, 'name'),
        member<String>(json, 'value'),
      );

  /// The option.
  final String name;

  /// Its value.
  final String value;

  /// The stored option.
  Map<String, Object?> toJson() => {'name': name, 'value': value};
}

/// The payload of `invokeCommand`: the [commandId] of [channelId], invoked from [threadId]
/// with the option values [options] in the command's order.
final class InvokeCommandPayload extends OpPayload {
  /// Creates the payload.
  const InvokeCommandPayload({
    required this.channelId,
    required this.commandId,
    this.threadId,
    this.options = const [],
  });

  /// Reads the stored payload [json]; absent options are none.
  factory InvokeCommandPayload.fromJson(Map<String, Object?> json) =>
      InvokeCommandPayload(
        channelId: _channelOf(json),
        commandId: member<String>(json, 'command_id'),
        threadId: optionalMember<String>(json, 'thread_id'),
        options: [
          for (final o
              in optionalMember<List<Object?>>(json, 'options') ??
                  const <Object?>[])
            CommandOptionValue.fromJson((o! as Map).cast<String, Object?>()),
        ],
      );

  static String _channelOf(Map<String, Object?> json) =>
      member<String>(json, 'channel_id');

  /// The channel of the command.
  final String channelId;

  /// The command.
  final String commandId;

  /// The thread it is invoked from, or null.
  final String? threadId;

  /// The option values.
  final List<CommandOptionValue> options;

  @override
  String get kind => AgentOps.invokeCommand;

  @override
  Map<String, Object?> toJson() => {
    'channel_id': channelId,
    'command_id': commandId,
    'thread_id': ?threadId,
    'options': [for (final o in options) o.toJson()],
  };
}

/// The empty payload of `resetAgentSession` (`/new`).
final class ResetAgentSessionPayload extends OpPayload {
  /// Creates the payload.
  const ResetAgentSessionPayload();

  @override
  String get kind => AgentOps.resetAgentSession;

  @override
  Map<String, Object?> toJson() => {};
}

/// The payload of `bindAgentSession` (`/resume`): the [externalSessionRef] and the session
/// [expectedCurrentSessionId] that must still be current, or null.
final class BindAgentSessionPayload extends OpPayload {
  /// Creates the payload.
  const BindAgentSessionPayload(
    this.externalSessionRef, {
    this.expectedCurrentSessionId,
  });

  /// Reads the stored payload [json].
  factory BindAgentSessionPayload.fromJson(Map<String, Object?> json) =>
      BindAgentSessionPayload(
        member<String>(json, 'external_session_ref'),
        expectedCurrentSessionId: optionalMember<String>(
          json,
          'expected_current_session_id',
        ),
      );

  /// The session of the agent to continue.
  final String externalSessionRef;

  /// The session expected to be current, or null.
  final String? expectedCurrentSessionId;

  @override
  String get kind => AgentOps.bindAgentSession;

  @override
  Map<String, Object?> toJson() => {
    'external_session_ref': externalSessionRef,
    'expected_current_session_id': ?expectedCurrentSessionId,
  };
}
