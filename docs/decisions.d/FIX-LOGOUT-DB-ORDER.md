# FIX-LOGOUT-DB-ORDER The app lets go of the local database before it closes

The job `apps (macOS)` of a main run failed in `integration_test/logout_wipes_test.dart` with
"Can't re-open a database after closing it". The wipe closed the database while the main view
still showed, and the state that takes the services away came only after the last step of the
wipe. A provider built again in between (here `newAgentOffer`) opened a new query on the closed
database. The tests that force this order found a second fault: a paused listener held the close,
so the wipe did not go on.

| No | Date | Ruling | Reason |
|---|---|---|---|
| LDO/1 | 2026-12-24 | `InstanceServices.ending` turns true as the first step of the wipe and of `close`, before the engine stops. `signedInServicesProvider` then hands out null and recomputes `localDatabaseProvider` and `syncEngineProvider` in the same call, so their active dependents cancel their subscriptions while the database is still open, and every later build finds no database. | One place for every provider and for every end (logout, `4012`, a too old app, quit). A guard in each caller would leave the next caller open, and catching the error would hide a real one. The recompute may not wait for the scheduler of riverpod: it runs with the next frame or a timer, which can come after the close. |
| LDO/2 | 2026-12-24 | `LocalDatabase.close` waits one turn of the event loop for the watched queries to end and then closes the executor. | drift awaits the end of every stream first, and a paused listener delivers it only when it resumes. riverpod pauses the providers of a covered screen, so on a phone with a page open over the Spaces page the wipe stopped at the close: no E7, and the files, the keys and the secrets stayed (reproduced in `test/phone/end_under_open_thread_test.dart`). Without a paused listener all streams end within that turn; with one, the streams behind it in the loop of drift get no done event, and only the executor closes. |
| LDO/3 | 2026-12-24 | `appLockProvider` follows the onboarding state instead of `signedInServicesProvider`. | A closed lock has to cover the main view until E7 shows; it would open for the time of the wipe otherwise. |
| LDO/4 | 2026-12-24 | The two composers ignore the empty draft of an account that ends, and the new chat view discards no draft then. | They hold the database themselves, not through a provider. The end of the services is not "no stored draft". A wipe deletes the draft anyway, and a close without a wipe keeps it for the next start. |
| LDO/5 | 2026-12-25 | The engine calls `onWipe` when it begins its own wipe after a revocation (`4012`, `session.revoked`), and the services set `InstanceServices.ending` there too. | LDO/1 missed this end: the server closes the socket with `4012` during a logout as well, and the engine then closed the database while the app still waited for the answer of the logout. `integration_test/logout_wipes_test.dart` failed so once more, on Windows. |

Not covered: a single read or write that was already under way when the database closes still
fails for the code that awaits it.
