// SPDX-License-Identifier: Apache-2.0

/// Applier of `run.state_changed` (04 11.3 item 1): the run summary by version feeds the sidebar
/// and "Running now". The `trigger_state` of the triggering message comes with its own
/// `message.updated` (brief M4-14 Design note 2d); `run.updated` is ephemeral and goes to the
/// run store hook. `agent_session.changed` (09 9) writes no table: the session column reads the
/// sessions through REST again, so the applier announces the thread on
/// `CatchUp.agentSessionChanges` after the commit of the page (issue 775).
library;

import 'package:domain/domain.dart';

import '../dispatcher.dart';
import '../wire.dart';

/// The appliers of this group by event type.
final Map<String, Applier> runSummaryAppliers = {
  'run.state_changed': (c) =>
      c.db.runsDao.upsertIfNewer(runFromJson(obj(c.payload, 'run'))),
  'agent_session.changed': (c) async {
    final thread = ThreadId.parse(str(c.payload, 'thread_id'));
    c.after.steps.add(() {
      if (!c.sync.agentSessionChanges.isClosed) {
        c.sync.agentSessionChanges.add(thread);
      }
    });
  },
};
