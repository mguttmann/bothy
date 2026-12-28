# Disaster recovery

Status: built (M1 to M7). Runbook for [16-operations.md](../spec/16-operations.md) 9. Targets:
`dr.rpo_target` (largest data loss) and `dr.rto_target` (time until operation resumes). The
automatic restore test measures the duration on every run.

## 1. Be prepared

| Item | Where | Check |
|---|---|---|
| Secrets bundle (age), current | offline with the owner, separate from the off-site target | test decryption after every change |
| Private age key of the owner | second place (for example a password manager with emergency access) | yearly |
| Off-site access for reading | in the secrets bundle | a restore by hand from repo2 and restic ([backup-restore.md](backup-restore.md) 7 item 5); the restore test reads only its sample of objects from there |
| Configuration (`.env`, overlays, OpenTofu variables) | repository of the instance operator | on every change |
| External alert path | Alertmanager `external-oncall`, watchdog | the watchdog heartbeat arrives |
| This runbook offline | copy next to the secrets bundle | yearly |

## 2. Decision tree

1. Is the host reachable and the volume `pgdata` readable? No: case B.
2. Is data wrong (deleted, damaged) and is the time of the error known? Yes: case A.
3. Have keys leaked? Yes: case D or E, then check whether A or B is needed.
4. Is the off-site target missing? Case C.

## 3. Cases

### Case A: wrong data, healthy host

1. Create an incident on the status page.
2. Determine the point in time: audit log (`audit.read`), logs, trace of the faulty request.
3. PITR according to [backup-restore.md](backup-restore.md) 5.2.
4. After the start: update the status page, inform the affected people (lost period).

### Case B: host lost

Not rehearsed: no test and no recorded run restores a new host from repo2 and restic, and the
steps below are known to be incomplete (plan row V3-46). Known gaps: `backup` waits for a
healthy `postgres` (`depends_on` in `compose.yaml`), so step 3 starts the database before the
restore, while `pgbackrest restore` needs a stopped server; whether the restore finds the
backups of repo2 while repo1 of the new host is empty is not checked; step 4 names no restic
command, and `bothy-backupd` has no restore command. Rehearse the case on
a throwaway host before you rely on it.

1. Provision a new host (same OpenTofu module or a new VM), same `BOTHY_VERSION`.
2. Decrypt the secrets bundle and place it in `infra/compose/secrets/`
   (`mkdir -p infra/compose/secrets && age --decrypt -i <key file> bundle.age | tar -x -C infra/compose/secrets/`;
   the directory is ignored by Git and missing in a fresh checkout); `secrets-init`
   takes over the files instead of generating new ones. If the volume `secrets` already exists
   (for example after a first start that generated new values), `secrets-init` aborts on differing
   generated values; then
   `docker compose run --rm secrets-init secrets init --source /input --target /run/bothy/secrets --owner server=65532:65532 --owner migrate=65532:65532 --owner postgres=999:999 --owner backup=999:999 --adopt-source`
   takes over the values of the bundle (the four `--owner` options are those of `secrets-init` in
   `compose.yaml`; without the last two, `postgres` and `backup` cannot read their pgBackRest TLS
   keys). When `secrets-init` reports the entries as `adopted`,
   `updated` or `kept`, delete the decrypted generated files from `infra/compose/secrets/`: `_store` holds
   them, and the source needs only the supplied ones. The same token pepper and the same signing
   keys mean: tokens and devices stay valid. `secrets-init` skips the directory `signing-keys/` of
   the bundle: before the first start of `api` and `worker`, copy its files into the volume
   `signing-keys` (owner `65532:65532`, directory `0700`, files `0600`, names unchanged). Without
   them the first start ends with an error naming `secrets.signing_key_dir` and changes no key. Only
   when the bundle has no `signing-keys/`, set `BOTHY_SIGNING_KEY__ACCEPT_LOST_KEYS=true` for one
   start of `api` and `worker`: it retires every key whose private file is missing and creates
   fresh ones (log line `signing key file missing, key retired`); access tokens and invocation
   tokens of the old keys stop verifying, people sign in again, webhook receivers need the new
   public key. Remove the variable again after that start.
3. `docker compose up -d secrets-init postgres backup`, then restore from repo2 according to
   [backup-restore.md](backup-restore.md) 5.2 steps 4 and 5 only (target: latest state); its
   finalize and start follow here once.
4. Restore the objects from restic.
5. `docker compose run --rm restore` (`bothy restore finalize`, which also applies the deletion
   journal, [backup-restore.md](backup-restore.md) 5.2 step 6), restore test, the audit sink
   checked and moved if it holds newer checkpoints ([backup-restore.md](backup-restore.md) 8.1),
   then start all services. Without the finalize step
   `api` and `worker` stay not ready with `restore_not_finalized`, because the database identity
   of the new host differs from the stored one ([16-operations.md](../spec/16-operations.md) 8.4).
6. Point DNS or the Tailscale device to the new host. With `tailscale` the device is new; keep
   `TS_HOSTNAME` the same, remove the old device in the tailnet administration.
7. Record the duration and compare it with `dr.rto_target`.

### Case C: off-site target lost or compromised

1. Create a new target (different credentials), switch `BOTHY_BACKUP_OFFSITE_TARGET`.
2. Immediately a full backup and a logical dump, then a restore test.
3. On compromise: rotate the backup keys (new repositories, delete the old ones after a period),
   because the attacker can read old backups with the old key.

### Case D: signing key compromised

1. `signing_key.rotate` with `mode = emergency` for the affected purpose (owner, step-up): all
   keys of the purpose become `retired` immediately, a new one becomes `active`. If the key store
   (`secrets.signing_key_dir`) itself was affected, rotate all purposes.
2. Revoke all sessions (`session.revoke` for all) for `access_token`; for `invocation` the
   rotation is enough, because the server accepts no token of a retired key. Another server
   process may still accept the old key until its cache expires: only after
   `signing_key.cache_ttl` is the old key unusable everywhere. The rotation also ends every
   run that works at that time: `failed` with `invalid_invocation_token`; a new message starts the
   work again. For `webhook_out` inform the receivers.
3. Search the audit log for use of the old key.

### Case E: token pepper compromised

1. Provide a new pepper as a file, restart the server.
2. Consequence: all API tokens, refresh tokens and incoming webhook tokens are invalid. The owner
   issues new tokens for agents and apps; people log in again.
3. A database dump without the pepper reveals no usable tokens (R-DM-06); with the pepper it does.
   Therefore: check whether the database has leaked too.

### Case F: ransomware or takeover of the host

1. Disconnect the host from the network, do not repair it. Treat it as case B, with a new host.
2. Rotate all secrets (cases D and E, database passwords, regenerate the push keys at the
   provider, new OIDC client secret).
3. Restore from the off-site target; it is append-only and therefore intact.
4. Choose a point in time before the takeover (case A) if data could have been manipulated.

### Case G: managed database failed over, server not ready

As built (M7-16): not reachable yet. No supported deployment runs on a managed database:
`install.sh` and the Compose stack cannot use an external database, and the OpenTofu modules
refuse `database_mode = managed` ([cloud-migration.md](cloud-migration.md) section 6). The steps
below are the planned procedure for that case.

`api` and `worker` report `restore_not_finalized` after the provider promoted a standby: the
timeline of the database changed without a restore ([16-operations.md](../spec/16-operations.md) 8.4).

1. Ask the provider whether the failover can have lost committed transactions. When it cannot
   (synchronous replication, documented by the provider): `docker compose stop api worker`
   (profile `tailscale`: `api-tailscale` instead of `api`), run
   a backup (`docker compose exec backup bothy-backupd backup logical`), save the manifest of that
   run (`backup_runs.manifest` of that run, selected by its `id`; the command is in
   [backup-restore.md](backup-restore.md#11-state-of-the-runs)) as `manifest.json` next to the Compose file and run
   `docker compose run --rm -v ./manifest.json:/tmp/manifest.json:ro restore restore finalize --relocation /tmp/manifest.json`: nothing was
   written since the backup, so the facts match, the new identity is stored and the epoch stays.
   For such a service, `database.restore_guard = off` keeps the server ready across future
   failovers and R-SY-04 remains.
2. When it can, or when unsure: treat it like a restore. `docker compose stop api worker`
   (profile `tailscale`: `api-tailscale` instead of `api`), `docker compose run --rm restore`
   (deletion journal, new epoch, cursors to `head_seq`), then start the services; clients reload and keep their outbox.

## 4. After each case

1. Close the incident with cause, duration and lost period.
2. Post-mortem: what would have warned earlier? New alerts or checks as a ticket.
3. Restore test and watchdog green again.
