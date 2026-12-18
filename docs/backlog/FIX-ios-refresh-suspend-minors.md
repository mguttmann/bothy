# Open minors of FIX-ios-refresh-suspend

Minors without a fix from the red team of the background task around the iOS refresh; the next
run in `packages/auth` refresh or the iOS runner reads and takes them along.

- `docs/decisions.d/FIX-ios-refresh-suspend.md` FIX-IRS/1 does not say what ran the app in the
  background at the time of the lone refresh (the app has no `UIBackgroundModes`), nor whether
  the hanging refresh on the return to the foreground ended by the receive timeout, a closed
  socket or a new process. Add one sentence that the trigger is unknown.
- `IosBackgroundTasks` runs the refresh also when the system gives no task or the begin fails,
  which is the risky case in the background. Deliberate (FIX-IRS/3); revisit only with a
  measured case.
- No test covers the Swift side (task bookkeeping, expiration handler) or the wiring line of
  `productionPorts`; the Dart tests use fakes and `testPorts`.
- RK-40 keeps the likelihood "low" after the incident; reassess the rating.
