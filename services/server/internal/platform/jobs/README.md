# Package `platform/jobs`

Status: built (M1-14). Normative are [02-architecture.md](../../../../../docs/spec/02-architecture.md)
"Background jobs (River)", "Roles of a process", "What never happens in a transaction",
"Panics", "Start" and "Shutdown" (R-AR-09), [upgrade.md](../../../../../docs/operations/upgrade.md)
rule M11 and ADR 0007 rule 8; where this file differs, the chapter wins.

## Purpose

The only package of the server that imports River (`github.com/riverqueue/river`,
`riverdriver/riverpgxv5`, `rivermigrate`; MPL-2.0). The architecture gate enforces it: the vendor
group `river` of `architecture/modules.yaml` is open to `platform-jobs` alone. Nothing of River
appears in the exported API, so a breaking change of River (0.x) touches this package only.

## Code

| File | Content |
|---|---|
| `args.go` | `Args`, `Job`, `Handler`, `HandlerOptions`, the queue names, `ValidateArgsType` |
| `registry.go` | `Registry`, `NewRegistry`, `Register`, `AddPeriodic`, `PeriodicJob`, `ArgTypes` |
| `worker.go` | the wrapper around every handler: span, panic, cancellation, retry rule, the log line of a failed attempt |
| `riverlog.go` | the handler of River's logger (section "Logs") |
| `runtime.go` | `Config`, `ValidateSchema`, `Role`, `Runtime` (`New`, `Inserter`, `Start`, `Stop`, `Failed`), `Inserter`, `InsertOptions`, `InsertResult` |
| `insert.go` | `InsertTx` in the ambient transaction and the checks all three operations share |
| `unique.go` | `InsertUniqueTx` (River unique jobs by args and state), `PendingTx` and `LatestPendingTx` |
| `migrate.go` | `Migrate`, `MigrationStatus`, `ValidateMigrations`, `CheckEmbeddedMigrations` |
| `jobstest/` | test helper: River's migrations on a `pgtest` database |
| `internal/fakemodule/` | stand-in module with the test arguments and handlers |

## Roles

| Role | River client | Runs jobs | Periodic jobs, leader election, maintenance |
|---|---|---|---|
| `api` | insert-only (`Workers`, no `Queues`), never started | no | no |
| `worker` | full client, started | yes | yes |
| `all` | one full client, started | yes | yes |

Every role builds the same `Registry` in `internal/wire`, so an api process accepts exactly the
kinds a worker runs. A worker whose registry is still empty does not start River (River refuses a
client without workers, and there is nothing to run). The first handler is
`sync.partition_maintenance` (M1-16). `Registry.Periodic` and `Registry.Queue` report what was
registered, for the tests of `internal/wire`.

At the start of `bothy serve` every role checks that River's migrations in `jobs.schema` are
complete (`ValidateMigrations`); otherwise the start ends with the hint to run
`bothy migrate up`. When the River client of a started runtime stops on its own, `Failed`
delivers an error and `internal/wire` ends the process with exit code 1 (02 "Health").

## Queues

| Queue | Content | Parallelism |
|---|---|---|
| `default` | short domain jobs | `jobs.queue.default.max_workers` |
| `files` | scan, thumbnails | `jobs.queue.files.max_workers` |
| `files_text` | transcription, text extraction | `jobs.queue.files_text.max_workers` |
| `delivery` | webhooks, desktop hints, the window, flush and badge jobs of push | `jobs.queue.delivery.max_workers` |
| `push` | the provider sends of push (`notify.push_send`) | `jobs.queue.push.max_workers` |
| `maintenance` | cleanup, partitions, checks | `jobs.queue.maintenance.max_workers` |
| `privacy` | export and erasure | `jobs.queue.privacy.max_workers` |

`HandlerOptions.Queue` empty means `default`; any other name fails `Register`.

The queues of a process share its connection pool (`database.max_conns`). A handler holds a
connection only inside its units of work, River one for `LISTEN` and others for the moment it
fetches and completes jobs, so the sum of the `max_workers` values may be larger than the pool,
and no cross-check compares the two: it would refuse configurations that work. When more units
of work run at once than the pool has connections, the others wait up to
`database.acquire_timeout`; a unit that gets none fails its attempt, and River retries the job.
A pool that stays exhausted shows in `bothy.db.pool.connections` (state `acquired` at `max`):
raise `database.max_conns` of that process or lower the workers of the busiest queue
(docs/spec/16-operations.md section 13).

## Maintenance mode (M7-08)

`Config.Maintenance` (`internal/wire.MaintenanceJobs` with `server.maintenance_mode = read_only`,
02 12.2, ADR 0065 item 4) limits a working role: River fetches only from `Maintenance.Queues`
(`delivery`, `push`, `maintenance`), registers only the periodic jobs of `Maintenance.Kinds` (none of
them is periodic) and runs only those kinds, with `txn.WithWriteInMaintenance` on their context. A
job of another kind that a fetched queue holds returns River's snooze for `Maintenance.Pause`
(`server.maintenance_retry_after`), which keeps its attempts, so a restart without the mode runs
it as before. Tests: `TestMaintenance_WorkerHoldsOtherKinds`, `TestMaintenance_ConfigRefuses`.

## Rules for job authors

1. Arguments are a struct whose exported fields are only `ids.ID`, `[]ids.ID` or `int64`; an empty
   struct is allowed. Strings, byte slices, maps, interfaces, pointers, nested structs and
   unexported fields fail `Register` (`ValidateArgsType`), so a bad type stops the start. Every ID
   must be a real UUIDv7: arguments that do not survive River's JSON encoding (a zero `ids.ID`)
   fail `InsertTx` and `AddPeriodic`.
2. `Kind()` returns `<module>.<name>` in lower case with underscores (`files.scan`), where
   `<module>` is the module of the argument type's package (the segment after `/internal/`).
   Each kind is registered once.
3. Insert with `Inserter.InsertTx` inside a unit of work, in the work phase (or a rights phase):
   the job becomes visible with the commit and vanishes with a rollback. Outside a unit, in the
   phases `sync` and `audit`, for an unregistered kind or arguments of another type the insert is
   an internal error.
4. State that must exist once per key (an open window, a throttle) is a unique job (M3-19):
   `Inserter.InsertUniqueTx` inserts unless a job of the same kind with equal arguments stands in
   a state that is not finalized (`available`, `pending`, `retryable`, `running`, `scheduled`);
   then it returns `Inserted = false` and the `ScheduledAt` of the standing job. Equal arguments
   are the fields tagged `river:"unique"` when the argument type tags any field, else all fields
   (River's unique jobs by args); queue and time do not count. `Inserter.PendingTx` reads that
   standing job (its `ScheduledAt`, `ok = false` for none) in the ambient transaction with the
   same comparison. `Inserter.LatestPendingTx` reads the latest such job compared on the named
   JSON fields only, for marker jobs that carry their own end time (M3-19). All have the checks of
   `InsertTx` (unit of work, phase, kind, type).
5. `Work` is idempotent, passes its context on and returns `ctx.Err()` when the context ends.
   `nil` marks the job as done; the wrapper turns a `nil` after the end of the context into
   `ctx.Err()`, because a swallowed cancellation would mark an unfinished job as done.
6. A panic is caught: the job is recorded with the error `jobs: job <kind> panicked` (never the
   panic value or the arguments) and retried, the process keeps running. The log line
   `job panicked` carries `bothy.job.kind` and `error.type=panic`.
7. Chapters with their own retry rule set `HandlerOptions.NextRetry` (pause after an attempt) and
   `MaxAttempts`. `HandlerOptions.Timeout` sets River's job timeout of a kind; zero keeps the
   default below. A handler that bounds its own work sets `HandlerOptions.SelfBound` to that bound
   instead (`files.scan` with `file.scan.timeout`, `files.extract_text` with
   `search.extract.timeout`, `files.transcribe` with `voice.transcription_timeout`, `status.probe`
   with `status.check_interval`, `retention.<class>` with `retention.job_interval`): River's
   timeout of the kind becomes that bound plus `RescueHorizon` (one hour, River's rescue of stuck
   jobs below), so River never cuts an attempt or the unit of work that records its result. A
   negative value of either, or both set, fails `Register`: River's "no timeout" makes its rescuer
   skip the job, and a row whose worker died during an attempt (killed, out of memory, host down)
   stayed `running` for good (#1179). Now River's rescuer puts such a row back for its next
   attempt once the attempt is older than the timeout of its kind and at least one hour
   (`TestSelfBound_RescuedAfterWorkerDeath`).
8. Periodic jobs (`Registry.AddPeriodic`) need a registered kind and a positive interval; only the
   leader among the workers inserts them. River keeps the schedule in the memory of the leader
   (the durable schedule of a periodic job ID needs River Pro): a new leader (every start of a
   worker that wins the election) counts each interval from its start, so a kind without
   `RunOnStart` would not run while workers restart more often than its interval. Every periodic
   job of the server therefore sets `RunOnStart` (jobs are idempotent, rule 5); a new leader runs
   each once at its start (`internal/wire` `TestWirePeriodicJobsRunOnStart`, #1371).

## Spans

Every attempt runs inside the CONSUMER span `job <bothy.job.kind>` with `bothy.job.kind` and
`bothy.outcome`: `completed` (nil), `cancelled` (the context was canceled with a cancellation
error, at shutdown or by a cancellation of the job), `failed` (any other error, River's job
timeout, which uses up an attempt, or a panic) or `snoozed` (the handler returned `jobs.Snooze`:
River runs the job again after the pause, without using up an attempt and without the line of a
failed attempt; `files.thumbnail` snoozes while every image slot of the process is taken). The
tracer is the global provider's unless `New` gets one.

## Metrics (M1-68)

Every attempt records `bothy.job.duration` with `bothy.job.kind` (the kinds registered at start)
and `bothy.outcome` (`completed`, `failed`, `cancelled`, `snoozed`, as on the span).
A runtime that works jobs (roles `worker` and `all`) observes `bothy.job.queue` from `Start` to
`Stop`: a grouped count over River's job table in the states `available`, `scheduled` and
`retryable`, 0 for a registered kind without waiting jobs. The callback never queries the
database (17 rule 4): it observes the last count and starts the next one in the background,
bounded by `database.statement_timeout` (`Config.StatementTimeout`), so each collection shows the
count made after the previous one. A failed count writes `job queue count failed` (Warn, with
`error.type`) and drops the last count, so the next collection observes no point instead of an old
value (#1367, `TestJobsMetrics_QueueCountNeverBlocksCollection`). A failed last attempt, after which River discards
the job, also counts `bothy.job.discarded` with `bothy.job.kind`; every series of it starts at 0,
and the alert `BothyJobFinallyFailed` reads it for `privacy.erase`, `instance.key_rotation` and
`sync.partition_maintenance` (AUD-PKG-R2-owner-server, `TestJobsMetrics_DiscardedOnLastFailedAttempt`).
`Config.MeterProvider` nil means the global provider.

## Logs

A failed attempt writes `job attempt failed` with `bothy.job.kind` and `error.type` (the SQLSTATE
of a database error, `timeout`, `canceled` or the kind of a `kernel/errs` error), never the error
text or the arguments: Warn while River retries, Error for the last attempt, after which River
discards the job. A panic writes `job panicked` instead (rule 6); a cancelled attempt writes
nothing. River's own lines go through `riverlog.go`: its Info lines (producer counts, maintenance
runs, a job that errored) reach the server logger at Debug, its Warn and Error lines keep their
level; River's `job_kind` becomes `bothy.job.kind`, and its other attributes are dropped like
every attribute outside the catalogue (signals.md "Logs"). Tests: `TestWorker_LogsFailedAttempt`,
`TestRiverLogger_RoutineLinesAtDebug`, `TestOutcomeOf_TimeoutIsFailed`.

## Shutdown

`Stop` stops River with `SoftStopTimeout = shutdown.jobs_soft_timeout`: producers stop fetching,
running jobs may finish; after the soft timeout River cancels the contexts of the jobs still
running. A job cancelled this way returns an error, and River 0.49.0 puts it back as `available`
without counting the attempt, so the next worker runs it again (`JobSetStateInterrupted` for a
soft-stopped job in [internal/jobexecutor/job_executor.go](https://github.com/riverqueue/river/blob/v0.49.0/internal/jobexecutor/job_executor.go),
retrieved 2026-10-13). `internal/wire` registers two stop
steps in phase `jobs`: the soft stop with the budget `shutdown.jobs_soft_timeout`, then the wait
for the cancelled jobs within what `shutdown.total_timeout` leaves after the fixed budgets of the
role; without such a rest there is no second step.

## Migrations

`Migrate(ctx, ownerPool, schema)` runs in `bothy migrate up` before goose (upgrade.md M11):
under a session advisory lock (polled like goose's lock, so a concurrent run waits instead of ending after `migrate.lock_timeout`) it creates `jobs.schema` if needed, takes it away from `PUBLIC`,
grants `bothy_app` `USAGE` on it and, through default privileges of `bothy_owner` and grants on
what exists, `SELECT, INSERT, UPDATE, DELETE` on tables, `USAGE, SELECT` on sequences and
`EXECUTE` on functions; then `rivermigrate` migrates up with `Config.Schema = jobs.schema`. A
second run changes nothing. The lock holds one connection while River migrates on others, so `Migrate`
refuses a pool below two connections (`database.max_conns`); so does `New` for `worker` and `all`,
whose client holds one connection for LISTEN. River waits for a connection without a deadline,
so a smaller pool would hang instead of failing. The schema name reaches the statements only through
`set_config('bothy.jobs_schema', ...)` and `format('%I')`. `MigrationStatus` (for
`bothy migrate status`) only reads; `CheckEmbeddedMigrations` (for `bothy migrate validate`) needs
no database. `jobs.schema` must be an unquoted lower-case identifier, not `public`, not
`information_schema` and not starting with `pg_` (`ValidateSchema`, cross-check `jobs_schema`).
Reserved words are allowed, because River quotes the schema in every statement.

## River defaults

Pinned River version: v0.49.0. These defaults of that version stay in force (02 "Rules for jobs"
rule 5); a job with another need sets a named value of its chapter. Sources, retrieved
2026-10-13: the `...Default` constants in [client.go](https://github.com/riverqueue/river/blob/v0.49.0/client.go),
[internal/maintenance](https://github.com/riverqueue/river/blob/v0.49.0/internal/maintenance) (`JobSchedulerIntervalDefault`,
`JobRescuerRescueAfterDefault`) and the retention defaults of `riversharedmaintenance` in
[rivershared/riversharedmaintenance](https://github.com/riverqueue/river/blob/v0.49.0/rivershared/riversharedmaintenance):

| Setting | Default |
|---|---|
| job timeout (`JobTimeout`) | 1 minute |
| fetch poll interval (`FetchPollInterval`), used when LISTEN/NOTIFY is quiet | 1 second |
| fetch cooldown (`FetchCooldown`) | 100 milliseconds |
| maximum attempts (`MaxAttempts`) | 25 |
| retry backoff (`DefaultClientRetryPolicy`) | about attempt^4 seconds with jitter |
| scheduler interval (scheduled and retryable jobs become available) | 5 seconds |
| rescue of stuck jobs (`RescueStuckJobsAfter`) | 1 hour |
| retention of completed and cancelled jobs | 24 hours |
| retention of discarded jobs | 7 days |

One default is off: the nightly reindexer (`ReindexerSchedule = NeverSchedule`). `bothy_app`
owns no index of River, so a `REINDEX` could only fail (docs/DECISIONS.md M1-14/7).
