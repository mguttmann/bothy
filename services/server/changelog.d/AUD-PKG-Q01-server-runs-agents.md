### Fixed

- Deleting the message that triggered a run stops that run as a stop by the person who deleted it:
  a queued run ends `cancelled` with `user_cancelled` at once instead of starting on a withdrawn
  request, and a running or waiting run gets `run.cancel_requested` naming that person.
- `run.wake.create`, `run.wake.recover`, `run.wake.fire` and `run.wake.cancel` write an audit entry
  for every authorized call: answers without effect are audited with `no_change: true`, and the
  repetition of a refused outage is audited as a refusal again.
- `GET /api/v1/runs/{run_id}/context` of a command, interaction or wake run answers `409 conflict`
  with reason `trigger_kind_without_context` instead of `500 internal_error`, and logs at Info
  instead of Error.
- With separate api and worker roles the end of a closed gateway connection is written into
  `gateway_presence` at once, so a hint decided right after the close goes to the push route
  instead of the closed connection.
- A change of a built-in agent (billing mode, credential holder, tool class, host) and the listed
  form of `setAllAgentsBillingMode` lock the agent and its runner in ascending id up front, so
  they no longer form a lock cycle with the presence flush that only the deadlock retry broke.
- Validation errors of agents name the field codes of the contract: an unknown key of
  `operator_config` is `unknown_member` instead of `unknown_key`, and a value outside its pattern
  (`adapter_kind`, `operator_config.default_model`, a session model or currency, a consumer name)
  is `pattern_mismatch` instead of `pattern`.
- A private agent template that the start skips is logged with its folder name and, when it is
  invalid, every finding as file and rule; a folder whose files cannot be read is logged as
  `template_unreadable` with the class of the error instead of `template_invalid`, and a file
  larger than any text a definition allows is refused without reading it.

### Added

- `AgentRuntimeStatus.degraded_reasons`: while an agent is `degraded`, the heartbeat answer,
  `getAgent`, `listAgents` and `agent.updated` carry the codes of `details.degraded_reasons` of
  its last heartbeat, which the server stored but never delivered.
- A failed read of the gauges `bothy.run.active` and `bothy.run.wake.pending` logs a warning at most
  once a minute instead of dropping the points silently.
- A stored interaction, component or wake-up condition that does not decode answers
  `500 internal_error` instead of an empty object, and a wake-up whose id collides with another is
  an error instead of a repeated request.
- A repeated stop of a running or waiting run (the button, `/stop`, a revocation, a read-only
  channel) no longer sends the agent a second `run.cancel_requested` and schedules no second
  timeout; the first request is stored on the run (migrations 00128 and 00129).
- A run with a stop request can no longer wait for input (`awaitRunInput` answers
  `409 invalid_state_transition`), and its end stores the reason of the request even when the
  adapter reports another cancel reason.
- `runs.stall_check` keeps going when one run fails: the stall marking runs even when the
  heartbeat read fails, and every failure is reported at the end.
- `runs.stall_check` does the work of a lost deadline job: overdue stop requests, queued runs past
  `run.queued_max_age`, held invocations past their release, wake-ups past their deadline and due
  wake-ups of a free thread. An old `runs.wake_due` job of a moved wake-up no longer schedules
  another one.
- A disagreement between the trigger decision of runs and `agent.invoke` or `command.invoke` is
  counted in `bothy.authz.errors` (`trigger_decision_mismatch`, `command_decision_mismatch`), so
  the alert `BothyAuthzError` fires instead of only an error log line.
