# Open minors of FIX-no-adb-host

Collected minors without a reproduced harm; the next run in this area reads and takes them along.

- Review of 2026-12-09:
    - `tools/e2e/mobile_e2e.py` asks `host.port_free` (a `bind`) whether an adb server ran before
      the run; a port in TIME_WAIT reads as taken, so no `adb kill-server` is queued. The leftover
      check still ends the server through its working directory; `connect_ex` as in
      `device_leftovers.adb_server_listening` would be exact.
    - `apps_platform.py --system android` ends the adb server also when it stops before
      `android_ready` restarted it (no device, two devices), so a server that ran before such a run
      ends too.
    - `tools/ci/tests/test_device_leftovers.py` runs two checks against the real process table with
      the kill on; they use pytest's process group, which under `make -j` is make's.
    - `device_leftovers.processes` measures `now` after `ps` and `etime` has whole seconds, so a
      process started up to about two seconds before `--since` counts as started in the run (it
      must still be in the run's group or tree to be ended).
    - `device_leftovers.tool_of` splits the command line at spaces; an SDK path with a space is not
      recognised (only a missing report).
- Delta review of 2026-12-09 (make perf):
    - In the phone step of `make perf` the result of the `EXIT` trap sets the exit code under
      `bash -e`: a process of the run that survives the kill, or a failing `uv run`, turns a green
      step red (and an exit 3 into 1); not documented.
    - `since=$(date +%s)` has whole seconds; with the rounding of `etime` a process started just
      before the step counts as the step's (it must still be in the repository tree or the group).
    - `test_perf_ends_the_adb_server_its_phone_step_started` runs the real check with the kill on
      against the host's process table, as the two real-process tests of `test_device_leftovers`.
- Red team of 2026-12-09:
    - `tools/e2e/mobile_e2e.py` turns SIGTERM into `SystemExit` but does not end the running
      `e2e.sh` tree (patrol, adb) as `apps_platform.py` does; an adb command of that tree after the
      teardown could start a new server. Traced in the code only.
- Delta red team of 2026-12-09:
    - `terminal_stack.py`, `capture.py` and `id_t16.sh` report a process of the run that survives
      the kill (`device_leftovers.check` returns 1) only in the output; the run stays green.
    - `docs/quality/gates.md` does not name the leftover check of `make terminal-stack`.
    - `make e2e-desktop` and `make perf-desktop` run no leftover check; only an `E2E_DEVICE` set to a
      simulator or emulator id (not a documented use) would ask adb.
    - `terminal_stack.py` restores the old signal handlers before the leftover check, so a second
      SIGTERM during the check ends the run without it.
