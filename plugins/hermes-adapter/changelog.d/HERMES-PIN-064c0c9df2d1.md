### Changed

- Tested against Hermes Agent `v1.1.0` (commit `064c0c9df2d1`, new pin). The adapter's runtime
  code is unchanged and it still runs with the older releases. Three changes of Hermes show in a
  thread: the default of `hooks.output_spill.max_chars` is ten times as large, so the first run of
  a long thread carries more older messages; the notice after a turn lost in a crash is worded
  without a cause; and a scheduled job that only messages the person is not saved when Hermes
  wants to ask for it after the turn, also when the person asked for the job. The README names the
  setting (`cron_create` in `command_allowlist`) that saves such jobs as before.
- `hermes-compat` accepts an older Hermes that lacks a parameter the adapter never passes
  (D-HERMES-PIN-064c0c9df2d1-1).
