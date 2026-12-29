# Module `cloud`

Status: the switch cloud or local built (CA-17); accounts, usage, cloud sessions, log, wishes and the report of the services built (CA-18).
The normative source is [docs/spec/28-cloud-agents.md](../../../../docs/spec/28-cloud-agents.md) sections 16 and 17, for the module boundaries [02-architecture.md](../../../../docs/spec/02-architecture.md); if this file differs, the chapters apply.

## Purpose

Where a new agent session works, and what the owner sees and wishes about the cloud: accounts, sessions, log, limits. The module starts, stops and changes nothing outside the database.

## Code

- `cloud.go`: the ports `Places`, `Overview` and `Reports` with their DTOs.
- `domain/` (pure): `place.go` (`Resolve`: thread, then channel, then default), `states.go` (the states of a cloud session, chapter 28 section 10), `values.go` (forms of a secret, plausible times).
- `app/`: `Service` implements the three ports. Every use case calls `authorize` first and writes the audit entry of its change in the same unit of work.
- `adapters/postgres/`: queries, `sqlcgen/`, `Repository` and `Retention`.
- `adapters/httpapi/`: the strict-server handlers.
- `internal/wire/module_cloud.go` builds the module after runs and agents and binds the facts it needs from chat, identity, runs and agents.

## Port (root package `internal/cloud`)

- Inbound: `Places`, `Overview`, `Reports`.
- Emits in-tx events: none.
- Subscribes to in-tx events: none.
- Implements source ports and cross-cutting ports: `kernel/retention.Participant`.

## Retention

`adapters/postgres.Retention` is a participant of the job `retention.ops` with the period `retention.cloud`: usage by its hour, sessions by their last report, log entries by their time.

## Tests

`domain/` and `adapters/postgres/` next to the code, `services/server/migrations/cloud_agents_test.go` for the migration on a filled database, `services/server/test/cloud/` for every route through the assembled server.

## Dependencies

May use the ports of these modules: none.

Reason: `internal/wire` binds the few facts about threads, runs and sessions (D-CA-18-1).

In addition, for all modules: `internal/kernel`; `internal/platform` and `api/` only in `adapters/`.
Checked by go-arch-lint (ADR 0008).

## Tables

`cloud_settings`, `cloud_places`, `cloud_accounts`, `cloud_account_usage`, `cloud_sessions`, `cloud_log_entries`.

Only this module writes and reads these tables by SQL (03-data-model.md, principle 12).

## Actions (05-actions.md)

`cloud.place.read`, `cloud.place.set`, `cloud.run_place.read`, `cloud.settings.read`, `cloud.settings.set`, `cloud.account.read`, `cloud.account.pause`, `cloud.session.read`, `cloud.session.stop`, `cloud.session.answer`, `cloud.log.read`, `cloud.report.submit`, `cloud.run.read`.

## Events and WebSocket ops

- Durable: none.
- Ephemeral: none.
- WebSocket ops (client to server): none.
