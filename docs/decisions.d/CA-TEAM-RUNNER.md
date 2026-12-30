# CA-TEAM-RUNNER Cloud agents: team runs of the Claude Code runner

Rulings of the tool `bothy_cloud` in runs of a team channel
([28-cloud-agents.md](../spec/28-cloud-agents.md) sections 19.1, 19.2 and 19.4). They replace, for the
Claude Code runner, the part "no team run" of D-CA-08-1 and "never in a team run" of D-CA-10-1
([CA-08.md](CA-08.md), [CA-10.md](CA-10.md)). The rest of both rulings stays. The Hermes adapter
follows in [CA-TEAM-HERMES.md](CA-TEAM-HERMES.md).

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-CA-TEAM-1 | 2026-12-30 | A team run gets the tool under the other conditions of D-CA-08-1, also when a member's input started it. | The owner wants the work of his agents in the cloud. The server checks the authority of the input as the person who triggers, so in mode `personal` it is the holder. |
| D-CA-TEAM-2 | 2026-12-30 | No further check for a member's input. | It gives no new right: the session already runs under `host` as the user of the service, whose socket answers that user, and `checkCloudRun` already confirms the run. The limits per run and per day (28 section 12) and the brake of the team channel stay. |
| D-CA-TEAM-3 | 2026-12-30 | The section on cloud agents says in every run how a team channel is served: no `@` while an order is open, the hand-over after the last one. | Every turn that ends is mirrored, and a mention in an interim reply would start another member too early. The CLI keeps the first system prompt of a session, and a work thread has runs of several kinds. |
| D-CA-TEAM-4 | 2026-12-30 | While an order is open, the runner's text for a silent first reply says that work runs in the cloud. | The former text says that the run ended and nothing is done, which is false then. |
| D-CA-TEAM-5 | 2026-12-30 | The result of an order that ends after its team run stays a message without a run. | The server hands on only replies that name their run, so no text in it can start a member. |

## Open

- A result posted after a team run speaks for no person in the server's record
  (`token.ContextFeeders`). When a later run begins a new session of the work thread with that message in its
  window, the server refuses its replies with `team_source_not_owner`, and those of the later runs
  of that session. The runner cannot name the ended run: the server refuses an answer to it
  (`run_not_active`). It needs a server change that ties such a message to the run that gave the order:
  reproduced, with a proposal, in [CA-TEAM-RESULT.md](CA-TEAM-RESULT.md).
- The result stands in the work thread and not in the team channel.
