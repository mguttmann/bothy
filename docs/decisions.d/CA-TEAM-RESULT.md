# CA-TEAM-RESULT Cloud agents: whom a result speaks for that is posted after its team run

A result of a cloud order that is posted after its run ended ([28-cloud-agents.md](../spec/28-cloud-agents.md)
19.2, 19.6) named no run, so it spoke for no person ([09-agents.md](../spec/09-agents.md) 3.9.4). The
owner's next run of the work thread, with a new session, read it, got a row without a person in
`run_feeders`, and its reply was refused with `team_source_not_owner`. `createMessage` now takes the
ended run whose result a message brings, proven by the invocation token of that run.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-CA-TR-1 | 2026-12-30 | Replaced by D-CA-TR-2: the gap stays open and the refusal stays as it is. | No fact the server held tied the message to a run. |
| D-CA-TR-2 | 2026-12-30 | `MessageCreate` has the optional member `result_of_run_id`: agents only, kind `text`, not with `run_id`. It is accepted only with the invocation token of exactly that run, and only when the run has ended, belongs to the calling agent and lies in the thread of the message. The acceptance links the message to the run in `run_answers`, in the same unit of work. No migration. | The token proves the run as it does for an answer. The message carries the whole record of the run, so a run that a foreign author fed keeps its result refused. |
| D-CA-TR-3 | 2026-12-30 | The message is no reply: it is neither mirrored nor handed on, starts nothing and schedules no `runs.team_input`. It is written with the rights of the agent alone, as without the token. | It only says whose text it is. The rights are those the agent had for the same message before. |
| D-CA-TR-4 | 2026-12-30 | Every other request with the token of an ended run is refused as before (`run_inactive`), also with `result_of_run_id` for another run or thread. The exception lies in the operation `createMessage`, not in the permission check. | One opening, in one place. A new action cannot inherit it. |
| D-CA-TR-5 | 2026-12-30 | A run may speak when it is `completed`, or `failed` or `cancelled` with one of `interrupted`, `stale`, `runtime_error`, `adapter_error`, `runtime_not_authenticated`, `usage_limited` and `adapter_stopped`. Every other reason refuses, also one added later, and so does a cancel request stored on the run, whatever its end. | The list names the ends that say nothing about the right to run: the work failed, or the runner or its connection went away. A person who asked to stop has stopped it, also when the runtime was faster. |
| D-CA-TR-6 | 2026-12-30 | A result is accepted for 9 days after the end of its run (`lifecycle.ResultMaxAge`), no setting. | What an order needs at most with the limits of 28 section 12: 8 days of waiting for its account (`cloud.limit_wait_longest`), four steps of 4 hours (`cloud.order_stop_after` for preparing, launching, working and importing) and twice an hour for the stop (`cloud.stop_longest`), 8 days and 18 hours in all, rounded up to days. |
| D-CA-TR-7 | 2026-12-30 | A retiring signing key of the purpose `invocation` stays published while a run that was queued before the end of its window is active or ended less than 9 days ago. | Extends D-LRTK-1. The expiry of the token is not checked (07 SR9), so the key alone would end it earlier. The price: a retiring key and its private file stay about 9 days longer. An emergency rotation still retires it at once. |
| D-CA-TR-8 | 2026-12-30 | The server names the key `message.result_of_run` in `Discovery.features`, the first one. A client sends the member only to a server that names it. | An older server refuses an unknown member. `features` is the contract's own means for this (06 section 13), and the version is not raised before the first release. |
| D-CA-TR-9 | 2026-12-30 | The SDK sends the token that its inbox holds for the run. Without it, or when the server refuses the message with the member, the same message with the same `client_msg_id` goes out without both, as before. | A result is never lost and never posted twice. The inbox keeps its entries and has mode `0600`, so the token survives a restart and is stored nowhere else. The outbox holds the ID of the run only. |
| D-CA-TR-10 | 2026-12-30 | The cloud service names in `fed_by` the runs that wrote to the session of an order. Runner and adapter name a run only when it is the one that gave the order and no other wrote to it. | `send` lets every owner run write into an older order. The later run can have read a foreign text, and its words would come back on the record of the first run. The narrower choice: such a result is posted as before. |
| D-CA-TR-11 | 2026-12-30 | While the server still shows the run as queued or running, a result waits, at most 20 minutes from the first look, longer than `run.orphan_timeout` by default. | After a lost connection the end of the run and its result race. Posted first, the result would be refused as one of an active run and lose its record for good. |

## Open

- **Waiting for a free place** in the cloud has no limit. An order that waits long enough ends after the
  9 days; its result is posted as before.
- **An order that several runs wrote to** is posted as before, and so is one of a cloud service without
  `fed_by`. The owner's next run is then refused as before.
- **What the server is not told.** A stop at the computer that reaches the server neither as a cancel
  request nor with its reason counts as the end the runtime reported.
- **The right at the time of the result.** The acceptance reads how the run ended. An owner who lost the
  right since is caught where it counts: the job checks every recorded person at its own moment
  (09 3.9.4). A change of the billing mode after a normal end does not refuse the result; the next run
  has its own check.
- The result stands in the work thread and not in the team channel.

Rejected: a bare `run_id` of an ended run (a claim of the client), the record of the latest run or of
all runs of the thread (a guess), and leaving such messages out of the run context (the next session
would not see the result, and the contract of `getRunContext` would change).
