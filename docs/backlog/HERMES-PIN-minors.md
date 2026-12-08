# Open minors of the Hermes pin updates

Collected minors without a fix from the reviews of the pin updates; the next run in the Hermes
adapter reads and takes them along.

Open, from the review and red team of HERMES-V1 (2026-12-08):

- `tests/fake_hermes/test_platform_bounds.py`: the shim check compares the adapter's `tools.*`
  imports with the same `tools.*` modules, which holds for any shim; it should also assert the
  target module names in `out["shims"]` or compare against the new modules (D-HERMES-V1-5 says
  "Hermes' own objects"). A manual probe on 2026-12-08 showed they are identical.
- `tests/follow_release.py` `main()` writes the pin file before chapter 09; a failed second
  write leaves only the pin changed (exit 1). Harmless in the workflow (fresh checkout, red job).
- pytest's `tmp_path` still follows `TMPDIR`; `tests/unit/test_gateway_launcher.py` starts a
  short process with `gateway run --force` in its argv there (no Hermes home). D-HERMES-V1-6
  covers only `make_root`; no harm reproduced.
- D-HERMES-V1-7: `ServerPlatform` takes its home from `get_hermes_home()` at construction. A
  gateway launched under a named profile (`hermes -p x gateway`) may give its primary adapters the
  default root in v1.0.0, so the bound scope would be the named profile's; traced in code only,
  `current_home()` has the same source since before the fix.
- `test_heartbeat_reads_work_on_a_multiplexing_gateway` covers the launch profile only, not a
  secondary profile home (stamped scope) nor the skip when a scope is already bound.
- D-HERMES-V1-7 binds nothing for the calls that hand work to Hermes' runner (`start_turn`,
  `run_command`, `skill_text`, session reads, `answer_card`, `resolve_callback`, background work);
  no fault reproduced on a multiplexing gateway, not proven by a test either.
- `tests/fake_hermes_kit.py` `_bare_env` sets no `HERMES_MANAGED_DIR`, so probe processes of other
  tests read the host's `/etc/hermes/config.yaml` (names only, no harm reproduced); the multiplex
  probe sets an empty one.
- The multiplex probe checks `scope_after` in the reading thread; `asyncio.run` runs
  `transcribe` in a context copy, so a scope left bound inside that task would not show there.
  A red team probe (task concurrency, raise and cancel inside the scope) found no leak; the test
  does not hold it.
- D-HERMES-V1-7 gives "Hermes binds the turn's scope itself" as the reason for all calls that bind
  nothing; for `skill_text` and the session reads the reason is that they read no secret (probe
  for the launch profile), and `profile_scope` skips inside a bound secret scope anyway. Reword.

Closed: the minor of the pin update to `1c4915270ca5` (import `approval.*` and
`terminal_backends.process_registry` before the old `tools.*` names, and the old names in spec 09)
is closed without a change by D-HERMES-V1-5 (docs/decisions.d/HERMES-V1.md): upstream keeps the
old names, an older Hermes has only them, and a Fake-Hermes test shows that they give Hermes' own
objects.
