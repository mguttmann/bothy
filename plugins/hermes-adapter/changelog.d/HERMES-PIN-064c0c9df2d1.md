### Changed

- Tested against Hermes Agent `v1.1.0` (commit `064c0c9df2d1`, new pin). The adapter
  still runs with the older releases. Three changes of Hermes show in a
  thread: the default of `hooks.output_spill.max_chars` is ten times as large, so the first run of
  a long thread carries more older messages; the notice after a turn lost in a crash is worded
  without a cause; and a scheduled job that only messages the person is not saved when Hermes
  wants to ask for it after the turn, also when the person asked for the job. The README names the
  setting (`cron_create` in `command_allowlist`) that saves such jobs as before.
- `hermes-compat` accepts an older Hermes that lacks a parameter the adapter never passes
  (D-HERMES-PIN-064c0c9df2d1-1).

### Fixed

- When two approvals of a thread waited at the same time (for example of two delegated tasks), the
  answer to one card could settle the other request, and one of the cards could not be answered.
  Each answer now goes to the request its card shows, and the run waits until every open card is
  answered or given up by Hermes. A typed answer refuses all open approvals.
- A stop while an approval card is open reaches Hermes also after an earlier card of the run was
  answered. Before, the run showed as cancelled while the allowed command ran to its end.
