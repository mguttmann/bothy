# FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST The first request of a process without the login

Runs in background mode ended `failed` with `billing_mode_mismatch` on 2026-12-26 and 2026-12-27
at the first request of a session process that had just been launched. Normative text: 09 18.3
(addendum of 2026-12-27). It amends FIX-RUNNER-LOGIN-BLIP-WORKING-RUN and
FIX-RUNNER-LOGIN-BLIP-RETRY.

## Evidence

- One message started several sessions within about two seconds. The first request of the first
  process listed the login beta; those of the next two, 1 to 2 seconds later, did not, although
  the pre-check of each run had passed. This was seen at three separate moments.
- Where the answer was a tool call, the runner logged `counter_check_failed`
  `request_without_login` and `login_retry_refused` `tool_called`, and the run failed. Where it
  was a text, the one retry about 20 seconds later had the login and answered.
- The CLI keeps its login in the macOS keychain or, when the keychain has no item, in a file. A
  CLI process that saves the login while only the file exists writes the item and then deletes
  the file (read in the code of an installed version). Within a minute after each of the three
  moments such an item was found, and a session that was already running lost its login too.
- Likely, not proven: a process that looked into the keychain before the item was there and at
  the file after it was gone has no login for a moment. Which process saves the login, and why,
  is not known.

## Rulings

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST-1 | 2026-12-27 | The first request record of a process without the login beta gets the same one record as in FIX-RUNNER-LOGIN-BLIP-WORKING-RUN: the output is withheld, the next record decides, a second miss in a row, silence up to `LOGIN_PROOF_WAIT` or the end of the process fails the check. `no_request_record` keeps its rule. | The pre-check passed right before the launch, and nothing is posted or shown before a request proves the login. Stopping at once lost the run whenever the answer was a tool call, because the input must not be repeated then. |
| D-FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST-2 | 2026-12-27 | When the turn ends while the process has shown no login at all, the check fails, without asking the pre-check to release the answer. The one retry of FIX-RUNNER-LOGIN-BLIP-RETRY follows under its own conditions, so never after a tool call. | The process never proved its login, so its answer stays unproven; the retry answers from a proven request. A turn does not end after a tool call without a further request; if it does, the run ends. |
| D-FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST-3 | 2026-12-27 | The turn record has the member `unlisted`: how many requests in a row before the stored offset lacked the beta. A record without it counts as one, unless its `login` is true. While output is withheld, `login` keeps the value it had before the unproven request. | A runner that adopts the turn after a turn end the pre-check excused would otherwise allow one more request. Only records before the stored offset count, because the next runner reads the others itself. |
| D-FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST-4 | 2026-12-27 | A stop, or an end by the server, that comes during the pre-check at a turn end keeps the output withheld. | A stopped run posts and shows nothing new. |
| D-FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST-5 | 2026-12-27 | After a turn end the pre-check excused, the next request without the beta fails the check at its first output, not at the record. | The CLI writes such a record also when its login is gone, followed by its own error. The account rules of 18.9 then keep the session and its background work; stopping at the record would lose both. No tool runs between the record and its output. |
| D-FIX-RUNNER-LOGIN-BLIP-FIRST-REQUEST-6 | 2026-12-27 | Launches are not serialised. | The processes without the login were launched before or within about a second after the first request of the first one, and that request had the login: waiting for it would have moved them by less than the disturbance lasted. A session with no launch of its own was hit too. |

Evidence for the rulings: `tests/scenarios/test_bg_inbox_auth.py`, the sections "A session that
showed its login before" and "A process whose first request lacks the login".

What stays open: the moment without the login itself, which arises in the CLI and its login
storage, not in the runner. As before, a request record does not say which credential answered
the request, and a tool call of a withheld answer runs on the host although the live box does not
show it until the login is back.
