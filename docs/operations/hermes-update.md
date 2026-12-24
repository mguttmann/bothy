# Hermes update with the Hermes adapter

How a Hermes Agent version update of an installation with the Hermes adapter
(`plugins/hermes-adapter`) runs on the owner's call, with the goal of about 30 minutes. Two sides work together: the **Hermes
side** (whoever updates the Hermes installation and restarts its gateways, with its own
runbook) and the **adapter side** (whoever maintains the adapter in this repository). Nothing
runs on a schedule: the update starts when the owner calls it, and nothing else changes on
either side in the same window. Rulings: `docs/decisions.d/HERMES-FAST-UPDATE.md` and
`docs/decisions.d/HERMES-FAST-UPDATE-CI.md`.

## The flow

1. **Canary (Hermes side).** Check out the new Hermes release into a directory of its own (the
   canary) and create its environment the way the installation does. Hand over the canary path
   and the path of its Python.

2. **Compatibility check (adapter side; the test suite takes most of its time).** In a clean
   checkout of the adapter commit that production runs or will run:

   ```sh
   plugins/hermes-adapter/ops/hermes-compat --canary <canary> --python <canary python> \
     --out <handoff dir>/bothy.json
   ```

   Hand over `bothy.json` (adapter path, adapter commit, result). The canary must be a clean git
   checkout: the test suite installs its HEAD commit.

3. **Green (`"result": "passt"`, exit 0).** The Hermes side switches to the new release, and for
   each profile with the adapter: restart the gateway, then run `check-profile` (below). If the
   adapter commit changes in the same step, run `install-profile` while the gateway is stopped,
   before it starts again (see "Rule for callers" under `install-profile`). A failed
   `check-profile`: `rollback-profile`, restart, `check-profile` again, and the Hermes side
   decides whether Hermes goes back too.

4. **Red (exit 1).** The report lists each broken Hermes symbol with module, name, reason and
   whether Hermes publishes it (`public`), or the failed tests of the suite (`suite.failed`,
   with the log next to the report). The adapter side fixes the adapter in
   `plugins/hermes-adapter/src/bothy_hermes_adapter/hermes_internals.py` (usually a fallback
   name for a moved symbol) and its stubs, runs the compat check again until it passes, and
   lands the fix as a pull request that only touches the adapter: its CI runs the fast lane
   (the adapter suite and the gates, not the server, apps, platform and tools jobs). Then stop
   the profile's gateway, `install-profile` with the new commit, and on with step 3. Hermes
   switches only after the adapter fix is installed; the adapter keeps the older names, so the
   fixed adapter also runs on the old Hermes.

5. **Exit 2** of any command is a usage or environment error (a wrong path, an interpreter
   without the SDK's dependencies): fix the call, nothing was changed.

`stub_drift` in a passing report lists signatures that only gained parameters with defaults:
no break. The adapter's stubs follow when its pin moves. A new stub parameter that an older
Hermes lacks goes into `hermes_internals.NEWER_PARAMETERS` in the same change, provided the
adapter never passes it; otherwise this check reports the older Hermes as broken
(D-HERMES-PIN-064c0c9df2d1-1).

## Commands

All commands are in `plugins/hermes-adapter/ops/` and need Python 3.11 or newer
(`BOTHY_OPS_PYTHON` names one; otherwise the newest `python3.x` on the `PATH`). None of them
restarts a gateway. The profile home is `$BOTHY_HERMES_PROFILES/<profile>`, by default
`~/.hermes/profiles/<profile>`. Exit codes: 0 success, 1 failure, 2 usage or environment error.

### hermes-compat

`hermes-compat --canary <hermes checkout> --python <interpreter> --out <file> [--no-suite]`

Two steps, both read-only against the checkout:

1. **Symbol check.** In `<interpreter>` with the checkout first on its path: every Hermes symbol
   the adapter declares (`hermes_internals.INTERNALS`) resolves, every stubbed signature
   matches, the adapter's platform module imports. No byte code, a throwaway `HOME` and
   `HERMES_HOME`, no gateway; a few seconds. Until the suite has written its verdict the report
   says `error`, so a suite that cannot start (no `uv`, no lock sync, a crash) leaves `error`
   and exit 2, never a passing report.
2. **Test suite**, only after a passed symbol check: the adapter's unit tests and Fake-Hermes
   scenarios (`tests/unit`, `tests/fake_hermes`) in the adapter's development environment
   (`uv` on the `PATH`). The scenarios fetch the canary's HEAD commit from the checkout, install
   it from the canary's own lock with `<interpreter>` into a throwaway directory (the canary's
   own environment stays untouched, since the scenarios add the adapter to the environment
   they run), and drive real gateways of that Hermes with the adapter against a fake Bothy
   server and a fake model: text turns, voice, commands, approvals, sessions, the secret scope
   and the error paths. The log is `<file>.suite.log`. `--no-suite` skips this step; it is for
   the adapter's own tests of the command, never for an update decision.

The JSON report:

| Key | Content |
|---|---|
| `result` | `passt`, `broken` or `error` |
| `broken` | one `{module, name, reason, public}` per broken symbol; `public` is `true` when Hermes lists it as public plugin API, `false` when not, `null` when Hermes has no list |
| `stub_drift` | signatures that only added parameters with defaults (no break) |
| `adapter_path`, `adapter_commit` | the adapter checkout and its commit (`-dirty` with local changes) |
| `hermes_canary`, `hermes_commit`, `hermes_version` | the checked Hermes |
| `tested_versions`, `version_tested` | the releases the adapter was tested against, and whether the canary is one |
| `fallbacks_used` | symbols found only under an older name |
| `symbol_check` | `passt` when the symbol check passed and the suite followed |
| `suite` | `ran`, `paths`, `exit_code`, `tests`, `skipped`, `failed` (test ids), `duration_s`, `log`; `{ran: false, error, log}` when it could not start; absent with `--no-suite`, inside the suite (`HERMES_COMPAT_IN_SUITE`) or after a failed symbol check |
| `error` | the reason of an `error` |

### install-profile

`install-profile --profile <p> --path <adapter checkout> --commit <sha> [--python <interpreter>]`

Points the profile's adapter plugin at the source trees of `<adapter checkout>`, which must be a
clean checkout of `<sha>`, and keeps the state before as `packages.json.previous`. With an
interpreter (`--python` or `BOTHY_HERMES_PYTHON`, the Python of the profile's gateway) it runs
the install doctor and puts the state before back when the doctor fails (exit 1). Idempotent: a
second call with the same commit changes nothing. Use one checkout per commit: a checkout that
moved to another commit after its install is refused (exit 2), since a rollback would then skip
the commit the gateway ran. `packages.json.previous` is written only after a passed doctor, so a
failed install keeps the older rollback target. Restart the gateway afterwards.

Where the checkout lives: the Hermes side's runbook takes adapter checkouts only directly under
its fixed adapter root, as `<adapter root>/<short sha>`, one clean checkout per commit, and stops
in its step 1 for a checkout anywhere else (for example a worktree in another directory). On
2026-12-19 it used the checkout of commit `03187cedf`
(`03187cedff9dd806b76ef5bda0ad1163ac9b0e5f`).

Side effects of the doctor: it loads Hermes' config loader with the profile home as
`HERMES_HOME`, which writes into that home: `backups/config/config.yaml.good.*`,
`cache/oauth_heal_clean.json`, the modification time of `auth.lock`, `runtime/provider-plugins`,
and `__pycache__` directories unless the doctor's Python runs with `-B`. The doctor is a child
process with an environment of its own, so a caller's `python -B` or `PYTHONDONTWRITEBYTECODE`
does not reach it: the interpreter named by `--python` must apply `-B` itself (a wrapper).
`check-profile` with an interpreter runs the same doctor.

Rule for callers: run `install-profile` only while the profile's gateways are stopped, never
against a running gateway, and always with an interpreter, never in skip mode (no `--python`
and no `BOTHY_HERMES_PYTHON`). The Hermes side's runbook calls it only in its step 12, with the
gateways stopped and with `python -B`.

### rollback-profile

`rollback-profile --profile <p>`

Puts `packages.json.previous` back (exit 0, also when it is already back; 1 when there is none).
Restart the gateway afterwards.

### check-profile

`check-profile --profile <p> [--since 'YYYY-MM-DD HH:MM:SS'] [--wait <seconds>] [--python <interpreter>]`

After the restart: takes the newest gateway start (`Starting Hermes Gateway`) in the profile's
`logs/gateway.log` since `--since` (default: the last `install-profile` or `rollback-profile`) and
waits up to `--wait` seconds (120) for the line `bothy connected` after it and for the platform to
leave the state `retrying`, which Hermes shows until the server's event source is ready; no start
since then fails (the gateway was not restarted). It then fails on any line since that start that
names missing Hermes internals, a failed connect, `runtime_version_untested`, `not connected`, or
an error of the adapter or the SDK (an `ERROR` record of their loggers or an exception they name),
on a missing `gateway_state.json` or a platform state other than `connected` in it, and, with an
interpreter, on a problem of the install doctor.

### What the suite catches and what it cannot

It catches a change of Hermes' behaviour on a path a test of the adapter drives: a turn that no
longer ends, a reply, approval or clarify card that no longer arrives, a changed session or
command flow, voice that no longer reaches the turn, a secret that no longer resolves in the
profile scope, an error text that is no longer sent. Example: Hermes v1.0.7 sends the error
notice of a failed turn only to a sender the gateway's own authorization admits
(`sender_may_see_activity`); the scenario of a failed model request shows whether a Bothy
event still gets its notice.

It cannot catch:

- a path no test drives (a Hermes feature the adapter never touches in a scenario);
- the live configuration of a profile (its `config.yaml`, `.env`, allow lists, enabled
  toolsets), which the scenarios replace with their own;
- the real speech-to-text provider and the real model provider (the scenarios use the local
  fallback and a fake model);
- the network and the real Bothy server (a fake server; the end-to-end tests against a real
  server are not part of it);
- load, timing and long-running effects (memory, reconnects over hours).

`check-profile` after the restart covers the live side only as far as the logs show it.

## What is not covered

No command sends a message or runs a turn: there is no test account and no local entry into a
running gateway (D-HERMES-FAST-UPDATE-7). A turn with text and voice through the real secret
scope and speech to text of a running profile is proven only by real use after the switch; the
Fake-Hermes suite runs turns, voice and the secret scope against the pinned Hermes with a fake
model.
