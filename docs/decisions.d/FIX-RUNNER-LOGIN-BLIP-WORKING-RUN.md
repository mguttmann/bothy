# FIX-RUNNER-LOGIN-BLIP-WORKING-RUN One request without the login in a working session

Two long runs in background mode ended `failed` with `billing_mode_mismatch` on 2026-12-26 in the
middle of their work. Normative text: 09 18.3 (addendum of 2026-12-26). It amends
FIX-RUNNER-LOGIN-BLIP-RETRY.

## Evidence

- The runner log showed `counter_check_failed` `request_without_login`, then
  `login_retry_refused` `output_accepted`, then `run_finished` `billing_mode_mismatch`.
- In the transcript of one of them the request record without the login beta was answered with a
  tool call, whose result came 66 ms later, and the next request record, 2.3 seconds after the
  first, listed the beta again. The session had recovered before the runner stopped it.

## Rulings

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-RUNNER-LOGIN-BLIP-WORKING-RUN-1 | 2026-12-26 | A process that showed the login on an earlier request record is kept at the first record without it. Its output and what follows are held back in order and take effect when the next record lists the beta. A process that never showed it, and `no_request_record`, keep their rules. | Nothing is posted or shown before the login is proven again. Holding the messages back, instead of dropping them, keeps the steps and the answer of the turn complete; applying them once keeps them single. |
| D-FIX-RUNNER-LOGIN-BLIP-WORKING-RUN-2 | 2026-12-26 | The bound is one record: a second one without the beta in a row ends the run. A record with the beta starts the count again. | The guard stays strict: one record can be a rewrite of the stored login, and the runner does not go on with two unproven requests. Transcripts also show two such records in a row, about 20 seconds apart, before the login came back; such a run still ends, which is accepted. A count over the whole life of a process would end long runs for unrelated moments. |
| D-FIX-RUNNER-LOGIN-BLIP-WORKING-RUN-3 | 2026-12-26 | Without a further record the run ends after `LOGIN_PROOF_WAIT` (600 seconds, a constant) of silence, counted only while no withheld tool call is open. | The next record follows only after the tool result, so a long tool call is no silence. The CLI also writes nothing while the model writes a long answer or a stop hook runs, so a short bound would end healthy runs. |
| D-FIX-RUNNER-LOGIN-BLIP-WORKING-RUN-4 | 2026-12-26 | When the turn ends on the unproven request, the pre-check `claude auth status` runs again. It passes: the answer is posted, and a next record without the beta still counts as the second in a row. It refuses: the run ends with the reason of the refusal. | No request follows a finished turn, so waiting would hang. The pre-check is the binding evidence of 18.3, and the same process showed the login before. Failing the run would discard finished work for a moment that has passed. |
| D-FIX-RUNNER-LOGIN-BLIP-WORKING-RUN-5 | 2026-12-26 | The input is never repeated once a tool call ran. The refusals of D-FIX-RUNNER-LOGIN-BLIP-RETRY-2 stay and cover it (`output_accepted`, `tool_called`). | A withheld tool call has already run on the host. |
| D-FIX-RUNNER-LOGIN-BLIP-WORKING-RUN-6 | 2026-12-26 | The stored offset stays before the unproven record while the output is withheld. | A runner that adopts the turn would otherwise replay the withheld output as accepted. |
| D-FIX-RUNNER-LOGIN-BLIP-WORKING-RUN-7 | 2026-12-26 | A run ended by the check has the summary `login_unproven`. | The text of `billing_mode_mismatch` claims a login for another billing mode, which this check does not show. |

Evidence for the rulings: `tests/scenarios/test_bg_inbox_auth.py`, the section "A session that
showed its login before".

What stays open: as before, a request record does not say which credential answered the one
request; that request happened before the check in every variant. A tool call of a withheld
answer runs on the host although the live box does not show it until the login is back.

Amended on 2026-12-27 by FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST: a process that never showed the
login gets the one record of ruling 1 too, for its first request; ruling 4 stays limited to a
process that showed it before. The count of ruling 2 is now in the turn record.
