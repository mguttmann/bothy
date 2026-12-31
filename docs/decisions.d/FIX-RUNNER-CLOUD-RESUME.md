# FIX-RUNNER-CLOUD-RESUME The end of a cloud order wakes a session that went away

Finding in operation (2026-12-31): a run in background mode waited for a cloud order that had been
reopened with `send`. After 61 idle minutes the supervisor of Claude Code retired the session, the
runner finished the run `completed`, and the end of the order was only posted in the thread. No
turn started, so the work stood until somebody wrote. Normative text: 28 19.2, 09 18.9.

Cause: an open order only kept the input of a live session open (`ProcessState.decide`,
`CloudWatch.holds`). When the process was gone, the end was classified from the last `result`,
which is `completed`, and the run was finished without a look at its orders.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-RUNNER-CLOUD-RESUME-1 | 2026-12-31 | When a process ends well while an order holds the run open, the run waits without a process and resumes the same session with the line of the ended order or with a follow-up, whichever comes first. The wait has the bounds of the hold (`runner.cloud_service_wait`). Place: `runturn.py` (`_await_orders`). | One rule covers every way a session goes away between two turns: retired, killed, supervisor gone. The run, its slot, its live box, its stop and its owner codes stay the same, no right and no endpoint is new, and no answered input is repeated. |
| D-FIX-RUNNER-CLOUD-RESUME-2 | 2026-12-31 | Refused: a new run at the end of an order whose run has ended. | The server has no way for it today: `run.wake.recover` refuses a run that ended `completed` (`run_not_failed`), and `run.wake.create` needs an active run. A new run would need a new right, a person it speaks for, and new owner codes. |
| D-FIX-RUNNER-CLOUD-RESUME-3 | 2026-12-31 | Refused: a sign of life against the retirement. | An input more often than once an hour costs a model turn each time, a local background task relies on internals of Claude Code, and neither helps when the process is killed. |
| D-FIX-RUNNER-CLOUD-RESUME-4 | 2026-12-31 | An adopted run waits and resumes too, each start behind `run.launch.check` (R-AG-48). In print mode this needs `runner.turn_handover`; without it the next runner finishes the run and the thread gets the result. | The run is still `running` and its last turn ended well, so nothing is repeated and R-AG-17 keeps its purpose. Print mode without the handover keeps its rule that the next runner starts no process. |
| D-FIX-RUNNER-CLOUD-RESUME-5 | 2026-12-31 | Unchanged: a process that ends in the middle of a turn fails the run, and a refused resume (login, version, server) fails it visibly. The thread then gets the result once. | A turn that was cut may have acted; it is never repeated blindly (R-AG-17). |
| D-FIX-RUNNER-CLOUD-RESUME-6 | 2026-12-31 | In the wait the session counts as idle, whatever its last process left open. | A session can die in a turn that no line of the runner started (the notice of a finished background task, something typed at the host). Nothing reports the end of that turn any more, so the line of the order would never be written again and the hold would have no end. |
| D-FIX-RUNNER-CLOUD-RESUME-7 | 2026-12-31 | A stop of the run during a launch check that cannot reach the server ends the run `cancelled`. A stop of the runner keeps the turn record with that stop, and the next runner ends the run `cancelled` with `adapter_stopped`. | The check returned without an end and the record was removed, so the run stayed `running` until the server ended it. The end by the next runner is the one of every orderly stop (09 18.6). Not covered, as before: with `runner.turn_handover`, a relaunch whose single check call outlasts the bound of the stop. |
