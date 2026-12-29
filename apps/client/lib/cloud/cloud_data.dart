// SPDX-License-Identifier: Apache-2.0

/// The data that the overview of the area Cloud and the display in the menu bar share
/// (docs/spec/28-cloud-agents.md 18.2, 18.9), read together.
library;

import 'package:api_client/api_client.dart';

import 'cloud_api.dart';
import 'cloud_facts.dart';

/// The settings, the accounts, every open session, and [all] with the ones that need the owner
/// and the newest ones, for [cloudNeeds].
typedef CloudData = ({
  CloudSettings settings,
  List<CloudAccountInfo> accounts,
  List<CloudSession> open,
  List<CloudSession> all,
});

/// Reads the data from [port].
Future<CloudData> loadCloudData(CloudPort port) async {
  final settings = port.settings();
  final accounts = port.accounts();
  final open = _open(port);
  final needy = port.sessions(actor: CloudActor.owner);
  final newest = port.sessions();
  // Together, so the first failure is the one the page names and none stays unhandled.
  await Future.wait<void>([settings, accounts, open, needy, newest]);
  return (
    settings: await settings,
    accounts: await accounts,
    open: await open,
    all: [...await open, ...(await needy).items, ...(await newest).items],
  );
}

/// All pages: the open sessions are bounded by the limits of the service.
Future<List<CloudSession>> _open(CloudPort port) async {
  final out = <CloudSession>[];
  String? cursor;
  do {
    final page = await port.sessions(cursor: cursor, open: true);
    out.addAll(page.items);
    cursor = page.next;
  } while (cursor != null);
  return out;
}
