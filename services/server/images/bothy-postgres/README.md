# Image `bothy-postgres`

The database image of a Bothy instance ([16-operations.md](../../../../docs/spec/16-operations.md)
sections 2 and 8, [18-release.md](../../../../docs/spec/18-release.md) "Server images" rules 2
and 4, [ADR 0058](../../../../docs/adr/0058-backup-with-pgbackrest-object-backup-and-restore-test.md)):
the official `postgres:18` image, pinned by digest, plus pgBackRest, restic (M7-02) and
[`bothy-backupd`](../../cmd/bothy-backupd/README.md). One image serves the two Compose services
`postgres` and `backup` (R-OP-07), so both always run the same pgBackRest.

## Build

```sh
make postgres-image        # linux/amd64 and linux/arm64 into .cache/image/bothy-postgres.oci.tar,
                           # host platform loaded as bothy-postgres:pg18-<server version>-local
make postgres-image-test   # the two-container test of services/server/test/postgresimage
```

Build context is the repository root; [`Dockerfile.dockerignore`](Dockerfile.dockerignore) keeps
it to `go.mod`, `go.sum`, `VERSION`, `cmd/bothy-backupd/`, `internal/`, `api/` and `migrations/`
(`bothy-backupd` reads the configuration schema of the server, which embeds both) and the two
scripts of this directory. The build argument `VERSION` must equal `services/server/VERSION`; `REVISION` and
`SOURCE_URL` fill the OCI labels. The tag is `pg18-<server version>`, never `latest`.

No build step runs on the target platform, so one host builds both platforms natively and no
emulation is involved (docs/DECISIONS.md D-M7-01-2):

| Stage | Platform | Does |
|---|---|---|
| `build` | build platform | cross compiles `bothy-backupd` (static, without cgo) |
| `packages` | build platform | checks the fingerprint of the PostgreSQL project's Debian repository key, checks the pinned pgBackRest version against the minimum, downloads `pgbackrest` and `libssh2-1t64` for the target architecture (apt verifies them against the signed indexes) and unpacks them |
| `restic` | build platform | cross compiles restic of `RESTIC_VERSION` from the source of its release tag (`RESTIC_COMMIT`) with the Go toolchain of `build` and `golang.org/x/net` raised by `restic-deps.patch` in restic's `go.mod` and `go.sum`; the newest release binary is built with older ones that the image scan reports (images.yml). An update changes version and commit together. Sets the file capability of the binary and keeps the license file of the same source |
| `gosu` | build platform | cross compiles `gosu` of the base image's version (`GOSU_VERSION`) from the source of its release tag (`GOSU_COMMIT`) with the Go toolchain of `build`; the release binary of the base image is built with an old Go whose standard library the image scan reports (images.yml). An update changes both arguments together |
| final | target platform | `postgres:18` plus the unpacked files, the package records under `/var/lib/dpkg/status.d/` (for image scanners), `bothy-backupd`, restic, `gosu` and the scripts; only copies |

pgBackRest comes from `apt.postgresql.org` (suite `trixie-pgdg`, the Debian release of the base
image) with the exact version of the build argument `PGBACKREST_VERSION`, which Renovate updates.
That repository drops older versions, so the build also reads the project's archive
(`apt-archive.postgresql.org`, suite `trixie-pgdg-archive`), which keeps them and is signed with the
same key.
A version below 2.59.3 fails the build ([`check-pgbackrest-version.sh`](check-pgbackrest-version.sh),
16 8.1 rationale 4); the entry point runs the same guard against the installed binary on every
start.

## Licenses

The label `org.opencontainers.image.licenses` is `Apache-2.0`, the license of Bothy's own content
(`bothy-backupd` and the scripts; 18 "Server images" rule 6). Everything else in the image keeps
its license text below `/usr/share/doc`:

| Part | License | Text in the image |
|---|---|---|
| pgBackRest | MIT | `/usr/share/doc/pgbackrest/copyright` |
| libssh2 | BSD-3-Clause (parts ISC) | `/usr/share/doc/libssh2-1t64/copyright` |
| restic | BSD-2-Clause | `/usr/share/doc/restic/LICENSE` |
| gosu (rebuilt, replaces the base image's binary) | Apache-2.0 | `/usr/share/doc/gosu/LICENSE` |
| the base image `postgres:18` (PostgreSQL and the Debian packages, GPL and LGPL among them) | per package | `/usr/share/doc/<package>/copyright`, as the base image ships them |

The package stage keeps the `copyright` files of pgBackRest and libssh2 and drops the rest of their
documentation; the image test checks the three files above. The sources of the GPL and LGPL parts
are those of the base image at the digest of the `FROM` lines of the [Dockerfile](Dockerfile): its
build recipe is the official image's repository `github.com/docker-library/postgres`, the source
package of every Debian package of the image (name and version as `dpkg-query -W` lists them) is
on `snapshot.debian.org`, and the sources of the PostgreSQL and pgBackRest packages are on
`apt.postgresql.org` (suite `trixie-pgdg`), those of older versions on
`apt-archive.postgresql.org` (suite `trixie-pgdg-archive`).

## Roles

The image runs as the user `postgres` of the base image (uid and gid `999`) in both roles. The
entry point [`entrypoint.sh`](entrypoint.sh) (`bothy-postgres-entrypoint`) writes
`/etc/pgbackrest/pgbackrest.conf` (mode `0600`) for the role and then starts the command:

| Command | Role | What runs |
|---|---|---|
| `postgres` (default) | database host `postgres` | PostgreSQL with `wal_level=replica`, `archive_mode=on`, `archive_command` = `pgbackrest --stanza=bothy archive-push %p` and `archive_timeout` from `BOTHY_PG_ARCHIVE_TIMEOUT` (16 7.2); next to it `pgbackrest server`, through which the repository host runs its backups; the entry point starts that server again after a short pause whenever it ends and logs each restart to stderr |
| `bothy-backupd ...` | repository host `backup` | `bothy-backupd`: the pgBackRest TLS server of the repository, stanza creation, the scheduled backups (pgBackRest, `pg_dump`, restic), manifests and metrics (M7-02) |
| `pgbackrest ...` | database host | a pgBackRest command such as `restore` with the configuration of the database host; creates `PGDATA` on a fresh volume |
| anything else | database host | handed to the entry point of the base image |

Both hosts talk only over pgBackRest's TLS protocol on port 8432 with mutual certificates of the
stack's own CA (`pgbackrest_tls/`, generated by `bothy secrets init`): each side checks the other's
certificate against the CA and its name, and the TLS server accepts only the client named in
`tls-server-auth` for the stanza `bothy`. The repository `/var/lib/pgbackrest` of `backup` is
encrypted with `aes-256-cbc` and `pgbackrest_cipher_pass` (16 8.1 rationale 1). The database
container holds neither the cipher pass nor any off-site credential and needs no egress (R-OP-08).

## Inputs

Secrets are files under `/run/bothy/secrets`, never environment variables (R-OP-05). pgBackRest
accepts a key only when no other user can read it, so `secrets-init` runs with
`--owner postgres=999:999 --owner backup=999:999` (files `0400`).

| File | `postgres` | `backup` |
|---|---|---|
| `pgbackrest_tls/ca.crt` | yes | yes |
| `pgbackrest_tls/postgres.crt`, `postgres.key` | own certificate | (copy, unused) |
| `pgbackrest_tls/backup.crt`, `backup.key` | (copy, unused) | own certificate |
| `pgbackrest_cipher_pass` | no | yes, written into the configuration file |
| `db_superuser_password` | `POSTGRES_PASSWORD_FILE` | `migrate.bootstrap_password_ref`: `pg_dump` and the manifest queries |
| `db_backup_password` | no | `database.password_ref` of the role `bothy_backup` (`backup_runs`) |
| `restic_password` | no | `RESTIC_PASSWORD_FILE` of restic |
| `offsite/` | no | key of the off-site bucket: `access_key_id`, `secret_access_key`, optional `ca.crt` |

| Variable | Role | Meaning |
|---|---|---|
| `BOTHY_PGBACKREST_REPO_HOST` | database | host name of the repository host (Compose: `backup`), required |
| `BOTHY_PG_ARCHIVE_TIMEOUT` | database, command `postgres` | `archive_timeout`, equal to `backup.pg.archive_timeout`, required |
| `BOTHY_PGBACKREST_PG_HOST` | repository | host name of the database host (Compose: `postgres`), required |
| `BOTHY_PGBACKREST_REPO2` | database | `on` when an off-site target is set: the configuration of the database host names repo2 on the same repository host, so `archive-push` writes every segment into repo1 and repo2; empty otherwise |

restic carries the file capability `cap_dac_read_search` so that the user `999` can read the
volume `files` of the server (owner `65532`, mode `0700`); the container of `backup` needs
`--cap-add DAC_READ_SEARCH` (Compose: `cap_add`), else restic does not start (D-M7-02-10).

The repository host gets repo2 (the off-site bucket) not from the entry point but from
`bothy-backupd`, as `PGBACKREST_REPO2_*` variables of its pgBackRest children. The server
configuration of `bothy-backupd` comes from the `BOTHY_*` variables of the server
(docs/operations/configuration.md); the variables above are not part of it.

The variables of the base image (`POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD_FILE`, `PGDATA`)
keep their meaning.

## Tests

- `services/server/test/postgresimage` with the build tag `imagetest` (`make postgres-image-test`):
  two containers on a fresh internal network prove `archive-push` over TLS, a full backup from
  `backup`, a point-in-time restore into a fresh volume with exactly the rows before the target,
  and `pgbackrest verify`; a client certificate of another CA is rejected; the database container
  has one network, the internal one, and cannot reach `192.0.2.1:443`; the labels, the user, the
  version guard, the license texts of section "Licenses" and both platforms of the archive are
  checked; a killed `pgbackrest server` of the database container comes back without a restart of
  PostgreSQL and answers `pgbackrest server-ping` again.
- `TestBackupKinds` (M7-02) runs every kind of `bothy-backupd` against the database container,
  repo1 in a volume and an off-site bucket of SeaweedFS with versioning and Object Lock in mode
  Compliance: one succeeded `backup_runs` row per run with its manifest, the manifest as restic
  snapshot next to the backup, `expire` only on repo1, the key of `backup` refused when it deletes
  a stored version and unable to change it by an overwrite, the metrics of `signals.md` at an OTLP
  collector, and `bothy migrate up` after a recent backup.
- The same package without the build tag tests the version guard against fake binaries (`make test`).
- The CI job `postgres-image` runs both targets on `ubuntu-24.04` and `ubuntu-24.04-arm`.
