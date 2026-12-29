// SPDX-License-Identifier: Apache-2.0

/// Handlers of the cloud agents for the apps (docs/spec/28-cloud-agents.md 16, 17; CA-19,
/// CA-20) over the [FakeCloud] of the world, and `listApps` with the reporting apps alone.
///
/// A small model of the server: every operation is for owners only (`403 forbidden` with
/// `reason` `owner_only` otherwise), lists are newest first and page with an offset as cursor,
/// a direct message, a deleted channel and their threads have no switch (`404`) and are not in
/// the list, a reason with control characters or an access key is `400 validation_failed`, and
/// the settings check `If-Match` (`412 version_conflict`), and an answer about a message the
/// session does not wait for is `409 conflict`. With `offered` false every operation
/// is an unknown path, as on a server before stage CA. `submitCloudReport`, `getRunCloudPlace`
/// and `checkCloudRun` are not served: no app calls them.
library;

import '../rest_fake.dart';
import '../world.dart';

/// The page size of the lists without a `limit` (`api.page_size_default`).
const int _pageSize = 50;

/// What the server refuses in a reason: control characters and the form of an access key. The
/// server knows more forms; the examples of the tests are enough here.
final RegExp _refusedText = RegExp(
  r'[\x00-\x1f\x7f]|\bbothy_(agt|app|pat)_[A-Za-z0-9]{16}',
);

/// Registers the cloud handlers on [rest].
void registerCloudHandlers(RestFake rest) {
  final world = rest.world;
  final cloud = world.cloud;

  void owner(FakeRequest r) {
    if (!cloud.offered) throw const FakeUnknownRoute();
    if (!r.person.isOwner) {
      throw const FakeProblem(403, 'forbidden', reason: 'owner_only');
    }
  }

  JsonMap page(FakeRequest r, List<JsonMap> all) {
    final from = int.parse(r.query('cursor') ?? '0');
    final to = from + int.parse(r.query('limit') ?? '$_pageSize');
    return {
      'items': all.skip(from).take(to - from).toList(),
      if (to < all.length) 'next_cursor': '$to',
    };
  }

  /// Whether [channelId], or [threadId] in it, exists and is not deleted.
  bool live(String? channelId, String? threadId) =>
      channelId != null &&
      world.listsChannel(channelId) &&
      (threadId == null || world.threads[threadId]?['deleted_at'] == null);

  /// The channel of the switch [r] names, and its thread, or `404`.
  ({String key, String id, FakeChannel channel}) target(FakeRequest r) {
    final thread = r.pathParams['thread_id'];
    final channelId =
        r.pathParams['channel_id'] ??
        world.threads[thread]?['channel_id'] as String?;
    final channel = world.channels[channelId];
    if (channel == null ||
        channel.json['kind'] == 'dm' ||
        !live(channelId, thread)) {
      throw const FakeProblem(404, 'not_found');
    }
    return thread == null
        ? (key: 'channel_id', id: channel.id, channel: channel)
        : (key: 'thread_id', id: thread, channel: channel);
  }

  FakeResponse place(FakeRequest r) {
    owner(r);
    final (:key, :id, :channel) = target(r);
    final own = cloud.places[id];
    final above = cloud.places[channel.id];
    return FakeResponse(200, {
      key: id,
      'place': own?['place'] ?? 'inherit',
      'reason': ?own?['reason'],
      'effective': (own ?? above)?['place'] ?? cloud.settings['default_place'],
      'source': own != null
          ? key.replaceFirst('_id', '')
          : above != null
          ? 'channel'
          : 'default',
      'updated_at': ?own?['updated_at'],
    });
  }

  FakeResponse setPlace(FakeRequest r) {
    owner(r);
    final (:key, :id, channel: _) = target(r);
    if (r.json['place'] == 'inherit') {
      cloud.places.remove(id);
    } else {
      if (_refusedText.hasMatch(r.json['reason'] as String? ?? '')) {
        throw const FakeProblem(
          400,
          'validation_failed',
          errors: [
            {'pointer': '/reason', 'code': 'invalid'},
          ],
        );
      }
      cloud.places[id] = {
        key: id,
        'place': r.json['place'],
        'reason': ?r.json['reason'],
        'updated_at': world.stamp(),
      };
    }
    return place(r);
  }

  /// The session of a wish of the owner.
  JsonMap wished(FakeRequest r) {
    owner(r);
    return cloud.sessions[r.param('cloud_session_id')] ??
        (throw const FakeProblem(404, 'not_found'));
  }

  rest
    ..handle('getCloudSettings', (r) {
      owner(r);
      return FakeResponse(200, {...cloud.settings});
    })
    ..handle('putCloudSettings', (r) {
      owner(r);
      final version = cloud.settings['version']! as int;
      if (r.headers['if-match'] != '"$version"') {
        throw const FakeProblem(412, 'version_conflict');
      }
      cloud.settings
        ..clear()
        ..addAll({
          'max_sessions_per_account': 15,
          ...r.json,
          'version': version + 1,
          'updated_at': world.stamp(),
        });
      return FakeResponse(200, {...cloud.settings});
    })
    ..handle('listCloudAccounts', (r) {
      owner(r);
      return FakeResponse(200, {'items': cloud.accounts.values.toList()});
    })
    ..handle('setCloudAccountPause', (r) {
      owner(r);
      final account =
          cloud.accounts[r.param('account_id')] ??
          (throw const FakeProblem(404, 'not_found'));
      account['paused'] = r.json['paused'];
      return FakeResponse(200, {...account});
    })
    ..handle('listCloudAccountUsage', (r) {
      owner(r);
      final id = r.param('account_id');
      if (!cloud.accounts.containsKey(id)) {
        throw const FakeProblem(404, 'not_found');
      }
      return FakeResponse(200, {'items': cloud.usage[id] ?? <Object?>[]});
    })
    ..handle('listCloudSessions', (r) {
      owner(r);
      final open = r.query('open');
      final actor = r.query('actor');
      final thread = r.query('thread_id');
      return FakeResponse(
        200,
        page(r, [
          for (final s in cloud.sessions.values.toList().reversed)
            if ((open == null ||
                    open ==
                        '${const {'queued', 'running'}.contains(s['run_state'])}') &&
                (actor == null || actor == s['actor']) &&
                (thread == null || thread == s['thread_id']))
              s,
        ]),
      );
    })
    ..handle('getCloudSession', (r) {
      owner(r);
      return FakeResponse(
        200,
        cloud.sessions[r.param('cloud_session_id')] ??
            (throw const FakeProblem(404, 'not_found')),
      );
    })
    ..handle('stopCloudSession', (r) {
      final session = wished(r);
      if (const {'queued', 'running'}.contains(session['run_state'])) {
        session['stop_requested_at'] = world.stamp();
      }
      return FakeResponse(200, {...session});
    })
    ..handle('answerCloudSession', (r) {
      final session = wished(r);
      if (session['state'] != 'message_unclear' ||
          session['unclear_message_id'] != r.json['message_id']) {
        throw const FakeProblem(409, 'conflict', reason: 'message_not_unclear');
      }
      session['send_again'] = r.json['send_again'];
      return FakeResponse(200, {...session});
    })
    ..handle('listCloudLog', (r) {
      owner(r);
      return FakeResponse(200, page(r, cloud.log.reversed.toList()));
    })
    ..handle('listCloudPlaces', (r) {
      owner(r);
      return FakeResponse(200, {
        'default_place': cloud.settings['default_place'],
        ...page(r, [
          for (final p in cloud.places.values)
            if (live(
              (p['channel_id'] ?? world.threads[p['thread_id']]?['channel_id'])
                  as String?,
              p['thread_id'] as String?,
            ))
              p,
        ]),
      });
    })
    ..handle('getChannelCloudPlace', place)
    ..handle('getThreadCloudPlace', place)
    ..handle('setChannelCloudPlace', setPlace)
    ..handle('setThreadCloudPlace', setPlace)
    ..handle('listApps', (r) {
      if (!r.person.isOwner) {
        throw const FakeProblem(403, 'forbidden', reason: 'owner_only');
      }
      return FakeResponse(200, {'items': cloud.services.values.toList()});
    });
}
