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
- The pending error text of `hermes-compat` points at `<out>.suite.log`, which does not exist
  when the suite never started (no `uv`, a failed lock sync, a canary with local changes); the
  reason is on stderr or in `suite.error`.
- The runbook's `suite` row does not say that `suite` is also absent when the suite never wrote
  its verdict (the result is `error` then).
- D-HERMES-FAST-UPDATE-9 does not list `test_a_suite_that_cannot_start_leaves_an_error_and_exit_2`
  among its tests.
- Neither `additive` nor the relaxed stub contract treats an added parameter of a method the
  adapter overrides (`send`, `edit_message`, `connect`, `send_typing`, no `**kwargs`) as a break,
  although Hermes passing the new argument would raise `TypeError`; only a scenario that makes
  that call catches it.
- With `--hermes-version=latest` no symbol check runs before the suite, so the relaxed stub
  contract does not judge defaults there; its comment and D-HERMES-FAST-UPDATE-9 say the symbol
  check does.
- The symbol check of `hermes-compat` records positional-only and positional-or-keyword
  parameters alike and no defaults of the stubs, so a parameter turned positional-only or a
  default removed from an existing parameter passes it (the suite catches it only where a
  scenario makes that call); it also reads the real signature under the current name only, not
  under a declared fallback name.
- `install-profile` and `rollback-profile` write `packages.json` before the state file; an
  `OSError` on the later write (a directory where `bothy-deploy.json` belongs) leaves the new
  `packages.json` and ends with a traceback instead of exit 2.
- `ops/hermes_suite.py` counts collected tests, not tests that ran: a suite run in which every
  test is skipped gives `passt`.
- The runbook's `check-profile` section names only `ERROR` records of the adapter and the SDK;
  the code also fails on `CRITICAL` records and on lines naming a traceback.
- The doctor of `install-profile` and `check-profile` starts `<python> -m bothy_hermes_adapter
  check` with an environment of its own, so a caller's `python -B` or `PYTHONDONTWRITEBYTECODE`
  does not reach it; only an interpreter that sets `-B` itself (a wrapper named by `--python`)
  keeps `__pycache__` out. The runbook does not say so.
- `check-profile` with an interpreter runs the doctor against the running gateway's profile home,
  with the same writes the runbook lists for `install-profile`; the runbook does not say whether
  that is intended.
