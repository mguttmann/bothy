# Open minors of HERMES-FAST-UPDATE

Collected minors without a fix from the red team of the Hermes update fast path; the next run in
the Hermes adapter reads and takes them along.

- `hermes-compat` does not check that `--python` belongs to the environment of `--canary`: an
  interpreter of another Hermes installation checks that installation's packages first, if they
  shadow the checkout. The runbook names the interpreter of the canary's environment.
- `hermes_compat.py` calls `traceback.format_exception_only(exc)` with one argument, which needs
  Python 3.10; an older `--python` crashes in the error path instead of reporting exit 2.
- An exception other than `ImportError` while importing a Hermes module in `hermes-compat` ends
  as an environment error (exit 2) instead of a broken symbol (exit 1).
- `check-profile` matches its bad-line patterns (`not connected`, `connect failed`) anywhere in
  a line, also in INFO lines that quote them.
- With `agent.secret_scope` present only in part, `hermes_config` now raises `ImportError` for the
  missing function at import, where before the whole scope was optional; no Hermes release ships
  such a partial module.
- Without `bothy-deploy.json` (only the README installer ran, never `install-profile`) a
  checkout moved to another commit still gets "already at"; a later rollback then honestly says
  there is no `packages.json.previous`.
- `check-profile` compares log times to the second: lines of the old gateway in the same second
  as the new start line count for the new start.
- An environment error during the suite's provisioning (no network) shows as failed tests, so
  `hermes-compat` says `broken` rather than `error`.
- `_lookup_instance` matches `self.<attr>` as a substring, so `self._session_tasks_lock` would
  count for `_session_tasks`.
- The suite installs the canary with the pin's extras (`anthropic`), not the production ones.
- `canary_pin` has no unit test of its own (the refusal of local changes, the commit).
- On the suite's timeout only pytest ends; gateways it started may stay.
