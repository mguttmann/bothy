// SPDX-License-Identifier: Apache-2.0

/// The data that the overview of the area Cloud and the display in the menu bar share
/// (docs/spec/28-cloud-agents.md 21.2, 21.9), read together.
library;

import 'package:api_client/api_client.dart';

import 'cloud_api.dart';
import 'cloud_facts.dart';

/// The settings, the accounts, every open session, [all] with the ones that need the owner and
/// the newest ones, and the services with their alerts, for [cloudNeeds].
typedef CloudData = ({
  CloudSettings settings,
  List<CloudAccountInfo> accounts,
  List<CloudSession> open,
  List<CloudSession> all,
  List<CloudServiceState> services,
});

/// Reads the data from [port].
Future<CloudData> loadCloudData(CloudPort port) async {
  final settings = port.settings();
  final accounts = port.accounts();
  final open = cloudAllPages((c) => port.sessions(cursor: c, open: true));
  // All of them too: a need behind the first page would stay unseen.
  final needy = cloudAllPages(
    (c) => port.sessions(cursor: c, actor: CloudActor.owner),
  );
  final newest = port.sessions();
  final services = port.serviceStates();
  // Together, so the first failure is the one the page names and none stays unhandled.
  await Future.wait<void>([settings, accounts, open, needy, newest, services]);
  return (
    settings: await settings,
    accounts: await accounts,
    open: await open,
    all: [...await open, ...await needy, ...(await newest).items],
    services: await services,
  );
}
