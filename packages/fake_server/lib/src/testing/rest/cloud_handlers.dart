// SPDX-License-Identifier: Apache-2.0

/// Handlers of the cloud agents for the apps (docs/spec/28-cloud-agents.md 16, 17; CA-19,
/// CA-20) over the [FakeCloud] of the world, and `listApps` with the reporting apps alone.
///
/// A small model of the server: every operation is for owners only (`403 forbidden` with
/// `reason` `owner_only` otherwise), lists are newest first and page with an offset as cursor,
/// a direct message, a deleted channel and their threads have no switch (`404`) and are not in
/// the list, a reason with control characters or an access key is `400 validation_failed`, and
/// the settings check `If-Match` (`412 version_conflict`), and an answer about a message the
/// session does not wait for is `409 conflict`. An ended session is marked as done only in the state
/// the owner saw, account tasks need a step-up, and a code only goes to a task with a link. With `offered` false every operation
/// is an unknown path, as on a server before stage CA. `submitCloudReport`, `getRunCloudPlace`
/// and `checkCloudRun` are not served: no app calls them.
library;

import '../action_catalog.dart';
import '../rest_fake.dart';
import '../world.dart';
import 'admin_handlers.dart' show requireCatalogStepUp;

/// The page size of the lists without a `limit` (`api.page_size_default`).
const int _pageSize = 50;

/// What the server refuses in a reason: control characters and the form of an access key. The
/// server knows more forms; the examples of the tests are enough here.
final RegExp _refusedText = RegExp(
  r'[\x00-\x1f\x7f]|\bbothy_(agt|app|pat)_[A-Za-z0-9]{16}',
);

/// Registers the cloud handlers on [rest], with the step-up of [catalog].
void registerCloudHandlers(RestFake rest, ActionCatalog catalog) {
  final world = rest.world;
  final cloud = world.cloud;

  void owner(FakeRequest r) {
    if (!cloud.offered) throw const FakeUnknownRoute();
    if (!r.person.isOwner) {
      throw const FakeProblem(403, 'forbidden', reason: 'owner_only');
    }
  }

  bool sameTime(Object? a, Object? b) =>
      DateTime.parse('$a').isAtSameMomentAs(DateTime.parse('$b'));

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
  /// It comes before the check of the owner, as on the server (R-AZ-01).
  ({String key, String id, FakeChannel channel}) target(FakeRequest r) {
    if (!cloud.offered) throw const FakeUnknownRoute();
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
    final (:key, :id, :channel) = target(r);
    owner(r);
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
    final (:key, :id, channel: _) = target(r);
    owner(r);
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

  bool open(JsonMap session) =>
      const {'queued', 'running'}.contains(session['run_state']);

  /// Whether the ended [session] is still in the state since [stateSince]; then it is marked.
  bool dismiss(JsonMap session, Object? stateSince) {
    if (open(session) || !sameTime(session['state_since'], stateSince)) {
      return false;
    }
    session
      ..['dismissed_at'] ??= world.stamp()
      ..['actor'] = 'nobody';
    return true;
  }

  /// Starts a task of [kind] about the account the path names, or a new one.
  FakeResponse startTask(FakeRequest r, String kind) {
    owner(r);
    requireCatalogStepUp(r, rest.contract, catalog);
    final account = r.pathParams['account_id'];
    if (account != null && !cloud.accounts.containsKey(account)) {
      throw const FakeProblem(404, 'not_found');
    }
    final task = cloud.addTask(
      kind,
      accountId: account,
      label: account == null ? r.json['label'] as String? : null,
    );
    return FakeResponse(201, {...task});
  }

  rest
    ..handle('dismissCloudSession', (r) {
      final session = wished(r);
      if (!dismiss(session, r.json['state_since'])) {
        throw FakeProblem(
          409,
          'conflict',
          reason: open(session) ? 'session_open' : 'state_changed',
        );
      }
      return FakeResponse(200, {...session});
    })
    ..handle('dismissCloudSessions', (r) {
      owner(r);
      return FakeResponse(200, {
        'items': [
          for (final seen in (r.json['sessions']! as List).cast<JsonMap>())
            if (cloud.sessions[seen['id']] case final session?)
              if (dismiss(session, seen['state_since'])) session,
        ],
      });
    })
    ..handle('listCloudAccountTasks', (r) {
      owner(r);
      return FakeResponse(200, {
        'items': cloud.accountTasks.values.toList().reversed.toList(),
      });
    })
    ..handle('activateCloudAccount', (r) => startTask(r, 'activate'))
    ..handle('removeCloudAccount', (r) => startTask(r, 'remove'))
    ..handle('signInCloudAccount', (r) => startTask(r, 'sign_in'))
    ..handle('addCloudAccount', (r) => startTask(r, 'add'))
    ..handle('answerCloudAccountTask', (r) {
      owner(r);
      requireCatalogStepUp(r, rest.contract, catalog);
      final task =
          cloud.accountTasks[r.param('account_task_id')] ??
          (throw const FakeProblem(404, 'not_found'));
      final until = task['link_expires_at'] as String?;
      if (task['state'] != 'link' ||
          (until != null && !DateTime.parse(until).isAfter(world.now()))) {
        throw const FakeProblem(409, 'conflict', reason: 'no_link');
      }
      if (task['answer_ready'] == true) {
        throw const FakeProblem(409, 'conflict', reason: 'answer_given');
      }
      cloud.answers[task['id']! as String] = r.json['answer']! as String;
      task['answer_ready'] = true;
      return FakeResponse(200, {...task});
    })
    ..handle('listCloudServices', (r) {
      owner(r);
      return FakeResponse(200, {'items': cloud.serviceStates.values.toList()});
    })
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
      final wanted = r.query('open');
      final actor = r.query('actor');
      final thread = r.query('thread_id');
      return FakeResponse(
        200,
        page(r, [
          for (final s in cloud.sessions.values.toList().reversed)
            if ((wanted == null || wanted == '${open(s)}') &&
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
      if (open(session)) {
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
      final subject = r.query('subject_id');
      return FakeResponse(
        200,
        page(r, [
          for (final e in cloud.log.reversed)
            if (subject == null || subject == e['subject_id']) e,
        ]),
      );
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
