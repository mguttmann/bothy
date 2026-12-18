# Hermes update with the Hermes adapter

How a Hermes Agent version update of an installation with the Hermes adapter
(`plugins/hermes-adapter`) runs in about 30 minutes. Two sides work together: the **Hermes
side** (whoever updates the Hermes installation and restarts its gateways, with its own
runbook) and the **adapter side** (whoever maintains the adapter in this repository). Nothing
runs on a schedule: the update starts when the owner calls it, and nothing else changes on
either side in the same window. Rulings: `docs/decisions.d/HERMES-FAST-UPDATE.md` and
`docs/decisions.d/HERMES-FAST-UPDATE-CI.md`.

## The flow

1. **Canary (Hermes side).** Check out the new Hermes release into a directory of its own (the
   canary) and create its environment the way the installation does. Hand over the canary path
   and the path of its Python.
2. **Compatibility check (adapter side, a few seconds).** In a clean checkout of the adapter
   commit that production runs or will run:

   ```sh
   plugins/hermes-adapter/ops/hermes-compat --canary <canary> --python <canary python> \
     --out <handoff dir>/bothy.json
   ```

   Hand over `bothy.json` (adapter path, adapter commit, result).
3. **Green (`"result": "passt"`, exit 0).** The Hermes side switches to the new release, and for
   each profile with the adapter: restart the gateway, then run `check-profile` (below). If the
   adapter commit changes in the same step, run `install-profile` before the restart. A failed
   `check-profile`: `rollback-profile`, restart, `check-profile` again, and the Hermes side
   decides whether Hermes goes back too.
4. **Red (exit 1).** The report lists each broken Hermes symbol with module, name, reason and
   whether Hermes publishes it (`public`). The adapter side fixes the adapter in
   `plugins/hermes-adapter/src/bothy_hermes_adapter/hermes_internals.py` (usually a fallback
   name for a moved symbol) and its stubs, runs the compat check again until it passes, and
   lands the fix as a pull request that only touches the adapter: its CI runs the fast lane
   (the adapter suite and the gates, not the server, apps, platform and tools jobs). Then
   `install-profile` with the new commit, and on with step 3. Hermes switches only after the
   adapter fix is installed; the adapter keeps the older names, so the fixed adapter also runs
   on the old Hermes.
5. **Exit 2** of any command is a usage or environment error (a wrong path, an interpreter
   without the SDK's dependencies): fix the call, nothing was changed.

`stub_drift` in a passing report lists signatures that only gained parameters with defaults:
no break, but the adapter's stubs and its pin follow in the next adapter change.

## Commands

All commands are in `plugins/hermes-adapter/ops/` and need Python 3.11 or newer
(`BOTHY_OPS_PYTHON` names one; otherwise the newest `python3.x` on the `PATH`). None of them
restarts a gateway. The profile home is `$BOTHY_HERMES_PROFILES/<profile>`, by default
`~/.hermes/profiles/<profile>`. Exit codes: 0 success, 1 failure, 2 usage or environment error.

### hermes-compat

`hermes-compat --canary <hermes checkout> --python <interpreter> --out <file>`

Checks, in `<interpreter>` with the checkout first on its path, that every Hermes symbol the
adapter declares resolves, that every stubbed signature matches, and that the adapter's
platform module imports. Read-only against the checkout (no byte code, a throwaway `HOME` and
`HERMES_HOME`, no gateway). The JSON report:

| Key | Content |
|---|---|
| `result` | `passt`, `broken` or `error` |
| `broken` | one `{module, name, reason, public}` per broken symbol; `public` is `true` when Hermes lists it as public plugin API, `false` when not, `null` when Hermes has no list |
| `stub_drift` | signatures that only added parameters with defaults (no break) |
| `adapter_path`, `adapter_commit` | the adapter checkout and its commit (`-dirty` with local changes) |
| `hermes_canary`, `hermes_commit`, `hermes_version` | the checked Hermes |
| `tested_versions`, `version_tested` | the releases the adapter was tested against, and whether the canary is one |
| `fallbacks_used` | symbols found only under an older name |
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

### rollback-profile

`rollback-profile --profile <p>`

Puts `packages.json.previous` back (exit 0, also when it is already back; 1 when there is none).
Restart the gateway afterwards.

### check-profile

`check-profile --profile <p> [--since 'YYYY-MM-DD HH:MM:SS'] [--wait <seconds>] [--python <interpreter>]`

After the restart: takes the newest gateway start (`Starting Hermes Gateway`) in the profile's
`logs/gateway.log` since `--since` (default: the last `install-profile` or `rollback-profile`)
and waits up to `--wait` seconds (120) for the line `bothy connected` after it; no start since
then fails (the gateway was not restarted). It then fails on any line since that start that
names missing Hermes internals, a failed connect, `runtime_version_untested`, `not connected`,
or an error of the adapter or the SDK, on a platform state other than `connected` in
`gateway_state.json`, and, with an interpreter, on a problem of the install doctor.

## What is not covered

No command sends a message or runs a turn: there is no test account and no local entry into a
running gateway (D-HERMES-FAST-UPDATE-7). A turn with text and voice through the real secret
scope and speech to text of a running profile is proven only by real use after the switch; the
Fake-Hermes suite runs turns, voice and the secret scope against the pinned Hermes with a fake
model.
