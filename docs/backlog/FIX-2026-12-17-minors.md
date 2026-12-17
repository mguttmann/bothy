# Open minors of the fixes of 2026-12-17

Collected minors without a fix from the reviews and red teams of the pull requests of
2026-12-17 (GO-2026-7051, precompiled Claude Code builds in the runner's contract tests, the CI
fixes); the next run in the same area reads and takes them along.

Go modules and toolchain (FIX-MAIN-OSV-1217):

- `docs/decisions.d/FIX-MAIN-OSV-1217.md` FMO7051/1 names the `golang.org/x` modules of
  `go.mod`, not `golang.org/x/term` (v0.47.0 to v0.49.0 in `go.sum` only).
- The ruling ids use the prefix `FMO7051/n`, the earlier FIX-MAIN-OSV-1111 uses `FMO/n`.
- GO-2026-7052 of the same advisory run is not mentioned in the fragments.
- ADR 0005 still names Go 1.27.2 as the example toolchain.

Real-CLI contract tests (FIX-RUNNER-PRECOMPILED-CLI):

- `plugins/claude-code-runner/README.md` "Following new Claude Code versions": the sentence that
  a lost schema member or a changed status or command state value fails holds for a precompiled
  build only for members and values the recorded turn writes; it does not point to "Not covered"
  of `docs/decisions.d/FIX-RUNNER-PRECOMPILED-CLI.md`.
- `docs/decisions.d/FIX-RUNNER-CONTRACT-TOLERANT.md`: the open minor on `workflow_progress` and
  `owned_by_subagent` does not say that only the precompiled path holds them now.
- The warning text is now "recorded names the runner does not read"; an operator filter on the
  old text "task types the runner does not map" would need the new one (none known).
- The README's contract subset command names `tests/real_cli/test_send_guard.py`.
- `tests/real_cli/record.py` `Cli.close()` waits with a timeout but does not end a CLI that
  hangs after its stdin closed; it now runs in every contract run against a precompiled build
  (no hang seen).
- `record.UNREAD_GONE` also applies on the source-build path (ruling 3); no source build after
  2.1.337 exists.
- On the precompiled path, generic recorded names (`type`, `status`, `uuid`) are held only by
  their presence anywhere in the file; the fresh turn covers the members it writes.

CI fixes (FIX-MAIN-FLUTTER-ACTION-1217):

- `changelog.d/FIX-MAIN-FLUTTER-ACTION-1217.md` says the `windows-2025` image lacks `unzip`;
  upstream says Git for Windows no longer ships it, and the image is `windows-2025-vs2026`.
- `test/appsworld/scenarios_api.go` (around the redelivery check) backdates `created_at` by the
  database's `now()` and compares it with the world's fixed clock (2026-10-13): since
  2026-10-17 the check is always true and no longer proves that a redelivery moves `created_at`
  (same class as `TestListEventsResync`; fix: pass `w.Clk.Now().Add(-96*time.Hour)`).
- The comment in `test_hosted_turns.py` names the write order of `materialize.py`; the test
  waits for both files, so only the comment would go stale.
- One full run of `tests/scenarios/test_hosted_turns.py` failed once in eleven local runs (about
  30 seconds, under parallel load of other test runs, failing test not captured); not reproduced.
