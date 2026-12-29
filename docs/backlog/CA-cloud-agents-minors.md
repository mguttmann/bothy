# Open minors of the stage CA (cloud agents)

Collected points without a fix from the reviews of `plugins/cloud-service`; the next run in the area
reads and takes them along.

- A message that is lost on its way to an idle session always needs the owner, because no turn ends
  there any more. The recordings of CA-07 may show an entry that proves it sooner.
- Whether the machine keeps running while an agent works is to be measured in CA-07.
- Every read fetches the whole transcript with a new client, and each step loads the whole copy, about
  2.7 times the size of the file in memory, in up to `cloud.workers` steps at once.
- A provider of accounts that starts clients on its own, for example to sign in, is not counted in
  `cloud.client_processes`.
- A call that went to the background without a result in the copy is no longer named once a new turn
  began, so `unreported` can miss it.
- The process ID of a client that survived its kill is dropped in `sender.py` and `reader.py`,
  although 28 section 5.2 names it to the caller.
- `outbox.py` does not notice a missing message file.
- A state folder that exists with loose rights is accepted as it is.
- The facts about the client in 28 have no source address and date, and the one minute for different
  clocks is not a named value.
- Whether a running command keeps the machine of an idle session awake is not measured. A command
  that ends with its machine keeps the turn open for `cloud.command_silence`.
- The meaning of `preventedContinuation: true` is not recorded; such a turn stays open until the
  limits of the order end it.
- A session shows the tools of the platform only from its first tool result on, and the calls of a
  subagent may not stand in its transcript at all.
- `isMeta` inside an `attachment` is not checked.
- A `transcript.jsonl` that is deleted during operation is not noticed.
- How long a session that idled for hours or days takes to show a message is not measured (ten
  minutes: 4 seconds).
- A result that is "not in this copy" may keep the `uuid` of its entry; a later full entry is then
  ignored. CA-07 looks whether that happens.
- A session that plans its own wake-up is not seen as open work, so its turn ends too early.
- A message can be left in `sending` when the operating system refuses to start the process.
- After a clock that jumped ahead is believed again, running orders have lost that much of their
  time, and the day limit has moved on.
- The reset that the limit entry of a transcript names in its text is not read; the time comes from
  the account interface only.
- Whether `limit_entry` meets the real entry, and whether a session goes on by itself after a reset, is
  to be recorded in CA-07.
- A `choose` of the account interface that hangs holds up the placing of all orders; the interface
  asks its implementer for a limit.
- A stop that arrives while a sending is already under way does not take that message back.
- When the service dies in the moment it hands over the stop message, the stop is in doubt and not
  repeated (6.2). The session then learns of it only by the stop mark of the work repository.
- An account that is no longer in the list loses its own number of places; its running sessions then
  count against `cloud.places_per_account`. An account that is only kept back stays in the list.
- The number of connections to the socket at the same time has no limit.
- An account that is kept back between the choice and the launch still gets the launch, because
  `may_send` does not know that a new session is asked for.
- An import that failed once before the host slept longer than `cloud.order_stop_after` ends without a
  new try after the sleep; the commit stays with the order as unchecked.
- A mistake in the configuration ends the program with a message to the standard error output only.
  Under launchd nothing keeps it, so neither the log nor the health file says why it does not start.
- When the service dies after a launch and before it stored the ID of the session, the first session
  holds the claim and works, and the second one may do nothing. The order ends without a result and
  shows why; the work of the first session lies in the work repository. The claim names its session,
  but every session can write a claim, so the service does not follow it.
- A stop wish for a session that the service no longer has (deleted after `cloud.order_retention`, or a
  new state folder) stays open at the server until its own retention ends.
- One work repository serves every target of a service. Projects that must not see each other (18.1)
  need a service each.
- An agent of a team (`teammate_spawned`) is not seen as open work: how its end looks is not known.
- The reports without a status (28 section 7.3) are not recorded from a cloud session yet.
- The session does not learn the names of the repositories; the service has no question for them. A
  wrong name is refused and costs one call (CA-08).
- `runner.cloud_guard_places` repeats `cloud.places_per_account`, and an account's own number is not
  seen; `health.json` could name the places (CA-10).
- Whether the apps show `detail.url` of a step `cloud_agent` as a link was not looked at (CA-08).
- Whether a real client drops a second line with the same `uuid` is not known; the line is repeated
  only after `runner.followup_grace` in an idle session (CA-08).
- The hook does not find `claude -p` that a script file or another program starts (CA-10).
