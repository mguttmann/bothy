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
