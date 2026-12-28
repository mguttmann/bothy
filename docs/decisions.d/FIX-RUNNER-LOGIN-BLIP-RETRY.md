# FIX-RUNNER-LOGIN-BLIP-RETRY One retry after a request without the login

Owner report (2026-11-24): runs in background mode ended `failed` with `billing_mode_mismatch`
although nothing about the account had changed. Normative text: 09 18.3 (addendum of
2026-11-24) and the exception in 09 18.9 "Classification of a process end".

## Evidence

- The runner log showed `counter_check_failed` with the code `request_without_login`, each
  followed by `run_finished` `failed` `billing_mode_mismatch`, in runs whose account had not
  changed.
- The session transcripts of such runs hold one `api-request` record without
  `oauth-2025-04-20` in `params.betas` right after the prompt, while the next request of the
  same session lists it again: the CLI sent one request in the moment the stored login was
  rewritten.
- In one such session the answer was a text only. In another it was a tool call: its
  `assistant` record was written before the tool ran, and the tool result written when the
  session was stopped says its outcome is unknown. So a stopped attempt may have acted, and
  in the observed transcripts its record shows that once its process is gone. This is an
  observation of the pinned CLI, not a documented guarantee (see "What stays open").

## Rulings

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-RUNNER-LOGIN-BLIP-RETRY-1 | 2026-11-24 | When the counter-check of 18.3 fails with `request_without_login`, the session is stopped as before and nothing of it is posted. Once per run the turn is then tried again: the runner waits `LOGIN_RETRY_WAIT` (10 seconds), runs the pre-check `claude auth status` of the start again, and resumes the same session with the inputs no `result` answered (log `login_retry_wait` with `seconds`, then `login_retry_started`). The retry gets the counter-check like every process; a second failure ends the run `billing_mode_mismatch`. A refused pre-check ends the run with its reason. | The owner approved one retry for this case. Each attempt is checked on its own, so what the billing guard accepts does not change: an answer is posted only after a request that showed the stored login, and the pre-check before the retry refuses an API key, a missing login and every unknown method as at the start. |
| D-FIX-RUNNER-LOGIN-BLIP-RETRY-2 | 2026-11-24 | The retry is refused, and the run ends at once as before with the warning `login_retry_refused`, when the attempt may have acted or is not this runner's: an adopted turn (`adopted`), a run that retried before (`retried_before`), a stop or a run the server ended (`stopping`), an output of the process accepted before the failed check (`output_accepted`), a process still alive after the stop (`session_alive`), a tool call in the transcript after the launch offset, in the main conversation or a side chain, where a file or line that cannot be read counts as a call (`tool_called`), and no unanswered input (`nothing_to_repeat`). | A prompt must never run twice once it has acted. In the observed transcripts the CLI writes the record of a tool call before it runs the tool (evidence above), so after the stop the transcript shows every call that may have run; a line it cannot read counts as a call. An output accepted before means an earlier request showed the login and its turn may have run tools. |
| D-FIX-RUNNER-LOGIN-BLIP-RETRY-3 | 2026-11-24 | The wait is a constant of the runner (`LOGIN_RETRY_WAIT`), not a configuration key. The check `no_request_record` and the print-mode check of `apiKeySource` keep their behaviour. | The gap in the evidence was about two seconds, and nothing on the host needs a different value. A session that writes no request record at all is not the moment of a rewrite. |

Amended on 2026-12-26 by FIX-RUNNER-LOGIN-BLIP-WORKING-RUN: a process that showed the login
before is not stopped at its first request without it, so rulings 1 and 2 apply to it only after
a second such request in a row, at the bound, or when it ends while its output is withheld.
Amended on 2026-12-27 by FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST: the same holds for the first
request of a process, and rulings 1 and 2 then apply also when its turn ends on that request.

Evidence for the rulings: `tests/scenarios/test_bg_inbox_auth.py` (one request without the
login is tried once more and answered; a second one ends the run; a tool call as the first
output is never run again; a login gone after the wait ends the run `runtime_not_authenticated`;
a stop during the wait ends it `cancelled`; an
adopted turn is refused with `adopted`) and
`tests/unit/test_bgtranscript.py` (`tool_called`).

What stays open: the counter-check reads the request records alone, so it cannot tell which
credential answered the one request without the login; that request and its answer happened
before the check, with or without this retry.

Minors noted in the review, left for the next run in this area: `login_retried` is not part of
the turn record (no effect, an adopted turn never retries); the stopped attempt's one request
is not added to the run's costs; a cancellation of the run by the SDK itself during the wait
is untested (the server's stop during the wait is tested); the refusal codes `session_alive`,
`stopping` and `nothing_to_repeat` have no scenario of their own; whether a hard kill after
the stop grace can lose a tool call record written after the tool started is not proven
(the evidence is one transcript of the pinned CLI); the resumed session keeps the text answer
of the request without the login in its context (it is never posted).
