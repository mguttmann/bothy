# CA-TEAM-RESULT Cloud agents: whom a result speaks for that is posted after its team run

A result of a cloud order that is posted after its run ended ([28-cloud-agents.md](../spec/28-cloud-agents.md)
19.2, 19.6) names no run, so it speaks for no person ([09-agents.md](../spec/09-agents.md) 3.9.4).
Reproduced on the server: the owner's next run of the work thread, with a new session, reads it, gets a
row without a person in `run_feeders`, and its reply is refused with `team_source_not_owner`.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-CA-TR-1 | 2026-12-30 | The gap stays open and the refusal stays as it is. | No fact the server holds today ties the message to a run, so every fix inside the present contract would trust the client or guess. |

## What the server knows today

- An answer is linked to its run (`run_answers`) only when the request names an active run in `run_id`
  and carries the invocation token of that very run. For an ended run `run_id` answers
  `409 conflict` with reason `run_not_active`, and the token `403 invocation_token_invalid` with reason
  `run_inactive`. Both are part of the REST contract ([06-api.md](../spec/06-api.md)).
- `checkCloudRun` stores nothing, and the report of the service names no run
  ([28-cloud-agents.md](../spec/28-cloud-agents.md) 17.6, 20.8). `cloud_sessions` holds the thread only.
- The author and the thread prove nothing: the same agent can write into its work thread while a
  person without rights there steers it in another one. The tests of `TestTeam_OwnerRunFedByNonOwnerHandsNothingOn`
  hold that case.

## Proposal

1. `MessageCreate` gets the optional member `result_of_run_id` (agents only, not with `run_id`, kind
   `text`). `createMessage` with it accepts the invocation token of an ended run, and only then: the
   token must be valid for the calling agent and name exactly that run, and the run must have ended in the
   thread of the message. Every other request with such a token stays refused.
2. The acceptance writes the row in `run_answers`, in the same unit of work. The message then carries
   the whole record of that run, as an answer does: a run that a foreign author fed keeps its result
   refused. No migration is needed.
3. The message is still no reply: it is neither mirrored nor handed on, and it starts nothing. The
   acceptance must therefore not schedule `runs.team_input` for it.
4. Runner and adapter send the token that the SDK keeps in its inbox for the run. Without one, or with
   an older server, they post as today.

To decide: rule SR9 of [07-permissions.md](../spec/07-permissions.md) gets its first write by an ended run,
which needs a security review, and whether a run that failed or was cancelled may speak through a
result. Without those runs the proposal does not help after a restart of the runner, which ends the run
as cancelled.

Rejected: a bare `run_id` of an ended run (a claim of the client), the record of the latest run or of
all runs of the thread (a guess), and leaving such messages out of the run context (the next session
would not see the result, and the contract of `getRunContext` would change).
