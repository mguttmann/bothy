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
