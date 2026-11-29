# Minors of V1-13 (platform runs of the host service)

Collected, not fixed on their own; the next run in `services/host/test/platform` reads and takes
them along.

- `removeWindowsService` (`test/platform/os_test.go`) only logs when a service is still installed
  after its delete; the next `install` then fails with its own message. Failing the test there
  would name the cause one step earlier.
- golangci-lint with `--build-tags platform` reports G204 on the `exec.CommandContext` of
  `stageUnixImpostor` (moved, not new); `make lint` does not lint the platform tag.
- `TestSudoProbeMatchesSudo` cannot catch a regression on a host without passwordless sudo (both
  answers are "no" there); it does on the hosted runners and on hosts with such a rule.
- The `OVERLAPPED` of `connectOnce` lies on the goroutine stack while `ConnectNamedPipe` is
  pending (`internal/winpipe/pipe_windows.go`, shared by the local channel and the confirmation
  endpoint);
  a stack shrink between the wait and `CancelIoEx` could leave a closed listener's `Accept`
  waiting. Not reproduced; a heap-allocated `Overlapped` and event would remove the window.
- In `winpipe` a real error of `WaitForMultipleObjects` is reported as `net.ErrClosed`.
- D-M2-42-29 (`docs/decisions.d/M2-42.md`) could point to V1-13/9 and AUD-misc-misc-01, which
  now carry its state.
- `localchan.WithCreator` recognises an owner only at the start of the SDDL (`O:`); an SDDL with
  `G:` before `O:` would get a second owner. No caller passes one today (both start with `D:P`).
- The error texts of the Windows pipes carry two prefixes ("localchan: winpipe: ..."), and the
  no-listener test of `internal/session` (`listener_test.go`) allows `winpipe` by the name of the
  package only (red team of 2f9d650c5).
- `computermcp` `endAfterWrite` drops frames that arrive before the end, also a `cu_state stopped`
  with a reason of its own; then the close reason or `connection_lost` wins (review of 766d3e96b).
- In `TestPlatform_TMT29k` the subtests call helpers of the world that fail the parent test
  (`subtest may have called FailNow on a parent test`, run 46160323416) when an opening fails;
  the failure itself shows, its message is the testing package's.
- `UnixProbe.IntegrityProtectionOff` (`internal/hostos/os_darwin.go`) looks for "status:
  disabled" only; a custom SIP configuration ("unknown (Custom Configuration)" with "Debugging
  Restrictions: disabled") allows the attach without a warning (red team of e6c462b8b).
- `docs/decisions.d/AUD-misc-misc-01.md` says the locked Windows profiles are "open with a
  ticket of its own" without naming the ticket, and its next line ("Either the profiles ... or
  the system drive") is partly overtaken by run 46164562499 (red team of f7d0c3789).
- `TestEndAfterWriteKeepsTheFirstEnd` would only fail at the testkit context deadline if the
  loop condition `s.ended == nil` of `endAfterWrite` were dropped (red team of f7d0c3789).
- The 30-second `DeleteProfile` retry of V1-13/15 stays although run 46164562499 shows it does
  not unload the profiles; it lengthens each failing Windows cleanup (red team of f7d0c3789).
