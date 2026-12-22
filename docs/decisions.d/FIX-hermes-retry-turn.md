# FIX-hermes-retry-turn Retry of a run starts a new turn in Hermes

"Retry" on a failed or cancelled run (`retryRun`, 09 5.7) opened a new run, but no turn ran in Hermes
and the run answered that the conversation is paused. Reproduced with
`plugins/hermes-adapter/tests/fake_hermes/test_retry.py` against Hermes `v1.0.7` and main `ff37ad399d`.

Cause: the adapter gave Hermes the ID of the triggering message as the event's `message_id`. Hermes
stores every admitted event under sender, session and that ID (`session_admissions`,
`UNIQUE (principal_id, target_session_id, request_id)`) and keeps the row as long as the session. A second event
with the same ID resolves to the finished row (`admit_message` in `gateway/session_ingress.py`
returns nothing for `terminal`), or is refused with `admission_conflict` when its content differs.
The adapter then saw a completed event without a turn and posted `NOT_ANSWERED`.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-HRT-1 | 2026-12-22 | The event of every turn carries `<run_id>:<message_id>`. The adapter does not try to tell a retry from a first run. | The payload does not mark a retry, and a memory of used IDs would have to survive restarts. One run is one turn, so the run belongs in the ID; the message stays in it because a follow-up may get a turn of its own in the same run (09 17.12). |
| D-FIX-HRT-2 | 2026-12-22 | Protection against a second turn for a redelivery stays with the SDK's inbox; Hermes' own check stays as a second one, now per run. | A redelivered event is known by its event ID, and a run that started is closed after a restart, never started again (09 4.9). The scenario redelivers on a new connection during the turn and after a crash of Hermes. |
| D-FIX-HRT-3 | 2026-12-22 | `NOT_ANSWERED` keeps its text. | With an ID per run a message without a turn and without a reply is again what the text describes: a session that is paused or waiting. |
