# Open minors of AUD-PKG-Q20-hermes-adapter

Collected minors without a fix in the audit package of the Hermes adapter; the next run in the
Hermes adapter reads and takes them along.

- A determination of the mode that passes `hermes_adapter.mode_check_timeout` (for example a slow
  login renewal) counts as an unknown mode and ends every running turn with
  `billing_mode_mismatch`, although the mode did not change; a result in the same loop step as the
  timeout can be overwritten by the unknown one (`handler.py`, `_apply_detection`). Keeping the
  last known result on a timeout would avoid it.
- A worker thread of the determination that never returns stays pending, so every later token
  event waits the full timeout again (`heartbeat.py`); a determination past its deadline need not
  be awaited again.
- An exception of the determination becomes an unknown mode without a log line or code.
- `install`: the rename of the old plugin directory sits outside the rollback, so a failure there
  leaves the staging directory; a killed install leaves `.install-*` directories (Hermes skips
  them); `mkdtemp` gives the plugin directory mode 0700; between the two renames there is a short
  moment without a plugin directory. A running gateway may import a module it had not loaded yet
  from the new directory until it restarts; with a source tree `packages.json` points at the
  checkout.
- The size limit of inbound files checks the size the server declares; the download itself is not
  capped (the server is trusted).
- Tests: the turn check of `_completion` runs only against a fake runner, not against a turn queued
  behind a busy one in real Hermes; the bound of `_command_settled` has no test of its own;
  `session_free` still waits without a deadline (its caller can cancel it).
- Spec 09 17.6 says speech to text is read "at connect and at every heartbeat"; since the package
  every heartbeat starts a determination, which holds in effect.
- The `prog` texts of the parsers still say `python -m bothy_hermes_adapter`; the docs name
  `run.py`.
- Under a host load of about 24, `tests/fake_hermes/test_paused_session.py::test_owner_reset_starts_a_fresh_session`
  failed once in a full run with a resource warning (a gateway subprocess still running at
  teardown); the file alone passed.
- `command.autocomplete_requested` counts as a token event, so each autocomplete waits for a full
  determination of the mode (keychain included), although the SDK compares no mode there
  (`heartbeat.py`, `_on_envelope`); autocomplete could be left out.
- `check` reads `thread_sessions_per_user` only at the top level; Hermes' base adapter also reads
  the platform's `extra.thread_sessions_per_user`, so a per-platform override stays unnoticed.
- With `_sources` bounded, a thread whose long background work outlived its source in the map can
  no longer be interrupted (`interrupt` returns silently); not reproduced.
- The `background_work` yield of `FakeRuntime` named in #662 is a one-line change in
  `adapter_kit.py`; it went into plan row Q20-P2 (collective PR AUD-PLAN-ROWS-1130) with the rest of that issue.
- A `disconnect` during the first mode determination of `connect` still lets `loop.run()` start
  (`platform.py`, the `_closing` check follows only the restore wait); the SDK checks `_stopping`
  only after the first delivery of the source. Checking `_closing` right before `loop.run()` closes
  it. Older than the package, and smaller since.
- Spec 09 17.3 and the README quote Hermes' start log `connected (degraded)`; on a reconnect Hermes
  logs "reconnected in degraded mode (receive path not yet confirmed)", and the README shortens
  the notice "connected but not yet confirmed active; recovering in background".
- `test_hermes_shows_the_platform_connected_only_when_the_source_is_ready` checks the reconnect
  with `connect(is_reconnect=True)` on the same instance; Hermes reconnects with a new instance
  (`_install_reconnected_adapter`), which the red team's probe showed right but no test holds.
