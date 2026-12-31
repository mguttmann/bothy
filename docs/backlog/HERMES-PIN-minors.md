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

Open, from the review of the pin update to `v1.0.6` (2026-12-17):

- `tests/fake_hermes/test_background_work.py`
  `test_stop_interrupts_the_delegation_and_its_late_result_starts_no_turn` checks "no further
  message or parent model request" right after it reads `dropped`, without a settle window; a
  return of the old wake would start its turn only after that read. The `dropped` row itself is the
  positive evidence; no flake risk.
- `test_hermes_stubs_match_pinned_version` stops at the first symbol it cannot resolve, so a second
  stale stub (`format_tool_event` behind `_is_process_home`) showed only after the first was fixed.
- Spec 09 17.1 row `render_message_event` says "the default behavior stays"; since `v1.0.1` the
  base class has no such method, so there is no default either.
- `docs/design/hermes-background-work.md` (decision 7, reason) still names the completion turn
  after a stop; since `v1.0.5` Hermes starts none (D-HERMES-V1-9).
- `hermes_config.owner_scope_missing` has no unit test, only the Fake-Hermes test against the pin.
- The changelog fragment of `v1.0.6` does not name the changed recording observations (new
  observed subprocesses such as `systemctl --user`); no behaviour depends on them.

Open, from the review of the pin update to `v1.0.8` (2026-12-22):

- The changelog fragment of `v1.0.8` does not name two visible Hermes changes: files under
  `~/.claude`, `~/.claude.json` and `~/.codex` are no longer delivered as attachments, and a failed
  batch of images now posts a notice.

Open, from the review of the pin update to `v1.1.0` (2026-12-24):

- A job card Hermes sends after a turn is shown when the next turn of the same run already works at
  that moment (`hermes_open`), so it can stay open without a use. Its answer goes to the right
  request, and an unanswered one saves nothing.
- In a run held by background work the text form of a refused job card shows for a moment as the
  run's progress (`on_interim`); it is never a message.
- `hermes-compat` reports `hermes_version` `0.0.0` and `version_tested` `false` for a checkout
  whose environment was built without the release's version; the result does not depend on it.
- Two cards of one run answered so fast that the second answer arrives before the adapter resumed
  the run for the first: the newer token replaces the first one (09 4.5), so one of the two answers
  is lost and its command does not run. When the second is lost, the run shows that it waits for a
  card that takes no click any more, until Hermes gives the prompt up. The rule belongs to the
  server and the SDK, not to a pin.
- A card whose prompt expired and that the adapter dropped keeps its buttons; a click on it ends as
  `failed` without the message that it expired.
- `card_waits` cannot tell for a slash confirmation, so an expired one under another card keeps the
  run at `waiting_input` after the other card was answered (read in the code, not reproduced).
- The SDK sets the run's `cancelled` event also when the server answers a patch with `401`. The
  adapter then stops Hermes, and the run ends `completed` without its answer, or stays
  `waiting_input` when a card is open; `failed` would be right. A server that sends one `401` and
  goes on was not found.
- `on_interaction` does not look for a stop again after it claimed the card; a click in that moment
  still reaches Hermes, and the stop then ends its command.
- No test fails when the refusal of an answer after a stop (`_refuse_after_stop`) is left out.
- The next run of a thread waits for the end of the stop without a limit. A stop that never ends
  (not seen) keeps that run at `running` until it is stopped too.
- After a restart of the adapter a run with an open card stays `waiting_input`, and a click on the
  card has no effect. The adapter never took such a run up again.
- A Fake-Hermes test run that is ended by a signal (`SIGTERM`, `SIGKILL`) leaves its gateway behind:
  the gateway has a session of its own and only the `finally` of `hermes_rig` stops it. After such
  an end, stop the gateways under the run's temporary folder by hand.
- `hermes-compat` calls Hermes `v1.0.7` `broken` because it lacks `has_pending_request`; the
  adapter works without it (`resolve_optional`), so only a return to that release needs the name
  checked by hand.

Open, from the pin update to `v1.1.2` (2026-12-31):

- `observations.json` lists no `credential_store_calls` any more, and the machine is the reason, not
  the release: Hermes asks `systemctl is-system-running` only when it detects a container or WSL
  (`supports_systemd_services` in `hermes_cli/gateway.py`), and it did not detect one on the machine
  of this recording; a recording of `v1.1.0` in the same place lists none either. No test compares
  that part.
- Hermes `v1.1.2` may rename a chat that opened with only a link or an ID once the agent said what
  it is about. The adapter sets the thread's title once, after the first completed run, so the
  thread keeps the first title.
- Hermes `v1.1.2` writes `"executed": false` into the result of a tool call that
  `pre_tool_call` refused. No test holds what a real model makes of it.
- `test_recording[busy_steer_global]` failed once against `v1.1.2` on a loaded machine: the last
  draft had another content than the fixture, the final message was the same. When the last piece
  of the text and its end reach Hermes' stream consumer in one drain, it sends the final message
  without a draft of the whole text (shown with Hermes' own consumer). The recording runs without the
  adapter, and a person misses nothing; the comparison of the last draft depends on the machine's
  load.

Closed: the minor of the pin update to `1c4915270ca5` (import `approval.*` and
`terminal_backends.process_registry` before the old `tools.*` names, and the old names in spec 09)
is closed without a change by D-HERMES-V1-5 (docs/decisions.d/HERMES-V1.md): upstream keeps the
old names, an older Hermes has only them, and a Fake-Hermes test shows that they give Hermes' own
objects.
