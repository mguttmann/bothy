# Backup and restore

Status: built (M1 to M7). Guide to [16-operations.md](../spec/16-operations.md) 8
([ADR 0058](../adr/0058-backup-with-pgbackrest-object-backup-and-restore-test.md)). Applies to
the Compose stack, the only supported way to run the database; a managed PostgreSQL service is
not available yet (section 6).

![Backup](diagrams/backup-flow.svg)

## 1. Overview

| What | How | Where to | Check |
|---|---|---|---|
| WAL continuously | pgBackRest `archive-push` from `postgres` to the repository host `backup` | repo1 local, repo2 off-site | `pgbackrest check`, alert `BothyWalArchiveStale` |
| Full and differential backup | `bothy-backupd` starts `pgbackrest backup` on schedule | repo1, repo2 | repo1: checksums per file on restore and `pgbackrest verify` in the restore test (section 4); repo2: none (section 7 item 5) |
| Logical dump | `pg_dump -Fc` | restic off-site | none; a restore by hand (5.3) is the only check (section 7 item 5) |
| Objects | restic (driver `fs`) or mirror (driver `s3`) | off-site | driver `fs`: sample in the restore test; driver `s3`: none (section 7 item 5) |
| Manifest | per run, JSON | next to the backup | comparison in the test |
| Secrets | `bothy secrets export` with age | offline with the owner | trial decryption during setup |

All schedules and retention periods are configuration values `backup.*` ([configuration.md](configuration.md)).

As built in M7-01 ([image README](../../services/server/images/bothy-postgres/README.md)): the
stanza is `bothy`; `postgres` and `backup` talk over pgBackRest TLS on port 8432 with the
certificates of `pgbackrest_tls/`. The pgBackRest TLS server in `postgres` is started again by
the entry point whenever it ends (the log of `postgres` shows `pgbackrest server ended with
status`), and the healthcheck of `postgres` turns unhealthy while it does not answer
`pgbackrest server-ping`. repo1 is the volume `pgbackrest-repo` of `backup`, encrypted
with `aes-256-cbc` and `pgbackrest_cipher_pass`. A full backup by hand:
`docker compose exec backup pgbackrest --stanza=bothy backup --type=full`; the check of the
repository: `docker compose exec backup pgbackrest --stanza=bothy verify`.

As built in M7-02 ([bothy-backupd README](../../services/server/cmd/bothy-backupd/README.md),
[16-operations.md](../spec/16-operations.md) 8.2 "As built"): `bothy-backupd` runs every kind on its
`backup.*` schedule, writes a row of `backup_runs` per run and a manifest per successful run, and
reports the metrics `bothy.backup.*` and `bothy.storage.volume.*`. One kind by hand:
`docker compose exec backup bothy-backupd backup pg_full` (also `pg_diff`, `logical`,
`objects`); exit code `0` means the run succeeded.

A failed run has `state = 'failed'` and a code in `error`, and raises the `ticket` alert
`BothyBackupRunFailed` with its kind ([alerting.md](../observability/alerting.md) 3.2). Two
codes name no failed step: `canceled` is a run that a stop of `bothy-backupd`, or Ctrl-C or
`SIGTERM` to a command run by hand, ended; the run still finishes its row and removes its files.
`interrupted` is a row whose process ended without that step (a kill, an out-of-memory stop, a
crash of the host): the next start of `bothy-backupd` closes every row that was still `running`
before it and empties the directory of the logical dump in the volume `backup-scratch`, where
such a run left its dump and the password file of `pg_dump`. Neither code raises the alert. A
start of the service treats every run from before it as ended, so run `backup` and
`restore-test` by hand with `docker compose exec` in the container of the service, not in a
second container next to it, where a run would outlive a restart of the service.

### 1.1 State of the runs

No operation of the API and no view of the admin console shows the runs yet
([16-operations.md](../spec/16-operations.md) 8.2 item 4, [PLAN](../PLAN.md) V3-19). The state of
a run is in four places:

| Place | What it says |
|---|---|
| Exit code and last line of a run by hand | `0` and `bothy-backupd: backup <kind> succeeded`, or `1` and `bothy-backupd: backup <kind>:` with the error |
| `docker compose logs backup` | one line `backup run finished` per run with its kind, state and error code; at the start `local backup only` when `backup.offsite.target` is empty |
| Metrics and alerts | `bothy.backup.*` and the alerts `BothyBackupStale`, `BothyBackupRunFailed`, `BothyWalArchiveStale`, `BothyRestoreTestStale`, `BothyRestoreTestFailed` and `BothyRestoreTestAuditChainFailed` ([alerting.md](../observability/alerting.md)); they need the profile `observability` or another telemetry backend, and without one nothing reports a failed scheduled run by itself |
| Table `backup_runs` | every run with kind, state, times, error code, manifest and, for the restore test, the result per check |

The newest runs, read in the database container:

```sh
docker compose exec -T postgres psql -U postgres -d bothy -Atc "SELECT id, kind, state, started_at, finished_at, error FROM backup_runs ORDER BY started_at DESC LIMIT 10"
```

The manifest of one run as a file, as `bothy restore finalize --relocation` reads it
([disaster-recovery.md](disaster-recovery.md) case G, [cloud-migration.md](cloud-migration.md)).
Take the `id` of the run you started by hand from the list above (its kind, `succeeded`, started
after your command) and put it in place of `<run id>`. Select the run by its `id`, not as the
newest one: a scheduled run of the same kind that finishes later would replace it, and its
manifest can differ from the backup that was restored.

```sh
docker compose exec -T postgres psql -U postgres -d bothy -Atc "SELECT manifest FROM backup_runs WHERE id = '<run id>' AND state = 'succeeded'" > manifest.json
```

## 2. Set up

1. Create the off-site target. S3: bucket with versioning and Object Lock (mode Governance or
   Compliance, period at least the larger of `backup.logical.retention` and
   `backup.objects.retention`), one key with only write and
   read for `backup`, a second one with delete only with the owner. Other kinds of target (such
   as SFTP) are not supported.
2. Put the access into `secrets/offsite/`, set `BOTHY_BACKUP_OFFSITE_TARGET`.

   As built (M7-02): only S3-compatible targets are supported (docs/decisions.d/M7-02.md D-M7-02-4).
   `BOTHY_BACKUP_OFFSITE_TARGET` (the key `backup.offsite.target`) has the form
   `s3:https://<host>[:<port>]/<bucket>[/<prefix>]`, for example
   `s3:https://s3.example.com/bothy-backup/instance-1`; `backup.offsite.region` and
   `backup.offsite.use_path_style` describe the endpoint. The bucket needs versioning and Object
   Lock with a default retention in mode Compliance of at least the larger of
   `backup.logical.retention` and `backup.objects.retention` (one bucket holds both), and
   a lifecycle rule on the whole prefix that expires noncurrent versions
   (`NoncurrentVersionExpiration`, `NoncurrentDays` at least the Object Lock period) and removes
   expired delete markers. Without that rule nothing ever leaves the bucket: on a versioned bucket
   every deletion by restic or pgBackRest, the owner's expiry in section 9 included, only adds a
   delete marker and keeps the old version (docs/decisions.d/M7-02.md D-M7-02-12).
   `secrets/offsite/` holds three files of the key of `backup`: `access_key_id`,
   `secret_access_key` and, for a private CA only, `ca.crt`. That key may list, read and write
   objects (for AWS: `s3:ListBucket`, `s3:ListBucketVersions`, `s3:GetObject`, `s3:PutObject`,
   `s3:DeleteObject` for restic's own lock files, which on a versioned bucket only adds a delete
   marker); it must not hold `s3:DeleteObjectVersion`, `s3:PutObjectRetention`,
   `s3:BypassGovernanceRetention` or bucket settings. The owner's second key, with the right to
   delete old versions, never goes into `secrets/` (section 9). The Compose file sets
   `BOTHY_PGBACKREST_REPO2=on` for `postgres` when the target is set, so `archive-push` writes
   every WAL segment into repo2 as well. While the off-site target cannot be reached,
   `archive-push` fails and PostgreSQL keeps the segments in `pg_wal` and retries
   (`BothyWalArchiveStale`); the volume `pgdata` grows until the target answers again.

3. `docker compose up -d backup`; on its first start `bothy-backupd` creates the pgBackRest stanza and
   the restic repository. It retries `stanza-create` until the database and its pgBackRest
   server answer; its log line `stanza bothy is ready` and the health check of `backup` (a TLS
   handshake with the repository host) show that the repository host is up.
4. Trigger a full backup and a restore test immediately
   ([install-compose.md](install-compose.md) 4).
5. Export the secrets bundle and try the decryption once on another device.

## 3. Manifest

Every run writes a manifest (JSON, encrypted next to the backup). Fields:

| Field | Content |
|---|---|
| `backup_id`, `kind`, `started_at`, `finished_at` | run |
| `server_version`, `schema_version` | state of the code and of the migrations |
| `instance_id`, `sync_epoch` | identity and timeline (03, `instance`) |
| `event_log.head_seq`, `event_log.min_retained_seq` | bounds of the event log |
| `audit.last_seq`, `audit.last_hash` | head of the audit chain |
| `row_counts` | rows of `event_log` and `audit_events` |
| `tables` | names of every table |
| `files.count`, `files.total_bytes` | objects according to the table `files` |
| `pgbackrest.label`, `restic.snapshot_id` | reference to the backups |
| `deletion_journal.next_number` | position of the deletion journal: the number after the newest journal object (M7-07) |

The manifest contains no contents and no secrets.

As built (M7-02, AUD srv-stats-status-19): the JSON has the schema name
`schema: backup_manifest.v2` and the fields above, nested as their names say
(`event_log.head_seq`, `audit.last_hash` as lowercase hex, `files.total_bytes`); `tables` names
every table of the schema `public` (partitions through their parent), sorted, and `row_counts`
holds an exact `count(*)` of `event_log` and `audit_events` only, the two tables the restore test
compares (section 4); all is read as `migrate.bootstrap_user` in one `READ ONLY` transaction with
`REPEATABLE READ`. Manifests of earlier runs have the schema name `backup_manifest.v1`, no
`tables`, and an exact `count(*)` of every table in `row_counts`; the restore test and
`bothy restore finalize --relocation` still read them, taking the table names from the keys of
`row_counts`. `pgbackrest.label` is the label in repo1 and is set for
`pg_full` and `pg_diff`; `restic.snapshot_id` is set for `logical` and for `objects` with the
driver `fs`. The manifest is stored in `backup_runs.manifest` and as a restic snapshot with the
tags `manifest`, `<kind>` and `<run id>` in the restic repository (off-site, or local without a
target), which restic encrypts with `restic_password`. Every string has a closed form, so
`bothy-backupd` refuses a manifest field that could carry text.

Since M7-07 every manifest also holds `deletion_journal.next_number`, read in the same snapshot
from `deletion_journal_state.next_number` ([20-privacy.md](../spec/20-privacy.md) 4.6). A restore
of the backup applies the deletion journal from that number (5.2 step 6), and the retention of the
journal keeps every object from the lowest such number of the backups that are still kept. A
manifest written before M7-07 has no such member; while such a backup is kept, the retention keeps
every journal object.

## 4. Automatic restore test

Procedure in `bothy-backupd` according to `backup.restore_test.schedule`:

1. Empty the scratch directory.
2. `pgbackrest restore` of the latest backup to `backup-scratch`, with
   `recovery_target = immediate`.
3. Start PostgreSQL in the scratch directory, Unix socket only, no TCP.
4. Checks from [16-operations.md](../spec/16-operations.md) 8.3, each with its own result.
5. Sample of the files: fetch objects from the object backup into the scratch directory and
   compare SHA-256.
6. Stop PostgreSQL, delete the scratch directory.
7. Result in `backup_runs` (kind `restore_test`, duration, result per check) and as metrics.

A failed check is a `ticket` alert (`BothyRestoreTestFailed`), a failed check of the audit chain
a `page` (`BothyRestoreTestAuditChainFailed`), and no successful test for longer than
`backup.restore_test.max_age` a `ticket` (`BothyRestoreTestStale`;
[alerting.md](../observability/alerting.md) 3.2). Apart from its row in `backup_runs`, the test
never writes to the production database.

As built (M7-03, [16-operations.md](../spec/16-operations.md) 8.3, docs/decisions.d/M7-03.md D-M7-03-1
to D-M7-03-9):

1. The scratch directory is `/var/lib/bothy-backup/restore` in the volume `backup-scratch`; every
   test empties it first and last, also after a failed or panicking check.
2. `pgbackrest --repo=1 --reset-pg1-host --pg1-path=<scratch>/pgdata --set=<label> --type=immediate
   --target-action=promote --archive-mode=off restore`, the label from the manifest of the newest
   succeeded `pg_full` or `pg_diff`; `restore_command` carries the same options, so the copy reads
   the WAL of the backup from the local repository. Then `pgbackrest --repo=1 verify`.
3. `postgres -D <scratch>/pgdata` with `listen_addresses` empty, `port=5432` (the name of the
   socket file only), `unix_socket_directories=<scratch>/socket` with mode `0700`, its own
   `pg_hba.conf` (`local all all trust`), `archive_mode=off`, `ssl=off`, no parallel query.
   `bothy-backupd` connects over the socket as `migrate.bootstrap_user`.
4. The checks run in the order of 16 8.3; each has its own result and duration in
   `backup_runs.checks` (`restore_test_checks.v1`).
5. The sampled objects come from `restic restore latest --tag objects --path <file.fs.root>` with
   one `--include` per object into `<scratch>/objects`; with the driver `s3` the file sample is
   skipped (`objects_driver_s3`).
6. The server is stopped with `SIGINT` (fast shutdown), with `SIGKILL` when the fast shutdown
   does not end in time, and the directory is emptied.
7. `backup_runs` gets the row `restore_test` (`succeeded`, or `failed` with `checks_failed` or
   `scratch_cleanup_failed`) and the metrics of 16 8.3 "As built" item 5.

By hand: `docker compose exec backup bothy-backupd restore-test` (exit `0` when no check failed),
outside the time of `backup.restore_test.schedule`: both use the same scratch directory, and only
one test per process is excluded.
The result is in the newest row of the kind `restore_test`:

```sh
docker compose exec -T postgres psql -U postgres -d bothy -Atc "SELECT state, error, checks FROM backup_runs WHERE kind = 'restore_test' ORDER BY started_at DESC LIMIT 1"
```

Not proven by this build: the duration of a restore of a production-sized database against
`dr.rto_target`.

## 5. Restore

### 5.1 Choose a point in time

| Situation | Target |
|---|---|
| Faulty change at a known time | `--type=time --target="<time shortly before>"` |
| Host lost | latest state in the off-site repository (`--type=default`) |
| Logical error, time unclear | try in scratch first (section 4 by hand) and search for the point in time |

How far back the point in time may lie depends on the repository. repo1 keeps
`backup.pg.local_retention_full` full backups and the WAL since the oldest of them. repo2, with an
off-site target, keeps every backup until the owner expires it, and `backup.pg.retention_full`
full backups after that (section 9). With the defaults and without an off-site target ("local
backup only") the window therefore starts at the newest full backup: every full backup, also one
run by hand before an upgrade ([upgrade.md](upgrade.md) 1), removes the one before it together
with its WAL. A state before that exists only as a logical backup (5.3), one per run of
`backup.logical.schedule` within `backup.logical.retention`, without the changes between two
runs. For a longer window set an off-site target or raise `backup.pg.local_retention_full`; each
further full backup needs its space and that of its WAL in the volume `pgbackrest-repo`.

The amount of that WAL depends on `backup.pg.archive_timeout` as much as on the write load:
PostgreSQL switches to a new WAL segment at the latest after this time whenever anything was
written since the last switch. An instance with little load still writes (the periodic jobs of
the worker, for example), so with the default nearly every minute sends one segment to every
repository. pgBackRest
compresses the mostly empty segments well, but their number adds to the size of the repository
and to the replay time of a restore. The value bounds the data loss under low load and serves
`dr.rpo_target`: a larger value means fewer segments and a larger possible loss. Check the size of
`pgbackrest-repo` and the replay time in the restore test before changing it.

### 5.2 PITR procedure in the Compose stack

1. Status page: create an incident; maintenance mode `server.maintenance_mode = read_only` does not help,
   because the database is replaced. Therefore: `docker compose stop api worker`
   (profile `tailscale`: `api-tailscale` instead of `api`).
2. `docker compose stop postgres`.
3. Do not delete the old data directory but rename it (copy the volume) until the
   restore is verified.
4. `docker compose run --rm --no-deps postgres pgbackrest --stanza=bothy restore --delta
   --type=time "--target=<time>" --target-action=promote` (the entry point of `bothy-postgres`
   runs `pgbackrest ...` as the database host on the volume `pgdata`; `backup` keeps running as
   the repository host). For the latest state use `--type=default` without `--target`.
5. `docker compose start postgres`; PostgreSQL replays WAL up to the target and begins a new
   timeline.
6. `docker compose run --rm restore` (the service of the profile `restore` runs
   `bothy restore finalize` with the configuration, volumes and secrets of the worker, as the
   schema owner). First it applies the deletion journal
   ([20-privacy.md](../spec/20-privacy.md) 4.6, SEC-BAK-3): every message, file and account
   deleted after the target time is deleted again through the normal deletion, also the accounts
   of deletion requests completed after the target time; an error stops the command here and it
   can run again. Then, in one transaction: new `sync_epoch`, cursors of the agents, webhooks and
   worker consumers to `head_seq`, open webhook deliveries of the old timeline ended (`dead`,
   `event_expired`), `permission_version` raised once, the next number of the
   journal stored, audit entry (03 section 6.7). It also stores the identity of the restored
   database (`instance.pg_system_identifier`, `instance.pg_timeline_id`, R-DM-50) in that
   transaction; on an error there nothing of it changes and the command can run again. It prints
   the counts per kind (`deletion journal: <n> entries read, deleted again <n> messages, <n>
   files, <n> accounts; <n> skipped, <n> refused (last owner), <n> lost; next number <n>`); `lost`
   counts journal numbers whose objects were missing (after a host loss) and now hold a
   placeholder, so a later restore to an older backup still reads the objects after them. A refused account
   is the last active owner of the restored database: after the start, make another person an
   owner and file the deletion again. It refuses with exit `1` while `api` or `worker` is
   connected (step 1 stopped them). Skipping this step is caught: a server whose
   database identity differs from the stored one stays not ready with `restore_not_finalized`,
   serves and delivers nothing and logs this step ([16-operations.md](../spec/16-operations.md) 8.4); the switch
   `database.restore_guard = off` is only for a managed failover without loss of committed
   transactions (section 6).
7. Trigger a restore test against the new state by hand.
8. With `audit.checkpoint_sink` set, move the sink before the start (section 8.1): the sink still
   holds the checkpoints signed after the target time, and `audit.chain_verify` would report
   `checkpoint_mismatch` at every run.
9. `docker compose start api worker` (profile `tailscale`: `api-tailscale` instead of `api`). Clients get `resync_required` with reason
   `epoch_changed` and reload; their outbox is kept.
10. Describe the incident with the point in time and the lost period.

### 5.3 Logical dump (other host, other major version)

Not rehearsed (plan row V3-46): no test loads the dump (section 7 item 5), and the steps are
known to be incomplete. The roles of the server, among them `bothy_owner` of step 2, are created
only by `bothy migrate up --bootstrap`, which step 1 does not let run, and the steps name no
restic command for the dump or the objects.

1. Start an empty instance with the same `BOTHY_VERSION` and the secrets bundle, do not let `migrate`
   run.
2. `pg_restore --clean --if-exists --no-owner --role=bothy_owner` from the restic snapshot.
3. Restore the objects from restic into the volume `files` (or into the bucket).
4. `bothy restore finalize`, then start and restore test. The logical restore created a new
   cluster, so without this step the server stays not ready (`restore_not_finalized`). For a
   relocation without data loss use `bothy restore finalize --relocation <manifest>` instead
   ([cloud-migration.md](cloud-migration.md) 3).

## 6. Managed PostgreSQL service

Not available: no supported deployment runs on a managed database. The setup wizard and the
Compose stack cannot use an external database, and the OpenTofu modules refuse
`database_mode = managed` (docs/DECISIONS.md D-M7-16-4, plan row V3-36). `bothy-backupd` has
no mode without pgBackRest. The items below are the plan for it.

1. The provider takes over WAL archiving and PITR; the OpenTofu module sets the retention period.
2. `bothy-backupd` runs without pgBackRest: logical dump, object backup, manifest,
   restore test (restore of the logical dump into a scratch database in the container).
3. A PITR at the provider creates a new database instance; after that, 5.2 applies from step 6.
4. Automatic failover of the provider promotes a standby and raises the timeline, which the start
   lock treats like a restore (`restore_not_finalized`). Only where the provider documents that a
   failover loses no committed transaction (synchronous replication) set
   `database.restore_guard = off`; otherwise run `bothy restore finalize` after a failover, which
   starts a new epoch, because a lost commit would let new writes reuse sequence numbers clients
   already hold ([16-operations.md](../spec/16-operations.md) 8.4). Whether a provider shows
   `pg_control_system()` and `pg_control_checkpoint()` to the application role is not checked;
   PostgreSQL 18 grants both to `PUBLIC`.

## 7. Limits

1. Data loss up to `dr.rpo_target` is possible: what was committed after the last archived WAL
   segment is missing after a host loss. Clients that already got these messages confirmed
   no longer have them in their outbox.
2. A restore of individual messages or threads does not exist. Deleted contents are
   deleted on purpose (chapter 20); a restore must not bring back deletions. Therefore
   `bothy restore finalize` applies the deletion journal (step 6 of 5.2): the account deletions of
   privacy requests completed after the target point in time and the deleted messages are deleted
   again, because the journal lies outside the restored database
   ([20-privacy.md](../spec/20-privacy.md) 4.6, R-DP-04). The manifest of every run names the
   position of the journal (section 3).
3. Not covered by the journal: a deletion whose journal object was not stored yet when the data
   was lost (the lag of the consumer `privacy.journal`; a stalled consumer
   raises the alarm of the consumer lag), after the loss of the host the journal objects written
   after the last object backup (5.3, the objects come back from restic; `restore finalize`
   reports them as `lost` and marks their numbers, so later restores read past them), and a file deleted on
   its own without its message
   (`file.delete` of an unattached upload, a replaced avatar or logo), which writes no event; such
   an upload comes back and the cleanup of never attached files removes it after
   `file.unattached_ttl`. The incident report states this.
4. A point-in-time restore from the local repository reaches back only to the oldest full backup
   kept there. After every `pg_full` and `pg_diff`, `bothy-backupd` expires repo1 down to
   `backup.pg.local_retention_full` full backups (default `1`), and pgBackRest removes an expired
   full backup together with its differential backups and the WAL before the oldest kept one.
   With the default and without an off-site target ("local backup only") the window of 5.1
   therefore starts anew with every full backup, the scheduled one and one run by hand: a time
   before the newest full backup can no longer be restored from repo1, and for such a time only
   the logical dumps within `backup.logical.retention` remain (5.3), each the state of its run.
   With an off-site target repo2 keeps the older full backups and their WAL until the owner
   expires them (section 9). Without one, raise `backup.pg.local_retention_full` for a longer
   window; every further full backup and its WAL need their space in the volume
   `pgbackrest-repo`.
5. The automatic restore test (section 4) proves the local repository only. It restores from
   repo1 and runs `pgbackrest verify` on repo1; the copy in repo2, the one a lost host is restored
   from, is never restored or verified. The logical dump is never loaded into a database, and the
   restic repository is read only for the sampled objects of the driver `fs`; with the driver
   `s3` the file sample is skipped and the test still passes. Whether these copies restore is
   known only after a restore by hand (5.3, [disaster-recovery.md](disaster-recovery.md)).

## 8. Immutable storage of the audit checkpoints

The signed checkpoints of the audit log are the only evidence against a complete rewrite
of the hash chain by the database administrators ([19-security.md](../spec/19-security.md),
SEC-AUD-2; [ADR 0021](../adr/0021-hash-chained-audit-log-separate-from-telemetry.md)). They
only help if neither the database administrators nor the administrators of the server host can change or
delete them. The server stores them at `audit.checkpoint_sink`; the target makes them immutable,
not the server.

The recommended target is an S3 bucket with Object Lock in mode Compliance. AWS describes the mode like this:
"In compliance mode, a protected object version can't be overwritten or deleted by any user,
including the root user in your AWS account." Object Lock requires versioning
(https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html, retrieved 2026-10-10
[verified]). Mode Governance is not enough here: whoever has `s3:BypassGovernanceRetention` can
delete (same source [verified]).

Set up:

1. Create the bucket in a separate account, not in the account of the off-site backup (section 2)
   and not in that of the server. Turn on versioning and Object Lock, default retention
   in mode Compliance with a period of at least `retention.audit`.
2. The access of the server may only create and read objects; deletion, changes to the retention and
   bucket settings stay with the owner.
3. Other S3-compatible storage only if its documentation proves a lock of the same strength (no
   deletion before the end of the period, not even by the administrator of the storage). Without proof the target
   counts as not immutable.

Implementation status: built with M7-22. `audit.checkpoint_sink = s3://<bucket>[/<prefix>]`
stores every checkpoint as the object `[<prefix>/]<instance_id>/<seq with 20 digits>.jws`, written
once with `If-None-Match: *` and never overwritten; the server reads the oldest version of every
key, so an overwrite that a storage lets through only adds a version that is never read. Set up
the server side with the keys of [19-security.md](../spec/19-security.md) section 16:

1. `audit.checkpoint_sink = s3://<bucket>[/<prefix>]`, for example `s3://bothy-audit` or
   `s3://audit-checkpoints.example.com/prod`.
2. `audit.checkpoint_s3_endpoint` (the endpoint of the separate account, never that of
   `file.s3.endpoint` or of the backup), `audit.checkpoint_s3_region` and
   `audit.checkpoint_s3_use_path_style`. An `http` endpoint needs an `egress.allowed_hosts` entry
   with `allow_private`.
3. The access key of item 2 above as the supplied files `audit_checkpoint_s3_access_key` and
   `audit_checkpoint_s3_secret_key` ([configuration.md](configuration.md) section 5), read through
   `audit.checkpoint_s3_access_key_ref` and `audit.checkpoint_s3_secret_key_ref`. The access needs
   `s3:PutObject`, `s3:GetObject`, `s3:GetObjectVersion`, `s3:ListBucketVersions` and
   `s3:GetBucketObjectLockConfiguration`, nothing else.
4. `bothy config check` reads the Object Lock configuration of the bucket and fails, naming
   `audit.checkpoint_sink`, unless Object Lock is enabled with a default retention in mode
   Compliance of at least `retention.audit`; Governance fails. The server start runs the same
   check and refuses to start with a failing target.

What is proven: the conformance suite, the lock check and the detection of a rewritten chain run
against the SeaweedFS test container at the version the Compose stack pins (docs/DECISIONS.md
M7-22/2). Not proven: a real cloud bucket in mode Compliance; the owner checks the first
checkpoint object of a new bucket once (`HeadObject` shows mode `COMPLIANCE` and a retain-until
date). A `file://` target stays possible and is not immutable: then the owner copies the
checkpoints with their own access into the bucket above.

Every checkpoint object stays for good. `verifyAuditChain` checks the sink from its first
checkpoint on, which names no predecessor: a lifecycle rule or a hand that removes old objects,
also after the retention period ended, makes every later check `checkpoint_invalid`. Size the
bucket for one small object per `audit.checkpoint_interval` with new rows.

### 8.1 Sink after a restore

A restore to an earlier point in time (5.2) brings back a database whose newest checkpoint is
older than the newest one of the sink, and new rows reuse the `seq` of the lost ones. The job
`audit.chain_verify` then reports `checkpoint_mismatch` at the newest checkpoint of the sink in
every run (alert `BothyAuditChainBroken`), signs nothing, and the trim of `retention.audit` stops.
The old checkpoints cannot and must not be removed. Before `docker compose start api worker`:

1. Read the newest checkpoint of the restored database:
   `docker compose exec -T postgres psql -U postgres -d bothy -Atc "SELECT max(seq) FROM audit_checkpoints"`
   (empty: none).
2. Create a new location: a new prefix in the same bucket (`s3://<bucket>/<new prefix>`) or a new
   directory for `file://`.
3. Copy every object of `[<old prefix>/]<instance_id>/` whose 20-digit name is at or below the
   seq of item 1 into `<new prefix>/<instance_id>/` with the same name and content. With none in
   item 1, copy nothing.
4. Set `audit.checkpoint_sink` to the new location and run `bothy config check`.
5. Record the old location, the target time and the seq of item 1 in the incident (5.2 item 10):
   the old location stays as evidence of the state before the restore.

After the start the job checks the restored log against the new location and signs again; a
`checkpoint_mismatch` there is a real break (alerting runbook `BothyAuditChainBroken`). A test
holds this path (`TestRestoreBreaksTheChainUntilTheSinkMoves`). The server does not do it by
itself: a signed rollback marker in the sink is not built.

## 9. Off-site expiry by the owner

`bothy-backupd` never deletes anything in the off-site bucket: its key in `secrets/offsite/`
cannot remove a stored version (R-OP-09), and it runs `pgbackrest expire` on repo1 only. Old
backups in the bucket stay until the owner removes them with the separate key that may delete
versions after the Object Lock period:

1. Keep the owner's key outside the stack, for example on the owner's device; never place it
   under `secrets/`.
2. Copy it for the run into a temporary directory with the same three file names as
   `secrets/offsite/` (`access_key_id`, `secret_access_key`, optional `ca.crt`), readable by the
   user `999`, and mount it read-only:
   `docker compose run --rm -v /path/to/owner-key:/run/offsite-admin:ro backup bothy-backupd expire --offsite --credentials /run/offsite-admin`.
3. The command runs `pgbackrest expire` on repo2 keeping `backup.pg.retention_full` full
   backups, and `restic forget --prune` for the snapshots of `logical` older than
   `backup.logical.retention`, of `objects` older than `backup.objects.retention` and of the
   manifests older than the larger of both. On the versioned bucket these deletions only add
   delete markers: the forgotten files become noncurrent versions, and the lifecycle rule of
   section 2 removes them `NoncurrentDays` later, once the Object Lock no longer holds them. So
   off-site data lives up to its retention plus `NoncurrentDays`; the command does not delete
   versions itself. Exit code `0` means every step succeeded, not that space was freed; the
   bucket's version listing shows when the rule has run.
4. Remove the temporary copy of the key afterwards.

The object mirror of the driver `s3` (below `<prefix>/objects/`) tries each list, head, get and
put again when it fails with a network error, `408`, `429` or a `5xx`, a bounded number of times
with a doubling pause (the values `attempts` and `firstBackoff` in
`services/server/internal/status/adapters/s3mirror/mirror.go`). An object that still cannot be copied is skipped and the pass goes on
with the next key; the run then ends `failed` with the code `s3_mirror_objects_failed_<n>` (`n`
objects not copied), and the next run tries them again. A list page that still fails ends the run
with `s3_mirror_failed`. The mirror keeps objects deleted from the
file bucket as current versions; the owner deletes them by hand with the same key, and the rule of
section 2 removes the old versions `NoncurrentDays` later.
