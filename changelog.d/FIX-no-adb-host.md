### Fixed

- Tooling: no test run leaves an adb server behind. `make apps-platform` runs the Android
  commands, and with them any adb command, only with `--system android`
  (`APPS_PLATFORM_SYSTEM=android`); the Android runs of `apps-platform`, `e2e-mobile` and the
  showcase capture end their adb server with `adb kill-server`, also after a failure or a SIGTERM.
  `make device-leftovers` reports leftover `adb`, `flutter_tester` and emulator processes and ends
  those a run started; `make perf`, `make terminal-stack`, the showcase capture and
  `tools/e2e/id_t16.sh` run it at their end, because Flutter's device discovery asks adb also for
  an iOS simulator.
