# services/host

The host service `bothy-host`: an own Go binary on connected hosts for the terminal.
Normative: [24 Terminal](../../docs/spec/24-terminal.md),
[ADR 0068](../../docs/adr/0068-terminal-through-a-host-service-with-noise-stream-and-invariant-i6.md).
Installation and operation: [16 Operations, 4.4](../../docs/spec/16-operations.md).

It runs as users without administrator rights, connects only outwards to the server, is the
Noise peer of the device and, per terminal session, starts a PTY in the helper of the person's
own session user. The owner account mode (ADR 0073, below) is the opt-in exception: the host
service and its one session user are the instance owner's own administrator account.

## State

M2-38 built the Noise core. M2-42 adds installation, the configuration file, the state
directory, the self-checks HD1 to HD11 (`doctor`), the local channel to the PTY helpers with its
peer check, the start sequence of `run` and `pair`. M2-43 implements the `Control` port (control
connection, `ready`, `report`) in `internal/control`. M2-45 runs the terminal sessions end to
end: one data connection per `session.open`, the Noise responder and the check of the session
token, the gate of HD6, HD10 and HD11 before every PTY and every
`host_service.credential_check_interval`, the local confirmation, the PTY with its process tree
in the helper of the session user, the profiles `shell`, `claude` and `command`, the scrollback
and the idle and detach timers. Revocation, the server-side limits, audit and metrics follow with
M2-46.

## Control connection (M2-43)

`internal/control` is the client of the control connection (24 section 3.5): one outgoing
WebSocket to `wss://<server>/api/v1/hosts/connect`, only from the `https` URL of the pairing
record, with the system roots and the proxy of the environment, never a listener and never a skip
of the TLS verification. It signs the proof of `identify` with the login key of the state
directory (header `alg` EdDSA, `typ` `host-auth+jwt`, `kid` the RFC 7638 thumbprint; claims
`challenge`, `host_id`, `iat`), sends `report` as the first frame after every `ready`, sends
`heartbeat` every `heartbeat_interval_ms` and treats `heartbeat_interval_ms` times
(`heartbeat_miss_limit` + 1) of silence as a dead connection. `is_server_host` is HD5 or-ed with
whether the server of the connection is this machine. `Client` implements `startup.Control`:
`run` logs in through it (a stored report goes first after every reconnect, every later `ready`
reaches `startup.Service.OnReady`), and on a refused start it logs in with empty `live_sessions`,
retries for at most `host_service.reconnect_backoff_cap`, sends exactly one `report` and closes
with `1000` over the same connection. `run` binds the session manager of `internal/session` as
`control.Sessions`; only when it cannot be built (for example before pairing) the sessions stay
`RefuseSessions`, which answers every `session.open` with `session.ended {open_failed,
pty_failed}`.

Reconnect policy by close code: `1000`, `1001`, `4000`, `4002`, `4009`, `4014`, `4113` and any
unknown code reconnect with exponential backoff and full jitter from
`host_service.reconnect_backoff_base` to `host_service.reconnect_backoff_cap` (reset after a
`ready`); `4013` after a random delay below the base; `4008` after `retry_after` of the close
reason, else the cap; `4111` ends all PTYs and waits the cap before each attempt; `4110`, `4112`
and `4114` end all PTYs and stop `run` with exit code `78`, which no service definition restarts.
The frames are hand-written; `testdata/control/host_frames.json` and `server_frames.json` hold
them equal to the contract in both directions (`make recordings` rewrites the host recording).

## Sessions (M2-45)

Process split (docs/spec/24-terminal.md 2.2). The service user process (`bothy-host run`) holds
the keys, the control and data connections, Noise, the check of the session token, the `jti`
memory (only in memory), the bindings of session users to people (`bindings.json`), the
scrollback (a ring of `host_service.scrollback_bytes` per session, only in memory), the idle and
detach timers and the gate. Each PTY helper (`bothy-host pty-helper`, one per session user) holds
the PTYs of its person, resolves that person's places and runs that person's checks; it never
sees a key of the host or a session token. Between them runs only the local channel.

Per `session.open` the manager opens one outgoing data connection to
`/api/v1/hosts/sessions/{session_id}/stream` with the TLS settings of the control connection,
reads `hello` (its `clock_leeway_ms`, `idle_timeout_ms` and `detach_grace_ms` are the server
values of that session; in the owner account mode idle pauses while the session is detached and
an attach starts it again, docs/decisions.d/FIX-terminal-session-lifecycle.md D-TSL-2), sends `identify` with `session_id`, answers Noise message 1 as responder
and checks the token in the order of 24 5.3 (steps 0 to 13). A refusal closes the data connection
with `4101` or `4104` and the `close_detail` as close reason. Then it sends message 2, waits for
`start` until `HostSessionOpen.expires_at`, runs the gate and the local confirmation, starts the
PTY in the helper of `osu` and sends `session.started`. Every failure of an opening after
message 2, other than the loss of the data connection, is `session.ended {open_failed,
<detail>}`, and the server closes the data connection (the host service closes it with `1000`
only after the opening window). `session.close` and a server close with `4100` end the PTY
without `session.ended`; a `4104` refusal, a faulty first frame or a denied confirmation of an
attach end it too; every other close or loss leaves it detached.

Gate (`internal/session/gate.go`): before every PTY start one `Light` run asks only the helper of
`osu`, the periodic run asks every helper. HD10 or a failed peer check of a session channel give
`helper_untrusted`, HD6 `subscription_login_detected`, HD11 at a place for all `shared_location`
(each ends all running sessions with `host_policy_violation`); HD11 of one session user refuses
new sessions of that session user and ends its running ones, no other session user is affected;
any other start-refusing finding refuses new sessions with `pty_failed`.
Every change of the result sends `report`.

## Computer sessions (CU-03)

Normative: [27-computer-use.md](../../docs/spec/27-computer-use.md); rulings:
[decisions.d/CU-03.md](../../docs/decisions.d/CU-03.md). Only with `host_service.computer_use`
(refused together with `host_service.owner_account`): the service opens the helper endpoint
(macOS `/Library/Application Support/bothy-host/computer/computer.sock`, Windows
`\\.\pipe\bothy-host-computer`, Linux `/run/bothy-host-computer/computer.sock` for the test peer
of `host_service.computer_test_peer` only) and admits the computer helper by the peer rule of 27 9.4
(console user, not the service user or a session user, the installed helper path with the rule of
HD10, the signing requirement of the build; the peer is the process the connection captured: macOS
audit token with its PID version, Windows the client process handle held from the accept; checked
again after `hello` and before every session); a refused peer is closed and logged with
`computer_peer_refused` and the step that refused it under `reason` (27 9.4); an admitted helper
is logged with `computer_helper_connected`, its end with `computer_helper_gone`. On Windows the host
service then starts the helper again through the MSI's scheduled task
`\bothy-host\computer-helper-start` (waits of 5 s to 10 min, at most five starts an hour, logged
with `computer_helper_restart` and `computer_helper_restart_capped`; 27 9.2, FIX-CU-HELPER-CRASH);
macOS has the LaunchAgent's `KeepAlive`. The helper's `hello` and `state` become the `report` object `computer`;
without the key nothing listens and the report carries no object `computer` (the server reads it as
`helper: absent`).

The enablement (27 4 item 1, [decisions.d/FIX-CU-ENABLE-PROOF.md](../../docs/decisions.d/FIX-CU-ENABLE-PROOF.md)):
the helper starts with its switch off whatever its state file says, because any process of the
console user can write that file. The host service keeps its own record in the state folder,
`computer-enablement.json`, per operating system account: on or off, the generation, and whether a
click or the administrator switched on. It records every switch the helper reports while connected
(a switch-on there is a click of the person) and every `computer.disable` of the server, also while
no helper is connected. When a helper connects after its start, the host service sends `enable`
with the recorded generation if the record says on; the helper obeys only when its own state file
says on as well, or when the administrator's grants file names its account with that generation.
An older helper that reports a switch-on from its file gets a `disable` unless the record says on
with the same generation. A hello whose file says on without a record is logged as
`computer_enablement_unconfirmed`; the other log codes are `computer_enablement_recorded`,
`_restored`, `_granted`, `_revoked`, `_grant_stale` (a request whose generation the helper would
refuse; run the command again) and `_not_saved`, with the account under `os_user` and the
generation.

For a machine nobody sits at (a server whose settings window is out of reach), an administrator
switches on with `sudo bothy-host computer enable --account <name>` (Windows: an elevated prompt).
It writes the request with a generation above every one the record knows into the grants file
`computer-enable.json` next to the configuration file (macOS `/Library/Application
Support/bothy-host/`, Windows `%ProgramFiles%\bothy-host\`, mode `0644`: only an administrator
writes it, the helper of every account reads it) and restarts the host service; the host service
applies it when the helper of that account connects, logs `computer_enablement_granted`, and the
server sees the switch in the reported object `computer` and audits the change with
`host.connect`. A process of the account without administrator rights can neither write the
grants file nor the record. `computer disable --account <name>` writes a request to switch off the
same way; the request stands until the next one, so the helper obeys an `enable` with that
generation again only while its stored generation is below it.

`computer.open` checks helper, enablement and the controller lock (one live computer session per
host), shows the indicator and dials `/api/v1/hosts/computer-sessions/{session_id}/stream`; message
1 runs the checks of 27 5.3 with the prologue `bothy-computer/1` and the attach token
(`computer-session+jwt`, verified with the JWKS of purpose `terminal` of that connection). Frames
`0x20` to `0x25` (`internal/frame`, `frame.Decode` takes the session kind). Actions are mapped back
from screenshot pixels with scale IDs, images go out in `cu_image_data` chunks of at most
`frame.MaxImageChunk` bytes and live only in memory. A lock pauses the session (`screen_locked` per
action, every key released), the unlock resumes. Every end the host sees releases every key and
button, hides the indicator, sends `cu_state` `stopped` and exactly one `computer.ended` (none after
`computer.close`). The Linux test backend of the helper is
[test/computer_backend](test/computer_backend/README.md).

The other end of the stream is `bothy-computer-mcp` (CU-05), the stdio MCP server next to the
Claude Code runner: tools, request folder, key pinning, Noise initiator and image reassembly in
`internal/computermcp`, the command in [cmd/bothy-computer-mcp](cmd/bothy-computer-mcp/README.md).
It is built from this module and shipped with the host release, but it never runs inside the host
service.

## Session ops of the local channel

Kind `0x00` carries JSON ops `{"op","id","d"}`:

| Op | From | Body |
|---|---|---|
| `pty.start` | service | `session_id`, `profile`, `kind`, `declaration`, `program` and `args` (`command`), `workdir_index` and `workdir` (`claude`), `cols`, `rows`, `api_key` (only `claude` at `organization`) |
| `pty.resize` | service | `session_id`, `cols`, `rows` |
| `pty.stop` | service | `session_id`; ends the PTY with its whole tree at once |
| `pty.started` | helper | `session_id` |
| `pty.exited` | helper | `session_id`, `exit_code` (Unix: the status, or 128 plus the signal number; Windows: the exit code) |
| `pty.failed` | helper | `session_id`, `close_detail` (`pty_failed` or `shared_location`) |

Kind `0x01` carries one frame: the 16-byte session ID followed by the bytes of one `data` frame,
in both directions; the helper reads PTY output in chunks of at most `localchan.MaxData`, so the
body stays within the codec limit. The service reads `claude_api_key` for each start and sends it
only in that `pty.start`; the helper puts it only into that child's environment. With `claude`
the helper starts only when `workdir` is one of the working directories of its last `check.run`
and its identity equals the one it reported then. When the channel breaks the helper ends all its
PTYs with their trees, and the service ends their sessions with `process_exited`.

## Profiles and their environments

`internal/profiles` builds the start specification of each profile from scratch, never by
removing from an inherited environment; `TERM` is `xterm-256color` for every profile.

- Unix allow list: `HOME`, `USER`, `LOGNAME`, `SHELL` of the session user, `PATH` cleaned from the
  helper's environment (absolute, existing folders not writable by group or others, after
  resolution, without duplicates), `LANG`, `LC_*` and `TMPDIR` when present. Windows: the
  environment block of the helper's token without inheritance.
- `shell`: the login shell (`argv[0]` `-<name>`, listed in `/etc/shells`; Windows
  `powershell.exe -NoLogo`), working directory the home.
- `command`: the resolved `program` with `args`, working directory the home.
- `claude` at `organization`: exactly the resolved `host_service.claude_bin`, `PATH` the search
  list of HD6 first, `ANTHROPIC_API_KEY` from `claude_api_key`, `CLAUDE_CONFIG_DIR`
  `<home>/.config/bothy-host/claude`, working directory the entry `wdi` names; on Windows the
  OAuth and provider variables are removed from the block.
- `claude` at `personal`: the login shell runs `claude` from its own `PATH` with the
  `CLAUDE_CONFIG_DIR` the login-shell probe reported, which must resolve inside the home
  (`shared_location` otherwise); no key. OQ-03 found both login paths documented
  (`profiles.PersonalLoginDocumented`, docs/DECISIONS.md D-M2-45-1).
- `none` or an unknown declaration: no `claude` profile. `profiles.Offered` lists `claude` only
  when at least one session user has a working directory after HD7.

## Local confirmation

With `host_service.require_local_confirm = true` the service opens the confirmation endpoint and
asks before every PTY start and every replay of an attach; no agent, no answer within
`host_service.local_confirm_timeout` or a denial give `local_confirm_denied`. The person at the
machine runs `bothy-host confirm-agent` in their desktop session, started by an autostart entry
the operator creates (LaunchAgent, XDG autostart file, `Run` key; 16 4.4). The agent shows a
dialog with "deny" as default (macOS `osascript`, Linux `zenity` or `kdialog`, Windows
`MessageBoxW`) and denies without a dialog program. The endpoint admits only a user who is not
the service user, not a current or former session user and owns the active console session; it
checks this at the connection and before every request and logs `confirm_peer_refused`.

| | Linux | macOS | Windows |
|---|---|---|---|
| confirmation endpoint | `/run/bothy-host-confirm/confirm.sock` (`RuntimeDirectory=bothy-host-confirm`) | `/Library/Application Support/bothy-host/confirm/confirm.sock` (folder by `install`) | pipe `\\.\pipe\bothy-host-confirm` (`PIPE_REJECT_REMOTE_CLIENTS`) |
| console owner | user of the active `seat0` session (`loginctl`) | owner of `/dev/console` | user of the active console session |

## Owner account mode (ADR 0073)

`host_service.owner_account: <name>` makes the host service and its only session user the
existing account `<name>` of the instance owner, with administrator rights (docs/spec/24-terminal.md
2.4). `bothy-host install --owner-account`, run as that account, writes everything below its home
and starts a per-user service; nothing needs root:

| | macOS | Linux |
|---|---|---|
| program | `<home>/Library/Application Support/bothy-host/bin/bothy-host` (ad hoc signed, hardened runtime) | `<home>/.local/lib/bothy-host/bothy-host` |
| configuration | `<home>/Library/Application Support/bothy-host/config.yaml` | `<home>/.config/bothy-host/config.yaml` |
| state directory | `<home>/Library/Application Support/bothy-host/state` | `<home>/.local/state/bothy-host` |
| service | LaunchAgent `bothy-host` in `gui/<uid>` (`<home>/Library/LaunchAgents/bothy-host.plist`) | systemd user unit `bothy-host.service` (`Delegate=yes`) |
| PTY helper | child process `pty-helper --owner-account` on `<state>/run/helper-<name>.sock` (fd 3), ends when its standard input closes | same |

`install --owner-account` with a newer binary over the running installation is the update: it
replaces the binary and loads the service again (on macOS it waits until launchd has unloaded the
running one, see "Exit policy and the way per platform"); like every restart this ends the
running sessions of the host.

Without `--config` the commands find this configuration when the system file does not exist. The
self-checks pass with warnings where they would refuse the mode by design (HD1
`owner_account_mode`, HD2, HD3, HD9, the helper part of HD8, the HD10 codes
`peer_check_unavailable`, `ptrace_scope_low`, `helper_unprotected`, HD6 in the owner account);
HD1 fails with `owner_account_mismatch` when the service runs as another account. A token for
the account needs `own = true` (step 10a of 24 5.3). `require_local_confirm` and
`session-user` are not available in the mode; Windows does not support it.

## Platform specifics and limits

- Linux: the helper unit has `Delegate=yes`; the helper moves into the leaf `helper` of its
  cgroup and clones each session into `s-<session id>` (`CLONE_INTO_CGROUP`); the end writes
  `cgroup.kill`. Without a delegated cgroup v2 subtree the helper serves no session.
- macOS: each session is its own POSIX session; the end kills every process of the session user
  found by session, process group or parent chain in process table snapshots. The run file
  `<home>/.config/bothy-host/run/pty-sessions.json` (mode `0600`) lets the next helper start end
  trees that a killed helper left. Limit: a process that left the session with `setsid` after its
  parent ended is not found; it runs in the person's own session user like a long-running process.
  The run file lets the next start end recorded trees also when their leader is gone.
- Windows: ConPTY; the leader starts suspended, joins a Job Object with
  `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` and without breakaway, then runs; the end terminates the
  job. On Windows the unit tests of the packages listed in the job `host-trial-windows` of
  `ci.yml` pass on the hosted Windows Server runner (AUD-PKG-Q21/6); the tests of the other
  packages simulate Unix systems or modes and do not run there yet; the platform suite has no
  recorded passing run there, and no Windows 10 or 11 desktop run is recorded (see "Platform
  runs" below).
- Every end kills the tree at once, without a grace period.

## Commands

| Command | Who runs it | Exit codes |
|---|---|---|
| `install [--session-user <name>] [--drive-root <drive>] [--drive-root-confirm yes\|no] [--config <path>]` | administrator | `0`, `1`, `2` |
| `install --owner-account` | the owner's own account, never root (macOS, Linux) | `0`, `1`, `2` |
| `session-user add <name>`, `session-user remove <name>` | administrator | `0`, `1` (bound name), `2` |
| `computer enable --account <name>`, `computer disable --account <name>` `[--config <path>]` | administrator | `0`, `1`, `2` (also with `host_service.computer_use` off) |
| `restart [--config <path>]` | administrator, or the owner account in its mode | `0`, `1`, `2` |
| `pair --server <url> --code <code> [--ca-file <pem>]` | service user, or an administrator through the service | `0`, `1`, `2` |
| `doctor` | service user, or an administrator through the service | `0` passed, `1` a check failed, `2` |
| `run` | the service manager, as the service user | `0`, `1`, `78` refused start |
| `pty-helper --session-user <name>` | the service manager, as the session user | `0`, `1`, `2` |
| `confirm-agent` | the person at the machine, in their desktop session | `0`, `1` (endpoint unavailable), `2` |
| `version` | anyone | `0` (prints the version of the build, the content of `VERSION` in a release), `2` |

A command that needs administrator rights and lacks them exits `2` with
`bothy-host <command>: administrator rights required`. A refused start exits `78`; no service
definition restarts it, only `bothy-host restart` does.

## Release and packages (M7-23)

`make release-build VERSION=<x.y.z> OUT=<dir>` (tools/distribution/hostdist.py) writes the
release binaries `bothy-host_<v>_<os>_<arch>[.exe]` for darwin/arm64, darwin/amd64, linux/amd64,
linux/arm64 and windows/amd64, the binaries `bothy-computer-mcp_<v>_<os>_<arch>[.exe]` for the same
platforms (CU-05, not in the packages) and the packages `bothy-host_<v>_linux_<arch>.deb` and `.rpm` of
[infra/host](../../infra/host/README.md); `release-apple` (macOS) the signed and notarized
`.pkg` per architecture, `release-windows` the signed MSI. The packages carry the service
definitions of `install` only as references in `share/`; `install` writes the live ones. Builds are without cgo, with
`-trimpath -buildvcs=false`; `-ldflags -X` sets `internal/buildinfo.Version` from `VERSION` and
`internal/buildinfo.PackageKind` (`deb`, `rpm`, `pkg`, `msi`, empty for a release binary). The
trials: `make release-trial COMPONENT=host` at the root (binaries, Linux packages in containers,
signatures), `make trial-apple OUT=<dir>` and the CI jobs `host trial (macOS)` and `host trial
(Windows)` (only on disposable runners: they install the package). docs/operations/release.md
2.5 is the runbook.

The computer helpers (brief CU-02, [desktop/README.md](desktop/README.md)) are not published:
the release packages carry none (D-CU-01-29). On the owner's machines `make helper-macos`,
`helper-sign-macos` and `helper-package-macos` (macOS) and the `helper-*-windows` steps of
`hostdist.py` sign them and build a host package with the helper as an optional component, which
sets `host_service.computer_use` when selected.

Version below the minimum: the server closes with `4114` (or `hello` names no protocol version
of the host). The client ends all PTYs, does not reconnect, logs one line `update the host
service or the server` with `code=4114` and `update_path=<route of the package kind>`
(`buildinfo.UpdatePath`), and `run` exits `78`. The service never updates itself
(docs/spec/18-release.md 9.1).

## Identities, files and paths

| | Linux | macOS | Windows |
|---|---|---|---|
| service user | `bothy-host` (system user) | hidden user `bothy-host` | virtual account `NT SERVICE\bothy-host` |
| session users | `useradd --create-home --user-group`, home `0700` | hidden users, own primary group, not in `staff`, home `0700` | local accounts, password only for the service control manager, profile ACL only for the user |
| program | `/opt/bothy-host/bin/bothy-host` | `/Library/Application Support/bothy-host/bin/bothy-host` (ad hoc signed with the hardened runtime) | `%ProgramFiles%\bothy-host\bothy-host.exe` |
| configuration | `/etc/bothy-host/config.yaml` | `/Library/Application Support/bothy-host/config.yaml` | `%ProgramFiles%\bothy-host\config.yaml` |
| state directory | `/var/lib/bothy-host` | `/var/lib/bothy-host` | `%ProgramData%\bothy-host` (protected DACL) |
| host service | `bothy-host.service` | LaunchDaemon `bothy-host` | service `bothy-host` |
| helper per session user | `bothy-host-helper-<name>.socket` and `.service` | LaunchDaemon `bothy-host.helper.<name>` with `Sockets` | service `bothy-host-helper-<name>` |
| channel endpoint | `/run/bothy-host/helper-<name>.sock` | `/Library/Application Support/bothy-host/run/helper-<name>.sock` | pipe `\\.\pipe\bothy-host-helper-<name>` |
| admin endpoint | `<state>/admin.sock` (uid 0 only) | `<state>/admin.sock` (uid 0 only) | pipe `\\.\pipe\bothy-host-admin` (elevated only) |

State directory (`internal/state`): `keys` (both private keys, mode `0600`, on Windows a DPAPI
blob), `pairing.json`, `bindings.json`, `declaration.json`, `server_ca.pem` (the CA of
`pair --ca-file`, which the control connection trusts besides the system roots, M2-43),
`claude_api_key` (only at
`organization`, read for each start of the profile `claude`). Every one of these files is written
atomically. On macOS and Windows the directory also holds the log of the host service,
`bothy-host.log` and `bothy-host.log.1` (section "Logs").

## Configuration file

```yaml
host_service:
  session_users: [bothy-s-alex, bothy-s-sam]
  claude_bin: /opt/claude/bin/claude
  claude_workdirs:
    bothy-s-alex:
      - {display_name: Project A, path: /home/bothy-s-alex/project-a}
  profiles: [shell, claude, {name: top, display_name: Top, kind: command, program: /usr/bin/top}]
  auth_status_timeout: 30s
```

Every key is `host_service.<name>` of [24, section 17](../../docs/spec/24-terminal.md); unknown or
duplicate keys and wrong types are errors naming the key. The configuration is read at start only.

## Logs

`run` writes its log as JSON lines to standard error. Where the lines are kept:

| | Linux | macOS | Windows |
|---|---|---|---|
| host service | the journal (`journalctl -u bothy-host.service`; owner account mode: `journalctl --user -u bothy-host.service`) | `bothy-host.log` in the state directory | `bothy-host.log` in the state directory |

launchd drops the standard error of a job that names no file for it, and a Windows service has
none, so on macOS and Windows `run` writes every line also to `bothy-host.log` in the state
directory (mode `0600`; the directory is open only to the service user and administrators, in the
owner account mode to the account). A line that would grow the file past its bound (`logFileMax`
in `cmd/bothy-host/logfile.go`) first moves it to `bothy-host.log.1`, replacing that file, and
starts a new one. The lines before the configuration is read (`config_invalid`) and the lines of
a PTY helper go to standard error only: systemd keeps them, launchd and Windows do not. When the
file cannot be opened, `run` logs `log file unavailable` and goes on. `doctor` does not print the
place; it never prints a path.

## Doctor

`doctor` prints one line per entry (`HD<n> ok`, `HD<n> WARN <code>`, `HD<n> FAIL <code>` with
`session_user=`, `user=`, `drive=` or `item=`), the summary and the declaration in use; never a
path, a content or a value. The codes are the table "Codes of `doctor`" in 24 2.2. The report to
the server carries codes and, by the rule for names, the names of session users only. After the
summary follows the section `computer` (27 9.3; no HD check): `computer: off`, or the helper
installed, its path trusted, the build signed or development, the helper connected, switched on
with its generation, and the two permissions.

## Exit policy and the way per platform

- systemd: `Restart=on-failure`, `RestartPreventExitStatus=78`, no `NoNewPrivileges=` (HD3 must see
  a sudo rule); the helper sockets are created by systemd (`SocketUser=root`,
  `SocketGroup=bothy-host`, `SocketMode=0660`).
- launchd: `KeepAlive` `{Crashed: true}` and `GOTRACEBACK=crash`; the helper gets its listening
  socket on standard input (`inetdCompatibility`, `Wait = true`). `install` and `session-user add`
  unload a label that is loaded (`launchctl bootout`), wait until `launchctl print` no longer
  knows it and only then load it (`launchctl bootstrap`): `bootout` returns while launchd still
  ends the job, and a `bootstrap` in that time fails with exit code 5 and leaves the service
  unloaded. A service that does not unload within the bound of the executor ends the command with
  `the service did not unload`.
- Windows: failure actions on crashes only; a refused start stops with the service-specific code
  `78`; helper pipes are created with `FILE_FLAG_FIRST_PIPE_INSTANCE` and
  `PIPE_REJECT_REMOTE_CLIENTS`; the DACL of a helper service lets its session user only query it.
- Peer check: the helper passes one end of a `socketpair` (Linux, macOS); the service compares
  uid and PID of that end with the session user and the main PID of the helper service. Until a
  recorded platform run proves a platform, HD10 fails there with `peer_check_unavailable`. No
  platform is proven yet (`internal/buildinfo`), so a release build gives a terminal only in the
  owner account mode, where this code is a warning; the builds of the test suites carry the
  platform-suite mark.

## Layout

| Path | Content |
|---|---|
| `cmd/bothy-host/` | the commands |
| `internal/noise/`, `internal/frame/`, `internal/fingerprint/` | Noise core (M2-38) |
| `internal/buildinfo/` | version and platform, the list of platforms with a proven peer check |
| `internal/clock/` (+ `clocktest`) | time source and fake clock |
| `internal/config/` | the configuration file, editing that keeps comments |
| `internal/state/` | the state directory |
| `internal/hostos/` (+ `hostostest`) | port to the operating system and its fake |
| `internal/doctor/` | HD1 to HD11, report, local output, the entry scan |
| `internal/localchan/` | local channel, peer check, admin endpoint, codec |
| `internal/winpipe/` | named pipe of Windows with overlapped handles, shared by the local channel and the confirmation endpoint |
| `internal/helper/` | the `pty-helper` process |
| `internal/install/` | plans and executors, service definitions in `units/` |
| `internal/startup/` | `run`, the `Control` port and `NoControl` |
| `internal/control/` (+ `controltest`) | the control connection (M2-43) and its TLS fake server |
| `internal/pairing/` | `pair` |
| `internal/session/` (+ `sessiontest`) | session manager, data connections, token check, gate, scrollback, timers (M2-45); fake server and Go test device |
| `internal/pty/` | PTY and process tree per platform (cgroup, process group and run file, Job Object) |
| `internal/profiles/` | offered profiles, start specifications and allow-list environments |
| `internal/confirm/` | confirmation endpoint, peer rule and the agent with its dialogs |
| `desktop/` | the computer helpers for macOS (Swift) and Windows (C++), [README](desktop/README.md) (CU-02) |
| `testdata/computer/` | the channel vectors of the helper channel (27 9.4) |
| `internal/computer/` | computer sessions (CU-03): manager, session, helper channel, peer rule, scale map, chunking, attach token check |
| `internal/computermcp/` | `bothy-computer-mcp` (CU-05): MCP over stdio, tools, request folder client, pin store, attach client and Noise initiator |
| `cmd/bothy-computer-mcp/` | the command of the MCP server of computer use ([README](cmd/bothy-computer-mcp/README.md)) |
| `testdata/fakeclaude/` | stand-in for `claude auth status` ([README](testdata/fakeclaude/README.md)) |
| `test/platform/` | the platform suite (build tag `platform`), its marker guard (`guard.go`, untagged) and the accounts it creates (`accounts.go`, untagged) |
| `test/computer_backend/` | Linux test backend of the computer helper (Python, python-xlib and XTEST) and the fixture app ([README](test/computer_backend/README.md)) |
| `test/computermcp/` | end-to-end test of `bothy-computer-mcp` (build tag `computere2e`) and `run.sh`, its throwaway container (`make computer-mcp-e2e`) |
| `test/noisedevice/` | the Noise sidecar of the Go test device of the terminal suite in `services/server/test/terminal` (M2-48): JSON lines on stdin and stdout, `internal/noise` and `internal/frame` unchanged |
| `.go-arch-lint.yml` | architecture rules, maintained by hand, one component per package |

What the Noise core packages guarantee: no network, no process start, no logs; error texts name
codes, lengths and type bytes, never payload, plaintext, keys or tokens. After a failed handshake
step or a failed decryption the object refuses every further call.

## Development

```sh
cd services/host
GOTOOLCHAIN=local go test -race ./...
GOTOOLCHAIN=local go test -run='^$' -fuzz=FuzzDecodeMessage -fuzztime=60s ./internal/localchan
GOTOOLCHAIN=local go test -run='^$' -fuzz=FuzzDecodeServerFrame -fuzztime=60s ./internal/control
GOTOOLCHAIN=local go test -run='^$' -fuzz=FuzzVerifySessionToken -fuzztime=60s ./internal/session
GOTOOLCHAIN=local go test -run TestReloadOverARunningLaunchdJob ./internal/install -launchd  # macOS, see below
make release-build VERSION=$(cat VERSION) OUT=<dir>   # binaries for five platforms, .deb and .rpm
make platform-test                                   # only on a disposable machine, see below
make platform-bundle OUT=<dir> [GOOS=<os> GOARCH=<arch>]  # build a platform run, run nothing
```

The platform suite needs administrator rights and creates and deletes users, services and ACLs.
It runs only on disposable machines, never on a workstation: as the Linux bundle in a host
container of the terminal suite in every `make check`, and in the workflow `host-platform.yml`
on throwaway GitHub-hosted runners (docs/DECISIONS.md D-M2-42-19).

Platform runs: no platform has a recorded passing run of `host-platform.yml` yet, so the list
of platforms with a proven peer check (`internal/buildinfo`) is empty and the suite proves the
host-local parts only in the Linux container. Plan row V1-13 tracks the work; the causes found
so far, what is fixed and what is open per system are in
[decisions.d/AUD-misc-misc-01.md](../../docs/decisions.d/AUD-misc-misc-01.md). On a Linux
machine the folders above `/opt/bothy-host/bin` must belong to root and be writable by no one
else, as on a stock system: the hosted Ubuntu image opens `/opt` to every user, and the service
then refuses to start with `helper_untrusted` and `program_location_untrusted`, so the workflow
gives `/opt` back to root before the suite.

`TestReloadOverARunningLaunchdJob` (macOS) runs the steps `install` uses to load a service twice
against the real launchd: it loads a scratch job with a label of its own into the launchd domain
of the calling account, without administrator rights, and removes it again. It runs only with
the test flag `-launchd`; `host-platform.yml` runs it on the macOS runner.

Platform bundle (M2-48): `make -C services/host platform-bundle OUT=<dir> [GOOS=<os>
GOARCH=<arch>]` builds, without running anything, every file a platform run needs: `bothy-host`
with the platform-suite mark, the Fake-`claude` and its `node` build, the fakes of the suite
(`suite-claude`, `bighome`), the test binary of
`test/platform` and the test binaries of `internal/pty`, `internal/session`, `internal/profiles`
and `internal/confirm`, `run.sh` (`run.ps1` on Windows) and `bundle.json` with the commit, the Go
version and the SHA-256 of every file. Without `OUT` it is a usage error (exit `2`).
`make platform-test` builds the bundle of the build host and runs it, so both paths execute the
same files. The terminal suite runs the Linux bundle as root in a fresh host container in every
`make check` (`services/server/test/terminal/e2e/hostplatform`); the same bundle, built for the
platform, runs on disposable macOS, Windows 10 and Windows 11 test machines with `run.sh suite` or
`run.ps1 suite` as administrator and writes the result file.

Marker guard: the platform test binary refuses to run unless the marker file
`/etc/termsuite-disposable` (Windows `%ProgramData%\termsuite-disposable`) exists; without it it
prints `platform: not a disposable test machine (marker file missing)` and exits `2`
(`test/platform/guard.go`, tested in every `make check`). The host image of the terminal suite
carries the marker; on a disposable test machine the run's operator creates it before the run, on
no other machine.
