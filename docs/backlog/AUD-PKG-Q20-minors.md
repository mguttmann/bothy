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
