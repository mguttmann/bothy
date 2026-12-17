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
- During the resend loop of a finish the server does not store, the turn keeps its slot of
  `runner.max_parallel_runs` and its thread lock; a server that refuses one body with `5xx` for
  good holds a slot per such run until a restart. Releasing slot and locks after
  `finish_not_stored` and keeping only the record would free them (review of 8d63fee5d).
- `_finish_again` calls `finishRun` past the run handle, so the handle stays "pending" after a
  stored resend and the SDK may send the end once more (an existing behaviour; `retry_finish`
  of the handle would avoid it).
- The files a keeper writes (`cli`, `exit`, `fed`, `keeper`) carry `format`, but the runner reads
  them without checking it; only the launch spec and the turn record are checked.
- A cached trash check result can be stale for up to ten intervals after an uncommitted edit of a
  tracked file (documented; the move itself checks again).

Left as minors in the review of pull request 1834 (CodeRabbit):

- The poll of a turn's stream right after lines stays on the event loop (`streamreader.py`,
  `items`), bounded by `_LOOP_READ`; moving it to a thread left a `ps` process behind at the
  end of an adopted turn's follow in `test_the_end_of_a_hosting_runner_keeps_an_adopted_turn_that_works`.
- `HostedHandler._write` releases its lock when the waiting task is cancelled while the
  rebuild thread still runs; a second rebuild could overlap it.
- `provision.py`: a failed write of the pending entry keeps it in memory, and a cleanup that
  could not remove the empty target still forgets the entry.
- The trash check cache does not follow a `.git` file that points to a metadata folder inside
  the workspace (the ten-interval fallback still rechecks).
- `interview.Estimate` sums cost amounts without an overflow bound (also on the answered path).
- A start after a crash while the server is still down can lose the decided end of an own run
  (`adoption_run_unreadable`).
- A hosted run whose end the server has not stored when the renewal reaches its latest point
  (the agent counts as busy until then) loses that end: the new connection does not resend it,
  and the leftover record is not repeated (26 3.2 item 5).
- The renewal gate opens before `Adapter.stop` of the old connection ends; a waiting prepare can
  wake in that time, and the adapter's close cancels its start.
- A network error in the retry window of "Try again" clears the remembered reason, so the next
  "Try again" reports the old reason at once.
- 01 6.9 could name the runner's restart as a second trigger of a new attempt besides
  `runner.provision_retry_after`; the ten-interval bound of the trash check cache is a fixed
  value, not a configuration key.

Left as minors in the review of pull request 1892 (CodeRabbit), for the next run in
`tests/real_cli/record.py`:

- `turn_changes` collects the members of a task's `usage` across `task_progress` and
  `task_notification` together, so a member that a newer CLI drops from only one of the two
  (such as `total_tokens` of the notification, whose usage the runner keeps) is not reported as a
  loss. Tracking the members per subtype would report it; the pinned recording has the member in
  both.
- The member sets are unions per message type, so a member that one message of a type drops while
  another message of that type keeps it (such as `description` of a workflow `task_started`, which
  the runner uses as the step title) is not reported as a loss. Comparing corresponding messages
  would report it.
