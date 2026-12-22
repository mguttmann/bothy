# FIX-hermes-retry-turn Retry of a run starts a new turn in Hermes

"Retry" on a failed or cancelled run (`retryRun`, 09 5.7) opened a new run, but no turn ran in Hermes
and the run answered that the conversation is paused. Reproduced with
`plugins/hermes-adapter/tests/fake_hermes/test_retry.py` against Hermes `v1.0.7` and main
`ff37ad399d`.

Cause: the adapter gave Hermes the ID of the triggering message as the event's `message_id`. Hermes
stores every admitted event under sender, session and that ID (`session_admissions`,
`UNIQUE (principal_id, target_session_id, request_id)`) and keeps the row as long as the session.
A second event with the same ID resolves to the finished row (`admit_message` in
`gateway/session_ingress.py` returns nothing for `terminal`), or is refused with
`admission_conflict` when its content differs. The adapter then saw a completed event without a turn
and posted `NOT_ANSWERED`.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-HRT-1 | 2026-12-22 | Only a retry gets an ID of its own, `<run_id>:<message_id>`. The adapter records each triggering message it gives Hermes as a turn (the store's once-only claims) and treats a later run of the same message as a retry. | The payload does not mark a retry. An ID per run for every turn was tried and dropped: a follow-up Hermes had queued when it died ran once by itself and once more in the server's follow-on run. |
| D-FIX-HRT-2 | 2026-12-22 | Protection against a second turn for a redelivery stays with the SDK's inbox (a redelivered event is known by its event ID, and a run that started is closed after a restart, 09 4.9) and with Hermes' own check for follow-ups. | The scenarios redeliver a retry's invocation on a new connection during its turn and after a crash of Hermes, and run the follow-on run of a queued follow-up after a crash. |
| D-FIX-HRT-3 | 2026-12-22 | `NOT_ANSWERED` keeps its text. | With a retry running, a message without a turn and without a reply is again what the text describes: a session that is paused or waiting. |

Limits:

- A follow-up that got a turn of its own in a run (09 17.12) and failed there keeps its plain ID in the
  follow-on run, so Hermes runs nothing for it, as before this change. The same holds for the retry
  of a follow-on run that failed before its turn when Hermes knows the message already.
- A retry of a run from before this change is not known as one, and a claim is kept for
  `RESOLVED_RETENTION_SECONDS`; such a retry behaves as before.
- Unchanged and open: when Hermes runs a queued follow-up by itself after a crash, the follow-on run
  shows Hermes' text that it already received the message, and the answer of that turn can be
  missing in the thread.
