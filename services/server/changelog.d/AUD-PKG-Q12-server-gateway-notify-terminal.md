### Added

- `agent.max_consumers` (default 16) limits the consumer names of an agent: a new name beyond it
  is refused with reason `consumer_limit_reached` (close 4018 or 403); consumer cursors not written
  for `sync.event_retention` whose next event has left the event log are deleted, a cursor still
  inside the log stays. Upgrade note: an agent that already has that many consumer names gets
  4018 or `403 forbidden` with the reason `consumer_limit_reached` for a new name until rows
  are cleaned up; raise `agent.max_consumers` to admit more.
- Gateway metrics for the dispatch duration, connections per phase, the outbound queue, sessions,
  agent consumers and the live box, with a new row in the dashboard `delivery-sync`.
- Push handoff histogram `bothy.push.handoff.duration` and the ticket alerts
  `BothyPushHandoffSlow`, `BothyPushHintsExpired` and `BothyPushNoProvider`.
- Failed terminal relay callbacks are logged with session and callback and counted in
  `bothy.terminal.relay.callback_failures`; failed session state changes are retried, and an
  activation that never succeeds closes the connections instead of letting the sweep end a session
  in use.
- New keys `terminal.relay_ping_interval` (30s) and `terminal.relay_pong_timeout` (20s): the relay
  detects vanished devices and host connections by WebSocket pings, so a session goes to `detached`
  instead of staying `active` until the idle limit.

### Changed

- Agent consumers are woken only for events their agent can see.
- The live-box coalescer no longer walks the state of every connection under the hub lock on a
  focus change, a detach or a run end.
- The span `gateway.connect` covers only the connection setup; every op and every catch-up or
  agent consumer page read (`gateway.catchup`) is traced as its own span linked to it.
- api nodes write only changed rows of `gateway_presence` plus one liveness row per node in the new
  table `gateway_presence_nodes` (migration). During a rolling update a desktop on a new node can
  count as offline for hints until the last old node stopped for 30 flush intervals.
- A push that meets an APNs or FCM pause after a configuration error is retried at the end of the
  pause instead of being dropped; the APNs pause is `push.apns.config_error_pause` (default 5m)
  instead of the JWT interval.
- Provider sends of push run on their own queue `push` (`jobs.queue.push.max_workers`, default
  16); `push.max_concurrent_requests` defaults to 16.
- An api process refuses to start when the terminal module is wired incompletely, instead of
  running with silent substitutes.

### Fixed

- Byte counts of a terminal session are no longer lost when the transaction that ends the session
  rolls back or is retried.
- With several api nodes, the log tail no longer waits on database transactions of the terminal
  relay.
