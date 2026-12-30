// SPDX-License-Identifier: Apache-2.0

// Desktop integration tests in one app build (docs/decisions.d/AUD-client-misc-01.md, ruling
// AUD-CM01/2): `make apps-platform` builds the app once for every `flutter test` call, so this
// entry runs the files below in one build on macOS and on Windows, as
// `phone_suite_test.dart` does for the phone tests. A file that works on the system itself, such
// as its clipboard, accessibility tree or notifications, keeps a line and a process of its own
// (docs/decisions.d/CI-APPS-SPLIT.md, ruling CI-APPS-SPLIT/2). Each file also runs alone. A new desktop
// integration test gets its group here or a line of its own in `platform-tests.json`;
// `tools/ci/tests/test_integration_tests_run.py` fails for a file that no command reaches.

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

import 'admin_step_up_test.dart' as admin_step_up;
import 'agent_typing_test.dart' as agent_typing;
import 'autonomous_runs_test.dart' as autonomous_runs;
import 'card_test.dart' as card;
import 'command_test.dart' as command;
import 'devices_test.dart' as devices;
import 'edit_agent_test.dart' as edit_agent;
import 'export_test.dart' as channel_export;
import 'forum_test.dart' as forum;
import 'grant_preview_test.dart' as grant_preview;
import 'guided_flow_test.dart' as guided_flow;
import 'host_admin_test.dart' as host_admin;
import 'interaction_rules_test.dart' as interaction_rules;
import 'keyboard_walkthrough_test.dart' as keyboard_walkthrough;
import 'login_pending_confirm_test.dart' as login_pending_confirm;
import 'logout_wipes_test.dart' as logout_wipes;
import 'new_agent_test.dart' as new_agent;
import 'new_chat_two_devices_test.dart' as new_chat_two_devices;
import 'notification_level_test.dart' as notification_level;
import 'pairing_test.dart' as pairing;
import 'pending_rejected_expired_test.dart' as pending_rejected_expired;
import 'removal_test.dart' as removal;
import 'run_followup_test.dart' as run_followup;
import 'run_graph_test.dart' as run_graph;
import 'scenarios_test.dart' as scenarios;
import 'search_test.dart' as search;
import 'settings_sync_test.dart' as settings_sync;
import 'sidebar_keyboard_test.dart' as sidebar_keyboard;
import 'sidebar_sync_test.dart' as sidebar_sync;
import 'sidebar_threads_test.dart' as sidebar_threads;
import 'switcher_mentions_running_test.dart' as switcher_mentions_running;
import 'upload_outbox_test.dart' as upload_outbox;
import 'voice_test.dart' as voice;

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  group('interaction rules', interaction_rules.main);
  group('removal', removal.main);
  group('uploads in the outbox', upload_outbox.main);
  group('voice message', voice.main);
  group('card', card.main);
  group('command', command.main);
  group('run with a follow-up', run_followup.main);
  group('agent typing', agent_typing.main);
  group('guided flow', guided_flow.main);
  group('host administration', host_admin.main);
  group('new agent', new_agent.main);
  group('edit agent', edit_agent.main);
  group('admin step-up', admin_step_up.main);
  group('autonomous runs', autonomous_runs.main);
  group('devices', devices.main);
  group('export', channel_export.main);
  group('forum', forum.main);
  group('grant preview', grant_preview.main);
  group('keyboard walkthrough', keyboard_walkthrough.main);
  group('login with a pending device', login_pending_confirm.main);
  group('logout', logout_wipes.main);
  group('new chat on two devices', new_chat_two_devices.main);
  group('notification level', notification_level.main);
  group('pairing', pairing.main);
  group('rejected and expired device', pending_rejected_expired.main);
  group('run graph', run_graph.main);
  group('scenarios', scenarios.main);
  group('search', search.main);
  group('settings sync', settings_sync.main);
  group('sidebar keyboard', sidebar_keyboard.main);
  group('sidebar sync', sidebar_sync.main);
  group('sidebar threads', sidebar_threads.main);
  group('switcher, mentions and running', switcher_mentions_running.main);
}
