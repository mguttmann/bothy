### Changed

- CI: the tests of the SDKs and plugins run in parallel jobs instead of one of 85 to 104 minutes.
  The suite of the Hermes adapter runs in three shards (`tools/ci/py_shards.py`), whose merged
  coverage `test (Hermes adapter coverage)` checks, also in the lane of the adapter;
  `test (SDKs and plugins)` runs the Claude Code runner beside the other projects. The same tests
  and thresholds as before; `make test` still runs everything in one command.
- The Fake-Hermes tests of the Hermes adapter wait about 20 seconds less per gateway start and
  stop.
