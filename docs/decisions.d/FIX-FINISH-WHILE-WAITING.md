# FIX-FINISH-WHILE-WAITING A run that waits for input may end completed

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FWW-1 | 2026-12-22 | `finishRun` ends a run in `waiting_input` as `completed`; until now the pair was `409 invalid_state_transition`. 03 `runs` now allows eleven transitions (D-M2-05-21 counted ten). `completed` from `queued` stays refused. | A runtime may stop waiting by itself: the approval prompt of Hermes expires, its turn goes on and answers. The adapter then ended the run `completed` and got the 409, so the server kept a finished run waiting until `runs.stall_check` failed it as `interrupted`, without its usage and costs. `failed` and `cancelled` were allowed from `waiting_input` already, with the same agent-self check, and the end of a run disables its open card. |
| D-FWW-2 | 2026-12-22 | The run is not moved back to `running` when the prompt expires; `resumeRun` still needs the token of an answer (AG-31). | The token of an answer carries the checks of a delivery (I2, SR2, SR3); a resume without one would skip them. |
| D-FWW-3 | 2026-12-22 | A click on an approval card Hermes no longer waits for is `rejected`, and the run says that the request has expired, as for a clarify (D-HAM-2). | It was acknowledged with the chosen label although it changed nothing. |
| D-FWW-4 | 2026-12-22 | A run of the Hermes adapter that ends while it waits reads its stage files a last time and ends their open steps. | The steps stayed `running` on an ended run. The server takes a patch of a run in `waiting_input`. |

## Open minors

- Between the expiry of the prompt and the end of the turn the run still shows as waiting for input
  although the agent works. This needs a way back to `running` without the token of an answer
  (D-FWW-2), a change of the server's contract.
- The Hermes adapter sets the open card before `awaitRunInput` is answered: when the handler of the
  answer to a first card returns in that moment, the SDK may end the run although a second card is
  open (read in the code, not reproduced; older than this change).
- No test books costs or settles an open follow-up at an end out of `waiting_input`.
