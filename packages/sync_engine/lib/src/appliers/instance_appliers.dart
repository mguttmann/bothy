// SPDX-License-Identifier: Apache-2.0

/// Applier of `instance.updated`: the payload names only the changed keys, so the instance
/// information is loaded again through `getInstance` after the commit; the read is stored with
/// the page (#1502).
library;

import 'package:local_store/local_store.dart';

import '../dispatcher.dart';
import '../follow_ups.dart';

/// The appliers of this group by event type.
final Map<String, Applier> instanceAppliers = {
  'instance.updated': (c) => recordFollowUp(
    c.db,
    c.after,
    PendingRead(kind: FollowUpKind.instance, seq: c.event.seq ?? 0),
  ),
};
