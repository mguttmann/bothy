# Open minors of FIX-long-run-token-key

Collected points without a fix from the reviews of the lost run token; the next run in the area
(run tokens, signing keys, Hermes adapter) reads and takes them along.

- A control command that starts a new Hermes session (`/new`) ran at the same time as the next
  message of the thread: the message started its turn in the old session, the reset then closed the
  agent of that session during the call, and the run ended `failed` with `runtime_error`. Seen once
  in an operating log, not reproduced: a test that slows Hermes's cleanup of the agent by five
  seconds against the pinned Hermes stays green. What would prove it: one log line of the adapter at
  the start and one at the return of a control command and of its confirmation task, each with the
  thread and the run, next to Hermes's lines for the session reset ("generation invalidated"),
  the inbound message, the closing agent (`agent_close_in_flight`) and the new session.
- A key of the purpose `invocation` has no maximum age in `retiring`: an active run, also one left in
  `waiting_input`, keeps its key and every later one with their private files until it ends
  (D-LRTK-1, T-TK-04). A maximum would have to end the run first.
- An outbox used on its own, without `token_for`, inside `bind_command` sends an answer refused as
  `invalid` again without a pause (`sdk/python/src/bothy_sdk/outbox.py`,
  `sdk/typescript/src/outbox/outbox.ts`). Both adapters always set `token_for`. Compare the token
  that was sent with the current one.
- When `finishRun` meets a 503 after a refused token, `_finish_again` of the claude-code-runner sends
  the original reason, so `adapter_error` is stored instead of `invalid_invocation_token`; its log
  line `run_finished` names the original reason in every case. The state `failed` is right.
- A refusal that first hits the last patch inside `finish` leaves the run `completed`, because the
  state is fixed before that patch. D-LRTK-3 and spec 09 section 4.5 should say so.
- A NUL character in the `kid` of an invocation token reaches the key query as a database error and
  gives an authenticated agent a 503 instead of a refusal (`VerificationKey`).
- A late refusal of a replaced token can clear the note that the current token was refused
  (`_note_refusal` in `sdk/python/src/bothy_sdk/client.py`) until the next request is refused.
