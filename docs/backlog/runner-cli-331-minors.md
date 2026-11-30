# Minors of the runner fix for equal times and partial releases (#1790)

Collected, not fixed on their own; the next run in `plugins/claude-code-runner` (background mode)
reads and takes them along.

- A runner killed while it writes `bg/supervisor.json` may leave the record missing; the next
  runner takes the still running supervisor for a foreign one (`background_supervisor_foreign`,
  09 18.2) and launches no background session until the supervisor ends when idle (red team of 0eb1afad8).
- `World.until` (`tests/scenarios/conftest.py`) could list the bg folder in its diagnostics; the
  CI log of run 45611811948 did not name the leftover file (red team of 0eb1afad8).

Added by the audit package Q19 (2026-11-30, docs/decisions.d/AUD-PKG-Q19-runner.md):

- `search.assist_requested` could carry `reason_max_chars` (an optional member of
  `SearchAssistRequestedPayload` in `docs/api/openapi.yaml`); the runner would then cut reasons at
  that value with 200 as the fallback, instead of its copy `REASON_MAX_CHARS` (AUD-Q19/8, #854).
- The heartbeat could report the runner's revision as a member of its own in `details.adapter`
  instead of build metadata of `version` (a contract change, AUD-Q19/14).
- The description of `AgentDefinitionSettings.model` in `docs/api/openapi.yaml` still says "the
  pattern of `default_model`" without the selector `[...]` (AUD-Q19/10); the schema has no pattern.
- A runner restart while the server is still down at adoption (`adoption_run_unreadable`) can still
  lose a decided end; `run_finished` is logged also when the finish loop ends because the adapter
  closed; launch files of an unknown format are refused only through the record's check
  (AUD-Q19/1, AUD-Q19/3).
- `ui.new_project_wait` (2 minutes) is shorter than `runner.provision_retry_after` (5 minutes), so
  "Try again" right after a failure can still end before the runner's next attempt; a failure of
  `bindProject` on a retry fails on the old reason at once (AUD-Q19/9).
