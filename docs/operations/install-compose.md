# Installation with Docker Compose

Status: built (M1 to M7). Guide for an instance on one host. Rules:
[16-operations.md](../spec/16-operations.md). Files: [infra/compose/](../../infra/compose/README.md).

Two equivalent paths: the setup wizard in one command (section 1.1) or the manual path
(sections 2 to 4). Both create the same instance.

Until the first release no registry holds the images `bothy-server` and `bothy-postgres` and
there is no install bundle, so the wizard and the registry of `.env.example` work from the first
release on. Until then an instance runs on images built from the source (section 1.2) and
follows the manual path.

## 1. Prerequisites

| Item | Requirement |
|---|---|
| Runtime | Docker Engine 26 or newer with Compose 2.26 or newer; on the Mac Docker Desktop or Colima |
| Architecture | linux/amd64 or linux/arm64 |
| Memory of the Docker VM (Mac, Windows) | enough for all services; ClamAV alone needs at least 3 GiB (vendor) |
| Disk | according to the model in [16-operations.md](../spec/16-operations.md) 13; with the file system driver, put the volume `files` (`file.fs.root`) on a disk of its own where you can, because `file.fs.min_free_bytes` is checked only when an upload starts and does not protect the database from a full disk ([12-files.md](../spec/12-files.md) 3.1) |
| Network | egress to push services, OIDC provider, off-site target, ClamAV signatures |
| Edge | a reverse proxy with TLS (profile `direct`) or a tailnet (profile `tailscale`) |
| Off-site target | S3-compatible bucket with Object Lock (`s3:https://...`, [backup-restore.md](backup-restore.md) 2); SFTP is not supported |

### 1.1 One command: setup wizard

With the prerequisites met (Docker and Compose installed), one command sets up the instance,
starts it and creates the first owner ([16-operations.md](../spec/16-operations.md), section 3.1):

```sh
curl -fsSL https://github.com/OWNER/bothy/releases/download/v0.0.0/install.sh | sh
```

The wizard asks for the public address, the edge (`direct` or `tailscale`), virus scan, file
storage (`fs` or `s3`), observability stack, off-site target (optional) and the first owner,
writes `.env` and `secrets/`, enters the gateway of the Compose network in
`BOTHY_TRUSTED_PROXIES` for the edge `direct` (section 5.1), starts the stack, waits for
readiness, checks the published port and shows the enrollment code once. Without a terminal (CI,
cloud-init) it takes all answers as options; the portability test passes these options too
([16-operations.md](../spec/16-operations.md), 3.1 and 11.1):

```sh
curl -fsSL https://github.com/OWNER/bothy/releases/download/v0.0.0/install.sh \
  | sh -s -- --yes --public-url https://chat.example.com --edge direct --scan on --storage s3 \
      --owner-handle alex --owner-name Alex
```

The virus scan is two settings that go together: the profile `scan` in `COMPOSE_PROFILES` starts
ClamAV, and `BOTHY_SCAN_MODE` (`file.scan.mode`) says whether the server waits for it. Its default
is on only with at least 4 GiB of Docker memory (the memory ClamAV needs: section 1). With the
scan off (the default below that, or `--scan off`) the wizard leaves the profile out and writes
`BOTHY_SCAN_MODE=off`: uploads are delivered unscanned, with `scan_status` `skipped`, and the
worker logs `virus scan is off (file.scan.mode = off)`
([12-files.md](../spec/12-files.md), section 5.3). The wizard says so when it writes `.env`. To
switch the scan on later, add `scan` to `COMPOSE_PROFILES`, set `BOTHY_SCAN_MODE=required` in
`.env` and run `docker compose up -d`; files uploaded before stay `skipped`. Never leave
`required` without the profile: no ClamAV answers then, and every completed upload stays pending.

`TS_AUTHKEY` for the edge `tailscale` comes from a hidden prompt or, without a terminal, from the
environment, never from an option. The target folder is `--dir` (default `./bothy`); the stack
then runs in `bothy/infra/compose` (`cd bothy/infra/compose && docker compose ps`). The wizard
never calls `sudo` and changes nothing outside its folder; a second run in the same folder keeps
`.env` and `secrets/`. With a bundle that is already downloaded (`gh release download
v<version>`), `--bundle bothy-compose-<version>.tar.gz` replaces the download; the checksum
check stays.

Whoever wants to check the script before running it downloads it with `SHA256SUMS` and the
signature and checks both like any release artifact ([release.md](release.md), section 5); then
`sh install.sh`. The wizard does not create supplied secrets (push keys, access to the off-site
target, alert URLs). They go into `secrets/` as in the manual path (section 2, item 3); then
`docker compose up -d` in the target folder. Push also needs its values in `.env` (section 9).

### 1.2 From source (until the first release)

The stack reads its two images as `${BOTHY_REGISTRY}/bothy-server:${BOTHY_VERSION}` and
`${BOTHY_REGISTRY}/bothy-postgres:pg18-${BOTHY_VERSION}`. Until a release publishes them, build
both on the host of the instance from a checkout of the repository. This needs git, GNU make and
Docker with the buildx plugin ([CONTRIBUTING.md](../../CONTRIBUTING.md), "Development setup").
Each image gets a local name and the commit as its tag:

```sh
git clone https://github.com/OWNER/bothy.git
cd bothy
tag="src-$(git rev-parse --short HEAD)"
make image IMAGE_NAME=localhost/bothy-server IMAGE_TAG="$tag"
make postgres-image POSTGRES_IMAGE_NAME=localhost/bothy-postgres POSTGRES_IMAGE_TAG="pg18-$tag"
```

Both targets build for `linux/amd64` and `linux/arm64` and load the image of the host's platform
into the local image store; that needs a buildx builder that builds several platforms
(`make image` prints how to create one). `IMAGE_PLATFORMS=linux/arm64` (or `linux/amd64`) on
both commands builds the host's platform only. The server image also builds the admin console,
so its first build takes a while.

Then follow the manual path from section 2 in `infra/compose/` of this checkout, with these two
values in `.env` (the tag as printed by `echo "$tag"`):

```
BOTHY_REGISTRY=localhost
BOTHY_VERSION=src-<commit>
```

`localhost` is no registry that publishes images: Compose takes both images from the local
store, and a start without them fails instead of fetching something else.

Update to a newer state of the source: check that state out, build both images again (the new
commit gives a new tag), set `BOTHY_VERSION` to it and follow [upgrade.md](upgrade.md) without
`docker compose pull`, which has nothing to pull from; `docker compose up -d` replaces the
containers. The images of the previous tag stay in the local store until someone removes them,
so the rollback of [upgrade.md](upgrade.md), section 3, is the previous value of `BOTHY_VERSION`.

## 2. Preparation (manual path)

1. Get the repository state of the desired version (tag `server/vX.Y.Z`) and change into
   `infra/compose/`.
2. Copy `.env.example` to `.env` and set: `BOTHY_REGISTRY`, `BOTHY_VERSION`,
   `BOTHY_PUBLIC_URL`, `COMPOSE_PROFILES`, `BOTHY_BACKUP_OFFSITE_TARGET`. Without the profile
   `scan` in `COMPOSE_PROFILES` also set `BOTHY_SCAN_MODE=off`, otherwise every completed upload
   stays pending (section 1.1).
3. Create the directory `secrets/` (`chmod 700`) and place the supplied secrets there
   ([configuration.md](configuration.md) 5): at least `offsite/`, for push `apns_key.p8` and
   `fcm_service_account.json` (with their values in `.env`, section 9), for alerts the three
   webhook URLs, for telemetry the keys of the chosen overlay.
4. Check: `docker compose config --quiet`.
5. Profile `direct` only: `docker compose up --no-start` (creates networks and containers, starts
   nothing), read the gateway according to section 5.1 and set
   `BOTHY_TRUSTED_PROXIES=<gateway>/32` in `.env` (IPv6 `/128`). The start in section 3 recreates
   the containers with the new value. Without this step, the server rejects every request over
   the published port (section 5.1).

## 3. Start

```
docker compose up -d
```

Order that Compose enforces: `secrets-init` (once), `postgres`, `migrate`
(once; allowed on the empty database without a backup), then `api`, `worker`, `backup`,
`otel-collector` and the profiles.

The API service is `api` in the profile `direct` and `api-tailscale` in the profile `tailscale`
(`compose.yaml`). The commands of this guide and of the other guides write `api`; with the
profile `tailscale` write `api-tailscale` in its place, also in `docker compose stop api worker`.

First owner (only via a server command, Baseline 3):

```
docker compose exec api bothy setup bootstrap-owner --handle <handle> --display-name "<Name>"
```

The command prints an enrollment code once; with it, the owner redeems their first device in the
app ([08-identity.md](../spec/08-identity.md), section 4). The sidebar of a fresh instance then
says "No spaces yet" with the button "Create space...": the owner creates the first space there and
in it a text channel with "Create channel..." of the space's menu
([01-product.md](../spec/01-product.md#625-creating-a-space-and-a-channel), section 6.25). If all
owners later lose their devices,
`docker compose exec api bothy setup issue-enrollment-code --user <handle>` issues a code for
recovery. Access to the host is the root of trust of the instance
([16-operations.md](../spec/16-operations.md), section 4.3): shell and container runtime only for
people who could also be owners.

## 4. Check after the start

| Check | Command or place | Expectation |
|---|---|---|
| Services | `docker compose ps` | all `healthy` or `running`; `secrets-init`, `migrate` with exit 0 |
| Readiness | `docker compose exec api bothy healthcheck --url http://127.0.0.1:8081/readyz` | exit 0 |
| Secrets | output of `secrets-init` | fingerprints; escrow notice followed |
| First backup | `docker compose exec backup bothy-backupd backup pg_full` (then `logical` and, with the driver `fs`, `objects`) | exit 0, `bothy-backupd: backup pg_full succeeded`; the run is a row with the state `succeeded` in `backup_runs` ([backup-restore.md](backup-restore.md#11-state-of-the-runs)) |
| First restore test | `docker compose exec backup bothy-backupd restore-test` | exit 0, all checks green |
| Status page | app, Status section | all components `operational` |

With the profile `observability` the alerts `BothyBackupStale` and `BothyRestoreTestStale` fire
while a backup kind (`physical` for `pg_full` and `pg_diff`, `logical`, `objects`) or the restore
test has not succeeded yet: they treat a missing last success like one that is too old
([alerting.md](../observability/alerting.md) 3.2). The first backup of every kind and the first
restore test end them. With the driver `s3` the kind `objects` mirrors the file bucket into the
off-site bucket: with an off-site target run it by hand as well; without one every run of it
fails with `s3_mirror_not_configured` (docs/decisions.d/M7-02.md D-M7-02-5), so the alert stays
for `objects` until a target is set or the alert is silenced for that kind in Alertmanager.

Clocks: the server checks the `iat` of every DPoP proof against its own clock within
`auth.clock_leeway` and `auth.dpop_proof_max_age`, so the host keeps its time by NTP. A device
whose clock deviates further needs no change: after a proof rejected with `invalid_dpop_proof`
the apps take the server's time from the `Date` header of that answer for the repeat, every later
proof and the expiry check of their token, and measure the browser wait of an OIDC sign-in by
the `Date` of its first answer ([15](../spec/15-client-architecture.md) 8). A proxy in
front of the server must pass `Date` through. When a device still shows "The server does not
accept this device's proof", its device key no longer matches the session or the app uses
another address than `server.public_url`: log out on the device and log in again with that
address.

### 4.1 Who reacts on `unhealthy`

Compose restarts a container (`restart: unless-stopped`) only when its process exits. A container
whose healthcheck fails stays running and shows `unhealthy` in `docker compose ps`; Compose itself
uses the state only at start, for `depends_on` with `condition: service_healthy` (`migrate`,
`restore` and `backup` wait for `postgres`, `worker` for `clamav`). The reaction comes from the
alerts of the profile `observability` ([alerting.md](../observability/alerting.md)) and from the
operator, who checks `docker compose ps` and restarts the service:

| Service | Healthcheck | Alerts that cover a failure |
|---|---|---|
| `api`, `api-tailscale`, `worker` | `bothy healthcheck` against `/readyz` | `BothyServerTelemetryMissing`, the SLO alerts such as `BothyApiAvailabilityBudgetBurn` |
| `postgres` | `pg_isready` and `pgbackrest server-ping` (the TLS server for the backups) | `BothyApiAvailabilityBudgetBurn` (the requests of the server fail), `BothyBackupRunFailed`, `BothyWalArchiveStale` |
| `backup` | `bothy-backupd healthcheck` (TLS handshake with its pgBackRest server) | `BothyBackupTelemetryMissing`, `BothyBackupRunFailed`, `BothyBackupStale` |
| `otel-collector` | none: the image holds only the collector binary, no shell and no HTTP client | `BothyCollectorDown` (scrape job `otel-collector`), `BothyServerTelemetryMissing` |
| `clamav` | `clamdscan --ping` | `BothyMalwareScanFailing` |
| `seaweedfs` | `/healthz` of the S3 port | none of its own; the file requests of the server fail, which `BothyApiAvailabilityBudgetBurn` counts |
| `tailscale` | `/healthz` of its start program: the node holds a tailnet address | none; the instance is unreachable from outside, which only a monitor outside the host sees |
| `prometheus`, `alertmanager` | `/-/ready` | `Watchdog`: its heartbeat stops arriving at the external service |
| `loki` | none: the image has no shell, no HTTP client and no health command | none; scrape job `loki` (`up{job="loki"}`) |
| `tempo` | `tempo -health` against `/ready` | none; scrape job `tempo` (`up{job="tempo"}`) |
| `grafana` | `/api/health` | none |

## 5. Edge

### 5.1 Profile `direct`

The server is reachable on `127.0.0.1:BOTHY_HTTP_PUBLISH_PORT` of the host. A reverse proxy
terminates TLS and forwards, including WebSocket upgrades on `/api/v1/gateway`. The server does
not see the proxy as the peer, but the gateway of the Compose network. Its address
belongs in `BOTHY_TRUSTED_PROXIES` (sets `server.trusted_proxies`):

```
docker network inspect <project>_default --format '{{(index .IPAM.Config 0).Gateway}}'
```

Without this entry, the server rejects every plaintext connection (SEC-TLS-1), and rate limits per
client IP are wrong. Login: OIDC or local accounts; header identity is disabled in this
profile.

The proxy sends the address of the client in `X-Forwarded-For` and must remove a `Forwarded`
header from the request, which it would otherwise pass on as the client sent it (nginx:
`proxy_set_header Forwarded "";` next to the line that sets `X-Forwarded-For`). A proxy that sends
`Forwarded` (RFC 7239) instead removes `X-Forwarded-For`. The server reads one of the two headers:
a request that arrives with both counts as a request of the proxy itself, so everyone who sends
such requests shares one rate limit ([16-operations.md](../spec/16-operations.md), section 4.3).

Compress only the static files of the web console under `/console/`, never API responses or the
WebSocket paths: a compressed response that carries a secret next to text an attacker can inject
leaks that secret through its length (BREACH; 16-operations.md 4.3, R-OP-22). A Caddy edge for the
profile `direct`, with `chat.example.com` and the default `BOTHY_HTTP_PUBLISH_PORT` `8090`:

```
chat.example.com {
	@console path /console/*
	encode @console zstd gzip
	reverse_proxy 127.0.0.1:8090 {
		header_up -Forwarded
	}
}
```

Caddy sets `X-Forwarded-For` itself and ignores the client's value, passes WebSocket upgrades on
and passes every other request header through, so `header_up -Forwarded` removes the header the
server must not see next to it
(https://caddyserver.com/docs/caddyfile/directives/reverse_proxy and
https://caddyserver.com/docs/caddyfile/directives/encode, retrieved 2026-11-25).

### 5.2 Profile `tailscale`

See [tailscale.md](tailscale.md).

### 5.3 Several api nodes (overlay)

The overlay `infra/compose/compose.multi-node.yaml` runs two api nodes, `api` and `api-2`, behind
an example edge (nginx in the image `nginx/nginx-unprivileged`, tag `BOTHY_NGINX_VERSION`; the
image moved there from `nginxinc/nginx-unprivileged`, and tags older than 1.30.6-alpine and the
mainline tags 1.31.0-alpine to 1.31.6-alpine exist only in the old repository, so such a tag set in
`.env` is raised before an upgrade):

```
docker compose -f compose.yaml -f compose.multi-node.yaml up -d
```

1. Profile `direct` only. The profile `tailscale` runs one api node, because `tailscale serve` has
   no hash rule; with it the overlay starts neither `edge` nor `api-2`.
2. Only `edge` publishes a port, on `127.0.0.1:BOTHY_HTTP_PUBLISH_PORT`; the api nodes publish
   none. Your TLS reverse proxy stays in front of `edge` and forwards to that port as in 5.1.
3. `edge` routes `/api/v1/terminal/sessions/{session_id}/stream` and
   `/api/v1/hosts/sessions/{session_id}/stream` by consistent hashing over the session ID to the
   same api node, where the relay pairs them. A side that lands on another node closes after
   `terminal.open_timeout` with `4102` and counts in `bothy.terminal.relay.unpaired`; check that
   metric after changing the edge.
4. The server sees the address of `edge`, which appends to `X-Forwarded-For` the address it sees
   for your proxy, the gateway of the network, and removes `Forwarded` (5.1). In front of `edge`
   your proxy therefore sends the address of the client in `X-Forwarded-For`, and
   `BOTHY_TRUSTED_PROXIES` names the subnet of the network `<project>_default`, not only its
   gateway:

   ```
   docker network inspect <project>_default --format '{{(index .IPAM.Config 0).Subnet}}'
   ```

5. `edge` restarts when an api node is recreated (for example by an upgrade), because nginx
   resolves the node names only at start.
6. Both api nodes share the key store volume `signing-keys` (ADR 0066) and run with
   `cluster.mode = multi`, as the worker does. What crosses the nodes and how failures show is
   in [multi-node.md](multi-node.md).
7. The idle timeouts of `edge` follow the defaults of `terminal.idle_timeout` plus
   `terminal.idle_grace` on the stream paths, of `agents.interview.timeout` plus
   `http.request_timeout` on `/api/v1/agents/interview` and of `terminal.host_heartbeat_interval`
   times `terminal.host_heartbeat_miss_limit` elsewhere. If you change these keys, change
   `infra/compose/edge/nginx.conf` and the timeouts of your own proxy with them.

### 5.4 Panel plugin "Bothy Live" in Grafana

The profile `observability` starts Grafana with the panel plugin `bothy-live-panel` and the
dashboard `bothy-live` ("Bothy / Live"); nothing else is to switch on
([25-visualization.md](../spec/25-visualization.md), section 8.3):

1. The plugin build comes with the bundle in
   `infra/observability/grafana/plugins/bothy-live-panel/`; Compose mounts it read-only into
   Grafana. The plugin version is the one of the installed bundle: the upgrade procedure of today
   replaces the images and leaves the files of the bundle, this folder among them
   ([upgrade.md](upgrade.md), section 2).
2. The plugin is unsigned until V1 (ruling T11). Grafana loads it only because
   `GF_PLUGINS_ALLOW_LOADING_UNSIGNED_PLUGINS` in `compose.yaml` names exactly its ID. Do not
   widen this setting (no `*`, no further IDs, no override file): `make ops-check` rejects it
   (SEC-VZ-5), and every unsigned plugin is code that runs in the browser of every Grafana user.
3. Check: Grafana on `127.0.0.1:${BOTHY_GRAFANA_PUBLISH_PORT}` (default `3300`), Dashboards,
   folder Bothy, "Bothy / Live"; TV mode is `/d/bothy-live?kiosk`. Grafana's log names
   `bothy-live-panel` as unsigned and permitted (`docker compose logs grafana | grep -i unsigned`)
   and no other plugin.
4. In a checkout instead of the bundle the folder is empty until
   `make -C plugins/grafana-bothy-live stack-install` puts the release ZIP of the plugin's
   `VERSION` there; Grafana then shows the panels as missing until it is restarted.

## 6. Mac notes

1. Docker runs in a VM; volumes live on its disk. The VM needs enough memory and
   disk; both can only be changed while the VM is stopped.
2. With Colima, the VM does not start by itself after a restart of the Mac if no service
   starts it. The instance operator sets up the autostart (for example `brew services start colima`
   [assumed, not checked]).
3. Sleep interrupts everything. A server Mac needs "Prevent automatic sleeping".

## 7. Update and remove

Update: [upgrade.md](upgrade.md). Remove without data: `docker compose down`. With all
data: `docker compose down --volumes`; check a final backup and the secrets bundle first,
because afterwards the database, files and local backups are gone.

## 8. Moving from Discord

An installation that takes over an existing Discord server with agent bots follows
[discord-migration.md](discord-migration.md): dry run, pilot, parallel operation and switch-over
channel by channel.

## 9. Push

Push is off after an installation. An instance can push only to apps whose keys it has
([13-push-notifications.md](../spec/13-push-notifications.md), section 11): the APNs key of the
Apple team that owns the bundle IDs of the apps, and the service account of the Firebase project
of the Android app. While a provider is off, the server answers the push registration of such an
app with `403 feature_disabled` and the reason `push_provider_disabled`, and a phone gets no
notification while its app is closed.

1. Put the key files into `secrets/` ([configuration.md](configuration.md) 5): `apns_key.p8` for
   APNs (iOS and macOS), `fcm_service_account.json` for FCM (Android).
2. Set the values in `.env`:

    | Variable | Value |
    |---|---|
    | `BOTHY_PUSH_APNS_TEAM_ID` | the Apple team ID |
    | `BOTHY_PUSH_APNS_KEY_ID` | the key ID of `apns_key.p8` |
    | `BOTHY_PUSH_APNS_TOPICS` | the bundle IDs of the apps, comma-separated |
    | `BOTHY_PUSH_FCM_PROJECT_ID` | the Firebase project ID |

    The three APNs values go together: with only one or two of them set, the server does not
    start. One provider without the other is fine.

3. Apply:

    ```
    docker compose run --rm secrets-init
    docker compose up -d
    ```

    `secrets-init` copies the key files into the volume `secrets`; `up -d` recreates the server
    services with the new values. `worker` reads both keys at its start and does not start with
    a key it cannot read.

4. Check (in the profile `tailscale` the service is `api-tailscale`):

    ```
    docker compose exec api bothy config check --secrets
    ```

    It ends with `configuration ok` and exit 0, and it prints
    `secret push.apns.private_key_ref: ok` and `secret push.fcm.service_account_ref: ok` for the
    providers that are on. A provider that is off shows `skipped` there, with
    `read only with APNs enabled` or `read only with push.fcm.project_id set`.

No egress entry is needed: the server reaches `api.push.apple.com`, `api.sandbox.push.apple.com`,
`fcm.googleapis.com` and `oauth2.googleapis.com` without one, so the host only needs the way out
(section 1, row "Network").

## 10. Further server keys

`.env` holds only the Compose variables of [configuration.md](configuration.md) section 9, and
`compose.yaml` passes a fixed list of server keys (`x-server-env`). Any other key of section 4 of
the reference with place `Server` (for example a rate limit, a backup schedule,
`console.grafana_embed_url` or `search.assist.agent_id`) goes into a file
`compose.override.yaml` next to `compose.yaml`, as its environment variable (naming rule of
configuration.md section 2). Compose reads that file together with `compose.yaml` whenever no
`-f` is given. Git ignores it, and neither the setup wizard nor an upgrade writes it.

Every server service reads the same configuration schema and refuses to start when a value does
not fit it, so set a key for all of them: `api` (in the profile `tailscale` `api-tailscale`),
`worker`, `migrate`, `restore` and `backup`.

```yaml
services:
  api:
    environment:
      BOTHY_SEARCH__ASSIST__AGENT_ID: "<agent ID>"
  worker:
    environment:
      BOTHY_SEARCH__ASSIST__AGENT_ID: "<agent ID>"
  migrate:
    environment:
      BOTHY_SEARCH__ASSIST__AGENT_ID: "<agent ID>"
  restore:
    environment:
      BOTHY_SEARCH__ASSIST__AGENT_ID: "<agent ID>"
  backup:
    environment:
      BOTHY_SEARCH__ASSIST__AGENT_ID: "<agent ID>"
```

Then `docker compose config --quiet` and `docker compose up -d`, which recreates the services
whose environment changed, and `docker compose exec api bothy config check` to see the value
accepted. With the overlay of 5.3 name the override in the list of files
(`docker compose -f compose.yaml -f compose.multi-node.yaml -f compose.override.yaml up -d`) and
add `api-2`: it extends `api` of `compose.yaml`, not of the override. A key set only in `.env`
has no effect.

## 11. Search assistant

The search assistant ([14-search.md](../spec/14-search.md) 4.10) answers a question in the
quick switcher with a short list of threads. Without an agent it answers with the full text
search only (`assistant_not_configured`).

1. Choose the agent that answers: a Claude Code runner agent answers it without further setup
   ([claude-code-runner](../../plugins/claude-code-runner/README.md), "Search assistant"; model
   `runner.search_assist_model`). It needs an API key (`runner.anthropic_api_key_ref`) or a
   personal login with `runner.allow_personal`, else it answers nothing.
2. Grants: the agent gets as candidates only threads it may read itself (`thread.read` on the
   thread and `message.read` on the message that is the jump target). A person who asks sees
   the assistant's choice only among threads of the channels where that agent has `read`; the
   other hits stay full text. Grant the agent `read` on the channels the assistant shall cover.
3. Set `search.assist.agent_id` to the agent's ID for all server services (section 10).
4. Check: the agent is online, a question in the quick switcher shows hits with a reason from
   the assistant. When it shows full text only, the answer names the cause:
   `assistant_unavailable` (the agent has no live connection, or with several api nodes not on
   the node of the request, [multi-node.md](multi-node.md) 4) or `assistant_timeout` (no valid
   answer within `search.assist.timeout`). The runner logs `search_assist_failed` with a code
   when its call fails; neither side logs the question.
