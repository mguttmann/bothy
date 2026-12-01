### Added

- Turn records and launch files carry a format version; a runner leaves a record of an unknown
  (newer) format untouched and logs `turn_record_format_unknown` instead of guessing.
- The start line `runner_started` names the Git revision of the package, and the heartbeat reports
  it as build metadata of `details.adapter.version` (`0.0.0+<revision>`), so runners of different
  states can be told apart at the server.

### Changed

- The runner pins its interpreter in `.python-version` (Python 3.14); a host that starts it with
  `uv run --offline` needs that interpreter installed.
- CI runs all free level-one contract checks of the real Claude CLI (version, `--help` flags,
  error texts, stream fields, the version probe, `check-config` and the named pipe against the
  stand-in), not only the background subset.
- The sweep of the state folder runs over every state root, also `hosted/*`, at start and once a
  day; it removes old lock files whose lock is free, old temporary files of `bg/supervisor.json`
  and what a crash in the middle of a clone left, and `trash.json` forgets results the server
  stored.
- An idle bound folder keeps its trash check without starting git until its Git state changes or
  ten check intervals passed.

### Fixed

- A run's end that the server did not store during a longer outage is sent again until stored,
  and its turn record is kept, so a restarted runner of the own agent repeats it with the same
  costs once the server answers (a hosted agent's run is not repeated, 26 3.2 item 5).
- Renewing a hosted agent's token waits until none of the agent's turns runs, at most until an
  eighth of the token's lifetime is left (a turn still running then is cancelled as before), and
  a new run of the agent waits during the call that fetches the next token.
- The interview builder no longer drops a draft that breaks only a definition rule: it sends it
  with its costs, and the server answers at once with field errors or `builder_invalid` instead
  of `builder_timeout`.
- Staging and hashing of reply attachments, the write of downloads, the rebuild of a hosted
  agent's folders, the sweeps and the stream polls after an idle wait run in worker threads, so a
  large attachment no longer stalls the streams, heartbeats and connections of other runs.
- A built-in agent's `settings.model` accepts the CLI notation with a selector, such as
  `claude-opus-5-5[1m]`.
