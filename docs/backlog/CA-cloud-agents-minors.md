# Open minors of the stage CA (cloud agents)

Collected points without a fix from the reviews of `plugins/cloud-service`; the next run in the area
reads and takes them along.

- A message that is lost on its way to an idle session always needs the owner, because no turn ends
  there any more. The recordings of CA-07 may show an entry that proves it sooner.
- Whether the machine keeps running while an agent works is to be measured in CA-07.
- A copy of a transcript stays in memory as a whole, and every read fetches all of it with a new
  client. Reads at the same time are bounded by `cloud.workers`; the memory of many conversations is
  not measured.
- The process ID of a client that survived its kill is dropped in `sender.py` and `reader.py`,
  although 28 section 5.2 names it to the caller.
- `outbox.py` does not notice a missing message file.
- A state folder that exists with loose rights is accepted as it is.
- The facts about the client in 28 have no source address and date, and the one minute for different
  clocks is not a named value.
- A background command of an earlier turn is dropped although it may still run; CA-07 measures it.
- `isMeta` inside an `attachment` is not checked.
- A `transcript.jsonl` that is deleted during operation is not noticed.
- CA-07 also records how long a sleeping session takes to show a message.
- A result that is "not in this copy" may keep the `uuid` of its entry; a later full entry is then
  ignored. CA-07 looks whether that happens.
- A session that plans its own wake-up is not seen as open work.
- `background.py`: the facts of a result should count before its text; only real reports of the
  client should count, each with its own head; a start that has only its text should give the named ID
  instead of every word of the text.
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
- The session does not learn the names of the repositories; the service has no question for them. A
  wrong name is refused and costs one call (CA-08).
- `runner.cloud_guard_places` repeats `cloud.places_per_account`, and an account's own number is not
  seen; `health.json` could name the places (CA-10).
- Whether the apps show `detail.url` of a step `cloud_agent` as a link was not looked at (CA-08).
- Whether a real client drops a second line with the same `uuid` is not known; the line is repeated
  only after `runner.followup_grace` in an idle session (CA-08).
- The hook does not find `claude -p` that a script file or another program starts (CA-10).
