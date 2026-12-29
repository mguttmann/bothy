# Open minors of the stage CA (cloud agents)

Collected points without a fix from the reviews of `plugins/cloud-service`; the next run in the area
reads and takes them along.

- A message that is lost on its way to an idle session always needs the owner, because no turn ends
  there any more. The recordings of CA-07 may show an entry that proves it sooner.
- An agent that never reports keeps the turn open until the limits of the order end the run
  (CA-06). Whether the machine keeps running while an agent works is to be measured in CA-07.
- A copy of a transcript stays in memory as a whole, and every read fetches all of it with a new
  client. The service of CA-06 is to run many conversations at once: it needs a thread or process
  per blocking call, a bound on reads at the same time, and a measurement of its memory.
- A launch that is repeated after a crash of the service does not wait for the end of the first
  client; the claim of the launch folder (CA-05) is to stop the second session.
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
- An agent of a team (`teammate_spawned`) is not seen as open work: how its end looks is not known.
- The reports without a status (28 section 7.3) are not recorded from a cloud session yet.
