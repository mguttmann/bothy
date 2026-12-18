### Changed

- CI: a pull request or build branch that changes only the Hermes adapter (with its rulings and
  minors) runs the new job `test (Hermes adapter)` instead of `test (SDKs and plugins)`,
  `test (adapters end to end)` and `test (tools)`; the gates, the deny list, `sonar` and `ci-ok`
  run as on every change, and the merge queue and `main` still run every job. `test (tools)` is
  now a job of the plan, which lists it for every other change.
