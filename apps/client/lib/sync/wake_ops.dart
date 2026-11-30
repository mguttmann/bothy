// SPDX-License-Identifier: Apache-2.0

/// The outbox executors of autonomous runs (01 6.21; 04 13.2; 15 7.5; brief AR-08): the cancel
/// of a pending wake-up (`run.wake.cancel`, 07 2.14 item 5) and the channel switch
/// `allow_autonomous_runs` (`channel.autonomous_runs.set`, 07 2.14 item 1). What the server
/// answers goes into the local tables at once, before `run.wake_changed` or `channel.updated`
/// arrives (04 13.2 item 6).
library;

import 'package:api_client/api_client.dart' as wire;
import 'package:domain/domain.dart';
import 'package:local_store/local_store.dart';
import 'package:sync_engine/sync_engine.dart';

import 'op_payload.dart';

/// The operations of autonomous runs and their payloads.
///
/// | Kind | Payload | Thread | Lane |
/// |---|---|---|---|
/// | `cancelRunWake` | `wake_id` | no | `wake:<id>` |
/// | `setChannelAutonomousRuns` | `channel_id`, `allow_autonomous_runs`; `If-Match` from the expected version | no | `channel:<id>` |
///
/// The entry's ID is the `Idempotency-Key` of the cancel, so a retry cancels once (04 5).
///
/// Example: `WakeOps.register(executors, api, database);`
abstract final class WakeOps {
  /// `POST /wakes/{wake_id}/cancel`.
  static const String cancelRunWake = 'cancelRunWake';

  /// `PUT /channels/{channel_id}/autonomous-runs`.
  static const String setChannelAutonomousRuns = 'setChannelAutonomousRuns';

  /// Registers the executors on [registry]; they call [api] and store the answer in [db].
  static void register(
    OutboxExecutors registry,
    wire.ApiClient api,
    LocalDatabase db,
  ) {
    registry
      ..register(cancelRunWake, (e, ctx) async {
        final p = CancelRunWakePayload.fromJson(decodePayload(e.payload));
        final response = await api.getRunsApi().cancelRunWake(
          wakeId: p.wakeId,
          runWakeCancel: wire.RunWakeCancel(),
          extra: ctx.extra,
        );
        final data = response.data;
        if (data != null) {
          final json = api.serializers.serializeWith(
            wire.RunWake.serializer,
            data,
          );
          if (json is Map) {
            await db.runsDao.upsertWakeIfNewer(
              wakeFromJson(json.cast<String, Object?>()),
            );
          }
        }
        return OutboxResponse(status: response.statusCode, body: data);
      }, lane: (e) => 'wake:${lanePart(e, CancelRunWakePayload._wakeOf)}')
      ..register(
        setChannelAutonomousRuns,
        (e, ctx) async {
          final p = AutonomousRunsPayload.fromJson(decodePayload(e.payload));
          final response = await api.getChannelsApi().setChannelAutonomousRuns(
            channelId: p.channelId,
            ifMatch: '"${entryVersion(e)}"',
            channelAutonomousRunsSet: wire.ChannelAutonomousRunsSet(
              (b) => b..allowAutonomousRuns = p.allowed,
            ),
            extra: ctx.extra,
          );
          final data = response.data;
          if (data != null) {
            final json = api.serializers.serializeWith(
              wire.Channel.serializer,
              data,
            );
            if (json is Map) {
              final channel = channelFromJson(json.cast<String, Object?>());
              await db.structureDao.upsertChannelIfNewer(channel);
              // The `channel.updated` of the switch carries no `allow_autonomous_runs` and may
              // have stored this version first, so the answer's value is written at its version.
              final allowed = channel.allowAutonomousRuns;
              if (allowed != null) {
                await db.structureDao.putChannelAutonomousRuns(
                  channel.id,
                  channel.version,
                  allowed: allowed,
                );
              }
            }
          }
          return OutboxResponse(status: response.statusCode, body: data);
        },
        lane: (e) => 'channel:${lanePart(e, AutonomousRunsPayload._channelOf)}',
      );
  }
}

/// The payload of `cancelRunWake`: the [wakeId].
final class CancelRunWakePayload extends OpPayload {
  /// Creates the payload.
  const CancelRunWakePayload(this.wakeId);

  /// Reads the stored payload [json].
  factory CancelRunWakePayload.fromJson(Map<String, Object?> json) =>
      CancelRunWakePayload(_wakeOf(json));

  static String _wakeOf(Map<String, Object?> json) =>
      member<String>(json, 'wake_id');

  /// The wake-up.
  final String wakeId;

  @override
  String get kind => WakeOps.cancelRunWake;

  @override
  Map<String, Object?> toJson() => {'wake_id': wakeId};
}

/// The payload of `setChannelAutonomousRuns`: the [channelId] and whether agents may run on
/// alone there ([allowed]).
final class AutonomousRunsPayload extends OpPayload {
  /// Creates the payload.
  const AutonomousRunsPayload(this.channelId, {required this.allowed});

  /// Reads the stored payload [json].
  factory AutonomousRunsPayload.fromJson(Map<String, Object?> json) =>
      AutonomousRunsPayload(
        _channelOf(json),
        allowed: member<bool>(json, 'allow_autonomous_runs'),
      );

  static String _channelOf(Map<String, Object?> json) =>
      member<String>(json, 'channel_id');

  /// The channel.
  final String channelId;

  /// The new value of `allow_autonomous_runs`.
  final bool allowed;

  @override
  String get kind => WakeOps.setChannelAutonomousRuns;

  @override
  Map<String, Object?> toJson() => {
    'channel_id': channelId,
    'allow_autonomous_runs': allowed,
  };
}

/// Puts the cancel of [wake] into the outbox of [engine] (no thread: the lane of the wake-up).
Future<OutboxEntry> enqueueWakeCancel(SyncEngine engine, WakeId wake) =>
    engine.outbox.enqueue(CancelRunWakePayload(wake.value).request());

/// Puts the switch of [channel] to [allowed] into the outbox of [engine], with the stored
/// channel version as `If-Match`.
Future<OutboxEntry> enqueueAutonomousRuns(
  SyncEngine engine,
  ChannelId channel,
  ResourceVersion version, {
  required bool allowed,
}) => engine.outbox.enqueue(
  AutonomousRunsPayload(
    channel.value,
    allowed: allowed,
  ).request(expectedVersion: version),
);
