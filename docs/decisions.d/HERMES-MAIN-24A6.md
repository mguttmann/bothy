# HERMES-MAIN-24A6 Hermes adapter on Hermes Agent main 24a63fc31

Owner decision of 2027-01-02: an installation moves from `v1.1.1` to the upstream main commit
`24a63fc31eb8`, 93 commits after `v1.1.3`, instead of to that release. The adapter needs no change:
every internal it uses resolves, and of 1354 tests of its suite against that commit 1350 passed on
macOS. The other four failed in the tests themselves.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-HERMES-MAIN-24A6-1 | 2027-01-02 | The pin stays on the newest release (D-HERMES-V1-1). A main commit is checked with `hermes-compat` against a checkout of it, and the report names the commit. | The pin and its recording follow releases, and the check before a switch does not depend on the pin. |
| D-HERMES-MAIN-24A6-2 | 2027-01-02 | Against a Hermes other than the pin, `test_tool_class_table_covers_pinned_toolsets` fails only for a toolset the table does not name, as the test of the top-level modules does. Against the pin both lists must be equal. | `24a63fc31eb8` no longer has the toolset `hermes-sms`, which `v1.1.2` has. A name too many in the table has no effect; a missing one counts as `host`. |
| D-HERMES-MAIN-24A6-3 | 2027-01-02 | The control socket of `test_gateway.py` ignores an `OSError` of `shutdown` in its cleanup. | macOS refuses `shutdown` on a listening socket, so three tests failed there after their checks had passed; Linux needs the call to wake `accept`. |
