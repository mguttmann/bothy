# Open minors of computer use (CU)

Collected minors without a reproduced harm; the next run in this area reads and takes them along.

- Review of the helper connection fixes (2026-11-26):
    - `services/host/internal/computer/requirementformat_test.go` checks the source text only; a
      Windows test with a real certificate would check `signerSubjectIs` itself.
    - The ACL of `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\LogonUI\SessionData`
      (users read, administrators and SYSTEM write, seen on a Windows 11 test machine) has no test.
    - The MSI action `StartComputerHelper` has no rollback action: after a later rollback the started
      helper keeps running.
    - On an MSI upgrade a running helper is not stopped before its file is replaced; the start action
      then meets the old helper's single-instance lock (Restart Manager decides).
    - `note()` in `pipe_channel.cpp` looks up the folder on every line (only at channel changes).
    - No Windows test runs the peer rule across accounts (service account against a person's process);
      the three cross-account defects of 26.11. were found live only.
- FIX-windows-data-dir (review of 3825c8bd7, 26.11.):
    - A failed copy of the old data folder (`legacy_data_dir::Migrate` returns `kFailed`) is not
      logged; path_provider then creates the empty new folder and the copy is never tried again.
    - `SanitizedDirectoryName` trims ASCII white space only; Dart's `trimRight` in path_provider also
      trims Unicode white space (only matters for a brand name ending in such a character).
    - `BRANDING_APP_NAME_W` with non-ASCII characters depends on MSVC's source character set (no
      `/utf-8`), while `Runner.rc` reads its narrow name as UTF-8; the two folder names could differ.
- (26.11., review b4151427e) `start-computer-helper.sh`: no test for the exit 1 path (bootstrap keeps failing, service gone); the `kickstart -k` fallback keeps the loaded plist definition.
- (26.11., review b4151427e) macOS permission item: during a running action the pane opens only after the action; `CGRequestScreenCaptureAccess` and the pane can show two dialogs at once.
- (26.11., review of the duplicate-helper fix) `start-computer-helper.sh` matches `ps` `comm`, which is argv[0], not the real executable: a helper started by hand with a relative path or through a symlink is not ended (the `open` and launchd starts are). The comment, README and spec say "exact path".
- (26.11., review of the duplicate-helper fix) The fake `ps` and `_alive` in `test_hostdist_helper.py` use `kill -0`, which also succeeds for a zombie not yet reaped by launchd; a theoretical flake under heavy load (not seen in 9 runs).
- (27.11., red team of the CU branch) `actions.go` `input` with quick discards the result of
  `s.sleep(min(settle, quickPause))`: when the session ends within those 50 ms, the item is still
  reported ok.
- (27.11., red team of the CU branch) `console_windows.go` `sessionDataOwner`: the fallback through
  `LoggedOnUserSID` is not checked against a stale subkey of a reused session id; a Windows test
  would show it.
- (27.11., review of the helper job fix) `host-platform.yml`, Windows helper job: the helper the
  install started is found by name only; a check of its path (`$started.Path`) would log whether
  it runs from Program Files.
- (27.11., review of the server suite fixes) `services/server/test/canary/scenario_terminal.go`: the
  canary step of computer use drives only refusal paths; no computer session opens or carries data
  in the canary run (the content proof stays with CU-T18). A canary computer session needs a fake
  desktop helper.
- (27.11., same review) The comment of `fakehost.DialStream` names the M1-67 rule as "dials out of
  _test.go files"; the rule is about gateway dials through the harness, and these streams are no
  gateway streams.
- (27.11., review of the probe pipe fix) `tools/ci/computer_probe.py` `PipeEndpoint`: the helper
  starts before `ConnectNamedPipe`; a helper that connects first makes Windows answer
  `ERROR_PIPE_CONNECTED` (535), which the probe reports as "the helper did not connect". Treat
  winerror 535 as connected (not reproduced).
- (27.11., review of the Sonar fix round) `services/host/cmd/bothy-host/computer_test.go`: the
  doctor check with computer use on stats the real helper path of the test machine; with an
  installed helper it would run `TrustedPath` with a nil resolver.
- (27.11., same review) `services/host/internal/computer/actions_test.go`: the zoom of an unknown
  scale ID asserts only that it is not ok, not its code.
- (27.11., same review) `plugins/claude-code-runner/tests/unit/test_computer.py`
  `test_a_request_link_is_not_followed`: the fixed wait before the "not answered" check can only
  let the test pass wrongly on a slow machine, never fail it.
- (28.11., red team of FIX-CU-BLACK-CAPTURE) The bound of 8 Desktop Duplication frames
  (`kMaxDuplicationFrames`) is a fixed value in code that D-CU-02-19 does not list yet.
- (28.11., red team of FIX-CU-BLACK-CAPTURE) Only the core loop has a test; that the frame lambda in
  `capturer.cpp` releases a pointer-only frame and its resource is proven on a real desktop only.
- (28.11., red team of FIX-CU-BLACK-CAPTURE) A driver whose first frame has `LastPresentTime` 0 but a
  valid image would cost one 500 ms wait on a still desktop and end in GDI (not seen).
- (28.11., red team of FIX-CU-BLACK-CAPTURE) The comment in `duplication.hpp` mentions four monitors;
  whether the monitor count matters is unproven, only the pointer-only first frame is.
- (28.11., review of FIX-CU-HELPER-NO-ICON) The settings window opens at every login for every
  account of the machine that never switched on (machine Run key, `/Library/LaunchAgents`), not
  only for the owner; on a shared computer the other persons see it each time.
- (28.11., same review) The reopen path on macOS (Finder or Spotlight against the helper launchd
  started) is shown in CI only for a helper started with `open -n`; one manual try on the owner's
  Mac would show it for the LaunchAgent case.
- (28.11., same review) `doctor` prints "open Computer Helper" also when the helper is not installed.
- (28.11., same review) At a start by the installer `SetForegroundWindow` and `NSApp.activate()`
  may leave the settings window behind others.
- (28.11., same review) `visible_windows_windows` in `tools/ci/computer_probe.py` calls `user32`
  without `argtypes`; an HWND above 2^31 would raise.
- (28.11., red team of FIX-CU-HELPER-NO-ICON) macOS: while a helper started by hand runs, the LaunchAgent's own start
  ends at once and launchd restarts it about every 10 s (silent, `KeepAlive`).
- (28.11., same red team) That Spotlight finds the installed bundle is seen on one Mac
  (`mdfind` lists it), not as a search in the Spotlight window.
- (28.11., same red team) Spec 27 section 15 has no CU-T row for R-CU-13; the tests exist (Swift,
  C++ core, CI probe window checks).
- (28.11., delta red team of FIX-CU-HELPER-NO-ICON) That the injection marker reaches the switch's
  click handler end to end (`eventSourceUserData` in `NSApp.currentEvent`, `GetMessageExtraInfo()`)
  is proven by reading and the core tests only; no CI check clicks the switch with injected input.
- (28.11., same delta red team) Windows settings window: Enter and Esc send `IDOK` and `IDCANCEL`,
  which `settings_proc` does not handle, so they do nothing (the comment in `win32.hpp` names them).
- FIX-CU-MONITOR (review of 1052d2242, 28.11.):
    - macOS lists no minimized windows and reports a frontmost app without a window on screen as
      `hidden`, Windows reports `minimized` with the monitor (D-FIX-CU-MONITOR-9); the Accessibility
      API could tell minimized windows on macOS too.
    - At an older helper `screens` answers `os_refused`, whose help text names the operating system;
      a code of its own would tell the agent that the helper is older.
    - The fake helper of `rig_test.go` sends no `view` with a refusal; no host test that the probe
      under a lock still recognizes a new helper.
    - The automatic `screens` of `open_session` counts in `action_count` of the chip.
    - Chapter 27 15 has no CU-T row for the overview, the choice and the pin (the tests exist);
      27 10.3 does not repeat "overview first".
    - No host test of its own for `screensOn` after a `screens` that met a locked screen (the C1 test
      covers the retry).
    - No test checks that the image after the quiet wait of CU-speed-2 carries `screen` or that a pin
      holds across a `wait` (red team r3; correct by the one `capture` path).
- FIX-CU-MONITOR (delta red team of the review fixes, 28.11.):
    - The fixtures still use well-known app names for the four-monitor case (`server_test.go`,
      `test_controller.cpp`, `screen-vectors.json`); neutral names would do.
    - `sendResult` still drops a `cu_result` that `frame.NewResult` refuses for another reason than
      its length (no real helper produces one); the `os_refused` fallback could cover every error.
    - Chapter 27 (frame table and 6.5) does not state that `screen.count` equals the monitors of
      `screens` in one `cu_result`, which `frame` now checks.
    - The Win32 shift of a minimized window's restored frame from workspace to screen coordinates
      is read only; no test covers `capturer.cpp`.
- FIX-CU-MONITOR (delta red team of round 3, 28.11.):
    - C1 logs the action name as `code` for a result that keeps the action's text before a lost
      overview (`server.go` `callTool`), as `batch` already does; the kept text still has its
      `image:` line although the image is dropped.
- FIX-CU-MONITOR (delta red team of round 4, 28.11.):
    - Windows `Controller::send` ignores the result of sending the reduced `done` and still
      reports its image, unlike the last line, which reports a failed write; harmless, because the
      transport reports the broken channel anyway.
    - Chapter 27 9.4 (row `done`) names `seq`, `screen` and `view` for the last refusal but not
      `op` and the empty `app` that go with it.
- FIX-CU-MONITOR (CodeRabbit on 8df18c75b, 29.11.):
    - Chapter 27 9.4 (row `done`) allows `view` only when the request asked with `view`, but the op
      `screens` carries no such flag and both helpers answer it with `view`, which the host needs;
      the row should state that exception.
    - The helpers update the monitor shown last at every `done`, a `position` answer included, so
      a `position` while the frontmost window is visible on another monitor moves the fallback
      for a later minimized window there although no image showed it (D-FIX-CU-MONITOR-5);
      only an image result should set it.
    - Windows `do`: the `view` of the answer is read before the input runs and the app after it,
      so a click that brings a window on another monitor to the front names the new app with the
      old monitor; the view should be read after the input.
- FIX-CU-ENABLE-PROOF (review of 1c22d9921, 30.11.):
    - A switch-off at the machine while the host service is unreachable, then a rewritten
      `state.json` and a restart of the helper before it reconnects: the host's stale record
      sends `enable` and the helper obeys its file. Needs both conditions at once; written down in
      FIX-CU-ENABLE-PROOF/2 and T-CU-06.
    - Version skew: a new helper cannot connect to an older host (strict `hello` decoding of
      `stored_on`); host and helper ship in one package.
    - `computer enable` leaves the grants file written when the restart fails (exit 1); the
      request then applies at the next start of the host service.
    - Windows: the helper opens the grants file with `FILE_SHARE_READ` only, so the command's
      rename can fail for a moment with a sharing violation.
    - `computer_probe.py`: `result.check("enable", True)` always passes, and `switch_on` drops
      the frames before the state that says on.
    - The Linux test backend ignores the administrator's grants file.
- FIX-CU-ENABLE-PROOF (red team of 3df32ddf9, 30.11.):
    - A process of the console user can write a generation of `MaxInt64` into `state.json`; since
      the CodeRabbit round `computer enable` then fails with exit 1 instead of writing a wrong
      request, but the administrator's way stays blocked until the record is repaired. Bound the
      generations of `hello`.
    - `computer enable` before the helper ever connected to the new host service, with an old
      state file that says on at a higher generation: the helper takes the lower generation of
      the request; after an earlier remote disable the server keeps the desktop unlisted. Way out:
      `disable`, then `enable`; not documented.
    - A request for an account that never connects is not logged anywhere, the command still
      reports success (typos).
    - T-CU-06 should name a Windows account in the Administrators group with the default UAC as one
      that can use the administrator's way (UAC is no security boundary).
- FIX-CU-ENABLE-PROOF (CodeRabbit on 6084003d0, 30.11.):
    - Two overlapping `bothy-host computer` runs read the same grants file and the later write
      wins; a lock across processes around read and write is missing (administrator only).
    - An administrator's request for a helper that is already on in its process keeps the
      helper's lower generation instead of the request's.
    - An older helper (without `stored_on`) gets no `enable`, so the doctor's administrator hint
      does not help it; host and helper ship in one package.
- FIX-CU-ENABLE-PROOF (delta red team of 9c8453b9a, 30.11.):
    - No test in the repository holds the order of a hello decision against `DisableSwitch`
      under the enablement lock, nor `recordState` of a replaced connection.
    - Spec 27 section 4 item 1 does not say that a remote disable counts pending administrator
      requests as applied (ruling /2 does).
    - `mirrorHello` and `DisableSwitch` write under the enablement lock without a write deadline.
- FIX-CU-ENABLE-PROOF (CodeRabbit on 86926bb97, 30.11.):
    - An administrator's request counts as applied when the hello decides it; if the `enable`
      cannot be written, the helper reconnects with its file off and the request is lost until a
      new `computer enable`.
- FIX-CU-ENABLE-PROOF (delta red team of 614edf6bd, 30.11.):
    - `takeState` holds the enablement lock while ending a session (drain and report), so a
      remote disable or a new hello waits that long.
    - Comments and the host README still say "next to the configuration file" where the grants
      file is at the fixed folder of the default configuration file.
    - `computer_probe.py` checks its deadline only between frames (at most about twice
      `ANSWER_WAIT`).
- FIX-CU-ENABLE-PROOF (CodeRabbit on 2b5ccdae0, 30.11.):
    - A failed save of the record is retried only at the next use of the record; a restart of the
      host service before that loses the change (a remote disable then still holds on the
      server and in the helper, which received it).
- FIX-CU-ENABLE-PROOF (delta red team of fe6fde246, 30.11.):
    - Changes taken while the record file cannot be read (a remote disable, a click, applied
      requests) live in memory only; when the file reads again, `load` replaces them with the file.
    - An administrator's request for a helper already on at a remotely disabled generation records
      "on by admin" at that generation; the next reconnect gets `disable` (fails safe).
    - `takeState` takes a switch-on into the mirror that the record refused because of `disabled`;
      the server refuses a session at that generation.
    - Account names that differ only in case share one record entry; on Linux they would be two
      accounts (only the test backend runs there).
- FIX-CU-ENABLE-PROOF (delta red team of 693a6efa1, 30.11.):
    - Two spellings with the same generation (only from a hand-edited grants file) are chosen
      arbitrarily by all three readers.
    - The case-insensitive comparison differs: C++ folds ASCII only, Go and Swift fold Unicode
      differently (a mismatch leaves the helper off).
- FIX-CU-ENABLE-PROOF (CodeRabbit on 17c8d1e1e, 1.12.):
    - The C++ helper folds only ASCII when it matches account names of requests; a non-ASCII name
      that differs only in case finds no request there although the host service matches it
      (the helper stays off).
    - A pending remote disable (record or grants file unreadable) lives in memory only; a restart of
      the host service before it is applied loses it on the host (the server keeps its disabled
      generation).
    - While a remote disable is pending (record or grants file unreadable) no click switches on;
      it applies once both files read again (needs a broken permission of an admin folder).
    - While a remote disable is pending, a click reported by a connected helper still sets the
      mirror on (not the record); the next hello switches it off again. `Snapshot` does not apply
      a pending disable.
- CU-09 review (2026-12-02):
    - `ComputerTools._bridge` holds one lock for all runs while a run's `bothy-computer-mcp`
      starts (at most `hermes_adapter.computer_request_timeout`); the first call of another run
      and `end_run` wait meanwhile. A lock per run would remove the wait.
    - The switch of the thread's Hermes session by a compression in the middle of a turn
      (`_compression_tip` in `platform.py`) is run against the pinned Hermes only as the API
      probe of `tests/fake_hermes/test_computer_use.py`, not with a real compression.
    - `ServerPlatform.computer_tool` (platform, thread, `session_id`, compression tip) has no test
      in the repo; the red team's probe with stubbed Hermes modules showed every refusal and the
      compression case (2026-12-02). A Fake-Hermes test with a subagent and a second thread would
      hold it.
    - Hermes' fallback paths may write a raw tool result with its image: the gateway transcript
      write when the agent did not persist (`gateway/run_turn_persistence.py`) and the spool of a
      broken session database (`gateway/shutdown_flush.py`); the adapter removes nothing there.
    - The sweep of left request folders runs only with `hermes_adapter.computer_use` on; folders a
      crash left stay when the key is switched off afterwards (their attach tokens are single use
      and short-lived).
    - ADR 0079 (consequences) still names the Hermes adapter as a later ticket; the ADR is history.
    - After a compression `computer_tool` sets the thread's new session but leaves `_parents[thread]`
      on the old parent; a `bind` run that compresses and then calls a computer tool could report
      `bind_failed` `session_missing` (red team round 2, not reproduced end to end). Set
      `_parents[thread]` to the recorded session first.
    - `test_an_answer_that_is_no_json_is_a_failure_not_a_refusal` (`sdk/python/tests/test_computer.py`)
      also passes on the code before the fix of `server_call`; no test throws a `ValueError` from
      `call_detailed` and expects `request_failed` through `RequestFolder` (red team round 6).
- Seen on a macOS host on 2026-12-03: the computer helper reads the accessibility permission
  (TCC) only when it starts. After the owner granted it, the helper went on reporting it as
  missing until it was restarted (`launchctl kickstart -k` of its launch agent); the helper
  could check the permission again before an action, or the host could restart it.
- CU-speed-3 (review of 9db24546d, 11.12.):
    - The Hermes adapter's prompt (`bothy_hermes_adapter/computer.py`) still asks for
      `bothy_computer_done` at the end, while the shared tool text says the session ends by itself;
      whether the adapter's end of C1 gives it the time to close is not shown.
    - The runner lists the desktops before every host turn a person triggered, also one that
      needs no desktop (one server call, at most 2 s).
    - Only the success path of the runner's desktop list is tested (not refusal, timeout,
      non-person trigger).
    - `keepGrid` decodes a screenshot (2 to 38 ms) before its result is sent.
    - A reference image of another size (another monitor) counts as a change, so such a wait
      can end 300 ms after its first look; D-CU-speed-3-5 does not name the monitor case.
    - Spec 10.1 and D-CU-speed-3-3 state CLI behaviour (`alwaysLoad`, the signal sequence) read
      in the CLI's code without a retrieval date.
    - The integration test of a host-reported `done` does not tie the close of C1 to the audit
      end to end (the chain is covered by its parts: C1 close, host done, server audit).
- (11.12., review of a42f9eb94, `until_change`) A page that paints within about 150 ms of the last
  input of a batch is already the first look of a `wait` with `until_change`, so the wait runs to
  `duration_ms` (measured: 4.01 s for 4000 against 0.41 s for the plain wait); the image is right.
  Watch the timing file (D-CU-speed-3-4) for such waits before changing the rule.
- (11.12., same review) No test pins the reset of `inputSince` in `keepGrid`: a standalone `wait`
  with `until_change` after an action that returned an image would run to its limit without it.
- (11.12., same review) `TestWaitUntilChange` checks the member left out at an older host only for a
  single `wait`, not for a `batch` item (same `prepare` path).
- (11.12., red team of fccb01b14) The Hermes adapter's `computer_tools.json` offers `until_change`
  to the model whatever `bothy-computer-mcp` binary Hermes runs; an older binary answers it with
  `invalid_action` (the same holds for `monitor`). Update the binary with the copy.
- (11.12., same red team, not reproduced) A `wait` with `until_change` ends 300 ms after the first
  change; a large change of the old page after the first look (a suggestion menu that closes
  slowly) could count as that change while the new page still loads. Watch the timing file.
- (11.12., review and red team of 59e492e4a, FIX-CU-HELPER-CRASH) `Restarter`: a loss of the
  helper between `Connected()` and the end of the loop (`running` still set) is dropped; the
  helper then waits for the next login. Only a helper that ends right after connecting hits it.
- (11.12., same) `computer_helper_restart` `result=ok` means `schtasks` accepted the run, not that
  the helper started; the next `computer_helper_connected` shows that. Spec 27 9.2 and the
  changelog could say so.
- (11.12., same) A logoff counts as a loss: the attempts after it find nobody at the console and
  use up the hour's cap (decided in FIX-CU-HELPER-CRASH/2).
- (11.12., same) `bothy-host.wxs` has no rollback action for `RegisterHelperStartTask`: an
  aborted install leaves the task (overwritten at the next install), an aborted uninstall loses it.
- (11.12., same) The wiring EventGone to `Restarter` and `startHelperTask` in
  `cmd/bothy-host/computer.go` has no test of its own, only the live check on the owner's Windows
  computer.
- (11.12., same) Spec 27 9.3 (install, places) does not name the scheduled task
  `\bothy-host\computer-helper-start`; `docs/security/threat-model.md` does not name the new path
  (the service account may run one fixed task as the system account).
- (11.12., same) No CI step installs the MSI with `ADDLOCAL=ComputerHelper` on a machine without
  bothy-host (first install); `host-platform.yml` installs without the feature first.
- (11.12., delta red team of 62bdc9c3f) `test_the_msi_registers_the_restart_task_of_the_host_service`
  checks the text of `Get-ServiceSid`, not the derivation; a check of the known SID of `bothy-host`
  (S-1-5-80-1849796343-...) against the algorithm would pin it.
- (11.12., CodeRabbit on PR #1885, CU-speed-3, not reproduced) The runner names the timing log under
  the provisional background session ID; when `_take_session_id` renames that folder, C1 cannot open
  the file and only the timing lines of that run are lost (the server still serves).
- (11.12., same) `TestRunWritesTheTimingLog` looks for `417` and `233` in the whole log, so a
  timestamp or `duration_ms` holding those digits fails it without a leak; check the argument
  members only.
- (11.12., same) `quiet.go`: when a look differs below the tolerance the result carries the newest
  image with the older reference grid, which `keepGrid` keeps as the next baseline.
- (11.12., same) `helper-start-task.ps1 -Remove` ignores a failed `DeleteTask` and the MSI action
  has `Return="ignore"`; a leftover task is not reported.
- (11.12., same, not reproduced, older than CU-speed-3) The host closes the data stream before it
  reports `computer.ended`; the relay can end the session `connection_lost` first and the server then
  drops the later `done` with its counts and apps. The close at the end of a turn uses the same path
  as `bothy_computer_done`; reconcile a late host report or order the close after the report.
- (11.12., CI of PR #1885) In background mode (the operator's `runner.launch_mode`) `alwaysLoad`
  has no effect with CLI 2.1.332 and 2.1.337: the session connects `bothy_computer` after its first
  request and defers the tool, so the `ToolSearch` round of D-CU-speed-3-1 stays there. Look for a
  lever (a later CLI, a setting of the background session) and switch the probe to `_check_loaded`.
