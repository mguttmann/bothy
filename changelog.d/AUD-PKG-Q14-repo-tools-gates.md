### Changed

- `make migrations-lint` checks every new migration against the expand rules of the upgrade
  guide: no drops, type changes or renames of existing tables, no `NOT NULL` column without a
  default, indexes only `CONCURRENTLY` and one per file, new constraints `NOT VALID`; a
  deliberate contract step names its rule and reason in a marker line.
- `make sql-visibility` requires the visibility predicate in every `UNION` branch and on the
  content table it filters.
- The SonarQube sync no longer tries to make the gate the organization default on SonarQube
  Cloud and lists the gaps of a run in the GitHub job summary.
- The ScanCode exceptions name the reviewed files instead of whole trees, and the license gate
  refuses a pattern over a whole top-level tree.

### Fixed

- Loops in `make fmt-check`, `lint`, `typecheck` and `test` stop at the first failing project
  also in a shell without errexit.
