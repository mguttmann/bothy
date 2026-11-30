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
- `TestEndAfterWriteKeepsTheFirstEnd` would only fail at the testkit context deadline if the
  loop condition `s.ended == nil` of `endAfterWrite` were dropped (red team of f7d0c3789).
- `asWindowsUser` (`test/platform/os_test.go`) ends with `exit $r.ExitCode`, which is 0 when
  `Start-Process -Credential` failed: a check that expects the session user to be refused then
  fails falsely (TM-T29 (i) in run 46280925654), a check that expects success passes without
  having run. V1-13/19 removed the known cause (a stale password); the script itself still cannot
  tell a failed logon from success.
- On a real Windows host an operator who deletes a session user while the service control
  manager still holds its profile cannot delete the profile before a restart either, and HD9
  refuses the start while that home is open (fail closed); the suite removes the profile entry
  instead (V1-13/20). The operator documentation does not say so yet (red team of 232c79f78).
- `host-platform.yml` does not run the platform suite for a pull request that changes
  `services/host/test/platform` or `internal/hostos`; the move of TM-T24 to `bothy-s-kim` ran on
  Windows only before the merge (red team of 232c79f78).
- `clearKeptHome` (`test/platform/os_test.go`) only logs an entry of a kept home it cannot
  remove, so a kept account can start the next test with that entry; no such error has appeared
  in a run yet (CodeRabbit on #1816).
- `TestPipeWaitsForTheNextClientBetweenAccepts` keeps the first connection open, so on the old
  code its second dial meets a busy instance and fails only after `testkit.Patience`; closing the
  first connection before the second dial would fail at once with the error of run 46345351097
  (red team of 961c1370e).
- The comment of `winpipe.(*Listener).Accept` still says "a fresh instance"; since V1-13/25 it is
  mostly the instance `prepareNext` created (red team of 961c1370e).
- `config.keepOwner` needs SeRestorePrivilege when the replaced configuration belongs to SYSTEM,
  TrustedInstaller or another account; `session-user add` and `remove` then fail and leave the old
  file. `install` always gives it Administrators (red team of e201e43f7).
