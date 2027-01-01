# SPDX-License-Identifier: Apache-2.0
"""Fake-Hermes kit: the pinned Hermes Agent in a subprocess with the adapter (Design note 20).

Pin, provisioning and isolation are M2-32's (``hermes_harness``): the session fixture `world`
provisions the pinned version once into a temporary root outside the repository, adds exactly
what the adapter needs to that throwaway environment (``attrs`` and ``coverage`` at the locked
versions, and a ``.pth`` file with the source trees of the SDK and the adapter) and takes the
integrity snapshots after that. `HermesRig` gives one test a throwaway Hermes home configured
by the adapter's own installer, the fake model of M2-32 with fake credentials, the egress
recorder, the SDK's FakeServer on ``127.0.0.1`` with a wall clock, and the gateway process group
under the macOS sandbox, started through a launcher that runs Hermes' plugin discovery on the
main thread (`write_gateway_launcher`) and started again when Hermes came up without the
adapter's platform or reported a tool module it could not import (`_start_gateway`); it stops
the group by its ID and moves the coverage data of the subprocess next to the main data file,
so ``platform.py`` and ``hermes_config.py`` count.

Without the pinned Hermes the tests fail, they never skip (P-09 applied).
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import shutil
import subprocess
import tomllib
from collections.abc import AsyncIterator, Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import follow_release
import pytest
import yaml
from bothy_sdk.ids import uuid7
from bothy_sdk.testing._fake_world import RunRecord
from bothy_sdk.testing._patience import eventually
from bothy_sdk.testing.doubles import FakeClock
from bothy_sdk.testing.fakeserver import FakeServer, Triggered
from hermes_harness import fake_model as _fake_model
from hermes_harness.egress import EgressRecorder
from hermes_harness.environment import ThrowawayHomes, build_environment, interpreter_dirs
from hermes_harness.fake_model import (
    CONTEXT_LENGTH,
    MODEL_NAME,
    FakeCredentials,
    FakeModel,
    ScriptTurn,
)
from hermes_harness.fixtures import make_root
from hermes_harness.gateway import HermesGateway
from hermes_harness.integrity import (
    CheckoutState,
    assert_unchanged,
    installed_digest,
    restore_writable,
    snapshot_checkout,
)
from hermes_harness.pin import PIN_FILE, HermesPin, load_pin
from hermes_harness.provision import HermesInstall, provision, release
from hermes_harness.sandbox import sandbox_profile, wrap_command
from release_retry import with_release_retry

COMPONENT = Path(__file__).resolve().parents[1]
REPO = COMPONENT.parents[1]
SDK_SRC = REPO / "sdk" / "python" / "src"
ADAPTER_SRC = COMPONENT / "src"
PLATFORM_KEY = "bothy"
#: Distributions the adapter adds to the Hermes environment (11 11.3): nothing else may change.
ADDED = ("attrs", "coverage")
#: Gateway starts before a run gives up: Hermes can start without the adapter's platform, exit
#: early or fail an import of a tool module on a loaded machine (D-M2-33-14, D-HERMES-COMPAT-7,
#: FMR1705/3). The import race of Hermes' plugin discovery at start is gone with the gateway
#: launcher (FIX-FH22/1).
_START_ATTEMPTS = 5
_NO_PLATFORM = "No messaging platforms enabled."
#: Hermes' log line for a tool module whose import failed while it collected its tools
#: (``discover_builtin_tools``), after which it goes on. Hermes collects them on a thread of its
#: start while the main thread imports the platform adapters, and one of the overlapping first
#: imports can fail. Every Fake-Hermes test that failed on main after such a start had this line
#: in its gateway log; how the failed import leads to the failed test is not shown, so the line
#: is the sign the start loop goes by (docs/decisions.d/FIX-MAIN-RED-1705.md). The Fake-Hermes
#: test ``test_pinned_hermes_names_a_tool_module_it_could_not_import`` holds the line to the pin.
_TOOL_IMPORT_FAILED = "Could not import tool module"
#: Timings of the FakeServer that differ from its defaults. The adapter sends its first heartbeat
#: after a random part of the interval (04 6.3), and every gateway start waits for that heartbeat:
#: 15 s on average at the default of 30 s. The miss limit keeps the server's deadline (interval
#: times limit + 1) at the 90 s of the defaults; the interval stays well above the time a
#: synchronous installer call holds the event loop of the FakeServer, because the adapter
#: reconnects when an interval passes without an acknowledgement.
FAKE_TIMINGS = {
    "agent.invocation_token_ttl": 3600,
    "sync.heartbeat_interval": 10,
    "sync.heartbeat_miss_limit": 8,
}
_CREDENTIAL_NAMES = {"anthropic_api_key": "ANTHROPIC_API_KEY", "anthropic_oauth": "ANTHROPIC_TOKEN"}


class WallClock(FakeClock):
    """The FakeServer's clock in wall time: tokens fit the subprocess's real clock.

    Sleeps still wait for `advance`, so no redelivery or grace timer fires by itself.
    """

    def __init__(self) -> None:
        super().__init__(datetime.now(UTC))

    def now(self) -> datetime:
        return datetime.now(UTC) + timedelta(seconds=self.monotonic())


def _locked_versions(names: Sequence[str]) -> dict[str, str]:
    lock = tomllib.loads((COMPONENT / "uv.lock").read_text(encoding="utf-8"))
    found = {p["name"]: p["version"] for p in lock["package"] if p["name"] in names}
    missing = sorted(set(names) - set(found))
    if missing:
        raise AssertionError(f"not in uv.lock: {missing}")
    return found


def _freeze(python: Path) -> dict[str, str]:
    # Only distributions installed in the environment: the source trees on the .pth path may
    # carry build metadata of a local editable install (an egg-info next to the package).
    script = (
        "import importlib.metadata as m, json, sys\n"
        "print(json.dumps({d.metadata['Name'].lower(): d.version for d in m.distributions()\n"
        "    if str(getattr(d, '_path', '')).startswith(sys.prefix)}))"
    )
    out = subprocess.run(
        [str(python), "-c", script], capture_output=True, text=True, check=True, env=_bare_env()
    )
    data: dict[str, str] = json.loads(out.stdout)
    return data


def newest_release(pin: HermesPin) -> HermesPin:
    """The newest release tag of the pinned repository (``--hermes-version=latest``, 09 17.1).

    A release tag is ``v`` and dot-separated numbers only: release candidates
    (``rc.1-v0.22.5``), canaries (``v0.22.5+canary.<stamp>``) and other refs never count.
    An unpinned download: a manual switch, never part of ``make check``.
    """
    git = shutil.which("git")
    if git is None:
        raise AssertionError("git is required")
    out = subprocess.run(
        [git, "ls-remote", "--tags", pin.repository],
        capture_output=True,
        text=True,
        check=True,
        env={**_bare_env(), "GIT_TERMINAL_PROMPT": "0"},
    ).stdout
    try:
        newest = follow_release.newest_in(out)
    except follow_release.FollowReleaseError as exc:
        raise AssertionError(str(exc)) from None
    return dataclasses.replace(pin, tag=newest.tag, commit=newest.commit)


def canary_pin(pin: HermesPin, canary: Path, python: str | None) -> HermesPin:
    """The pin of a local Hermes checkout's HEAD (``--hermes-canary``, hermes-compat).

    The provisioning fetches that commit from the checkout (reading it only) and installs it
    from the checkout's own lock with the interpreter ``python`` of the checkout's environment.
    A checkout with local changes is refused: the commit is what gets installed.
    """
    if not python:
        raise AssertionError("--hermes-canary needs --hermes-python")
    git = shutil.which("git")
    if git is None:
        raise AssertionError("git is required")
    path = canary.resolve()
    env = _bare_env()

    def run(*args: str) -> str:
        done = subprocess.run(
            [git, "--no-optional-locks", "-C", str(path), *args],
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        if done.returncode != 0:
            raise AssertionError(f"{path}: git {args[0]} failed: {done.stderr.strip()}")
        return done.stdout

    if run("status", "--porcelain", "--untracked-files=no").strip():
        raise AssertionError(f"{path} has local changes: the suite installs its HEAD commit")
    commit = run("rev-parse", "HEAD").strip()
    return dataclasses.replace(
        pin, repository=path.as_uri(), tag=None, commit=commit, python=python
    )


def _bare_env() -> dict[str, str]:
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}


@dataclass
class HermesWorld:
    """The provisioned pinned version with the adapter's additions."""

    install: HermesInstall
    root: Path
    python: Path
    before: dict[str, str]
    after: dict[str, str]
    checkout: CheckoutState
    digest: str
    coverage_rc: Path
    coverage_dir: Path
    count: int = 0

    def next_dir(self) -> Path:
        self.count += 1
        return self.root / f"{self.count:02d}"


#: Coverage of the Hermes processes: started from a ``.pth`` file when ``COVERAGE_PROCESS_START``
#: is set, and saved before ``os._exit``, which the gateway ends with (atexit never runs there).
_COVERAGE_STARTUP = """\
# SPDX-License-Identifier: Apache-2.0
\"\"\"Coverage of a Hermes process of the Fake-Hermes tests (written by the test harness).\"\"\"
import os

import coverage

# The coverage distribution may start measuring from its own .pth file first; then
# process_startup returns None and keeps the running instance on itself.
_cov = coverage.process_startup() or getattr(coverage.process_startup, "coverage", None)
if _cov is not None:
    _exit = os._exit

    def _saving_exit(code, _exit=_exit, _cov=_cov):
        try:
            _cov.stop()
            _cov.save()
        finally:
            _exit(code)

    os._exit = _saving_exit
"""


#: Hermes' own CLI entry (``bin/hermes``) with its plugin discovery on the main thread. Hermes
#: starts the discovery in a background thread while its main thread still imports the gateway,
#: and every gateway consumer joins it (``discover_plugins``), so the thread only overlaps the
#: two. On a loaded machine those overlapping first imports of Hermes' own modules end in a
#: ``KeyError`` of the import system or an error of a partly imported module, and the gateway
#: exits before any platform starts (docs/decisions.d/FIX-main-fake-hermes-v022.md). Without the
#: thread the gateway runs the same discovery at its first ``discover_plugins`` call.
_GATEWAY_LAUNCHER = """\
# SPDX-License-Identifier: Apache-2.0
\"\"\"Hermes' CLI entry, plugin discovery on the main thread (written by the test harness).\"\"\"
import sys
from pathlib import Path

from hermes_cli.main import main
from hermes_cli import plugins

if not callable(getattr(plugins, "start_background_plugin_discovery", None)):
    sys.exit("hermes_cli.plugins.start_background_plugin_discovery is gone: adapt the launcher")
plugins.start_background_plugin_discovery = lambda: None
sys.argv[0] = str(Path(__file__).with_name("hermes"))
sys.exit(main())
"""
GATEWAY_LAUNCHER = "bothy-hermes-gateway"


def write_gateway_launcher(bin_dir: Path) -> Path:
    """Write the gateway launcher next to the ``hermes`` entry in ``bin_dir`` and return it."""
    launcher = bin_dir / GATEWAY_LAUNCHER
    launcher.write_text(_GATEWAY_LAUNCHER, encoding="utf-8")
    return launcher


def _site_packages(venv: Path) -> Path:
    found = sorted(venv.glob("lib/python*/site-packages"))
    if not found:
        raise AssertionError("no site-packages in the throwaway venv")
    return found[0]


def _add_adapter(install: HermesInstall, root: Path) -> tuple[Path, Path]:
    uv = shutil.which("uv")
    if uv is None:
        raise AssertionError("uv is required")
    python = install.venv / "bin" / "python"
    versions = _locked_versions(ADDED)
    pins = [f"{name}=={version}" for name, version in versions.items()]
    cache = subprocess.run([uv, "cache", "dir"], capture_output=True, text=True, check=True)
    env = {**_bare_env(), "HOME": str(root / "uvhome"), "UV_CACHE_DIR": cache.stdout.strip()}
    subprocess.run(
        [uv, "pip", "install", "--python", str(python), "--no-deps", "--quiet", *pins],
        check=True,
        env=env,
        capture_output=True,
    )
    site = _site_packages(install.venv)
    # Byte-compile the export and the environment once: every Hermes process runs with
    # PYTHONDONTWRITEBYTECODE, and compiling hundreds of modules at each start can outlast
    # Hermes' own fixed wait for its plugin discovery on a loaded machine, after which the
    # gateway starts without the adapter's platform.
    subprocess.run(
        [str(python), "-m", "compileall", "-q", "-j", "0", str(install.export), str(site)],
        check=False,
        env=_bare_env(),
        capture_output=True,
    )
    write_gateway_launcher(install.venv / "bin")
    (site / "bothy_sources.pth").write_text(f"{SDK_SRC}\n{ADAPTER_SRC}\n", encoding="utf-8")
    (site / "bothy_coverage_startup.py").write_text(_COVERAGE_STARTUP, encoding="utf-8")
    (site / "bothy_coverage.pth").write_text("import bothy_coverage_startup\n", encoding="utf-8")
    coverage_dir = root / "cov"
    coverage_dir.mkdir()
    rc = root / "coveragerc"
    rc.write_text(
        "[run]\nbranch = True\nparallel = True\n"
        f"data_file = {coverage_dir}/.coverage\n"
        "source_pkgs = bothy_hermes_adapter\n",
        encoding="utf-8",
    )
    return rc, coverage_dir


#: What the harness added to the Hermes environment for the adapter, besides coverage: the
#: source trees' ``.pth`` file and ``attrs`` (the way an operator installed before
#: HERMES-INSTALL-DURABLE). ``attrs`` counts only when Hermes' own environment lacked it: since
#: main ``88d7275f7850`` Hermes carries it through ``aiohttp``, and a new environment has it too.
_ADAPTER_ADDITIONS = ("bothy_sources.pth",)
_ATTRS_ADDITIONS = ("attr", "attrs", "attrs-*.dist-info")


@contextlib.contextmanager
def new_environment(world: HermesWorld) -> Iterator[None]:
    """Hermes replaced the profile's environment: the adapter's additions are gone until exit.

    Hermes creates a new environment on many of its commands; the new one has nothing the
    operator put into the old one. The additions move to a holding directory and back, so the
    integrity snapshot of the environment holds after the test.
    """
    site = _site_packages(world.install.venv)
    held = world.root / "held-additions"
    held.mkdir()
    patterns = _ADAPTER_ADDITIONS
    if "attrs" not in world.before:
        patterns = (*_ADAPTER_ADDITIONS, *_ATTRS_ADDITIONS)
    moved = [path for pattern in patterns for path in sorted(site.glob(pattern))]
    try:
        for path in moved:
            shutil.move(str(path), str(held / path.name))
        yield
    finally:
        for path in moved:
            if (held / path.name).exists():
                shutil.move(str(held / path.name), str(path))
        shutil.rmtree(held, ignore_errors=True)


def source_path(*extra: Path) -> str:
    """``PYTHONPATH`` with the two source trees (and ``extra``) for a Python without the .pth."""
    return ":".join(str(p) for p in (SDK_SRC, ADAPTER_SRC, *extra))


def provision_world(request: pytest.FixtureRequest) -> Iterator[HermesWorld]:
    """Provision the pinned version once and add the adapter (fails without network).

    After the last test it fails when the checkout or the installed files changed.
    """
    version = request.config.getoption("--hermes-version")
    if version not in ("pin", "latest"):
        raise AssertionError("--hermes-version is pin or latest")
    pin = load_pin(PIN_FILE)
    if version == "latest":
        pin = newest_release(pin)
    canary = request.config.getoption("--hermes-canary")
    if canary is not None:
        pin = canary_pin(pin, Path(canary), request.config.getoption("--hermes-python"))
    root = make_root()
    install: HermesInstall | None = None
    try:
        install, root = with_release_retry(lambda r: provision(pin, r / "i"), root, make_root)
        python = install.venv / "bin" / "python"
        before = _freeze(python)
        rc, coverage_dir = _add_adapter(install, root)
        after = _freeze(python)
        world = HermesWorld(
            install=install,
            root=root,
            python=python,
            before=before,
            after=after,
            checkout=snapshot_checkout(install.checkout),
            digest=installed_digest(install.venv),
            coverage_rc=rc,
            coverage_dir=coverage_dir,
        )
        yield world
        # The check of test_zz_integrity after the last test of every session: CI runs the test
        # files in shards, each with a Hermes of its own, and that file is in one of them only.
        assert_unchanged(world.checkout, snapshot_checkout(install.checkout))
        assert_unchanged(world.digest, installed_digest(install.venv))
    finally:
        if install is not None:
            release(install)
        elif (root / "i" / "checkout").exists():
            restore_writable(root / "i" / "checkout")
        shutil.rmtree(root, ignore_errors=True)


def collect_coverage(world: HermesWorld) -> None:
    """Move the subprocess's coverage data next to the main data file (pytest-cov combines)."""
    for data in world.coverage_dir.glob(".coverage.*"):
        shutil.move(str(data), str(COMPONENT / f".coverage.hermes.{data.name.split('.', 2)[2]}"))


class _RawHandler(_fake_model._Handler):
    """The fake model's handler that also keeps the raw JSON body of every model request.

    The bodies stay in this process (fake credentials never reach a body: they travel in
    headers); the AG-20 test reads the system part and the messages Hermes sent.
    """

    def read_body(self) -> bytes:
        raw = super().read_body()
        owner: RawFakeModel = self.server.owner  # type: ignore[attr-defined]
        if raw:
            with contextlib.suppress(ValueError):
                owner.raw.append(json.loads(raw))
        return raw

    def _openai(self, turn: ScriptTurn, shape: dict[str, Any], *, stream: bool) -> None:
        if isinstance(turn, ErrorTurn):
            self._refuse(turn)
        else:
            super()._openai(turn, shape, stream=stream)

    def _anthropic(self, turn: ScriptTurn, shape: dict[str, Any], *, stream: bool) -> None:
        if isinstance(turn, ErrorTurn):
            self._refuse(turn)
        else:
            super()._anthropic(turn, shape, stream=stream)

    def _refuse(self, turn: ErrorTurn) -> None:
        error = {"type": "invalid_request_error", "message": turn.message}
        self.reply(turn.status, json.dumps({"error": error}).encode(), "application/json")


@dataclass(frozen=True)
class ErrorTurn(ScriptTurn):
    """A script turn the fake model answers with an HTTP error instead of a model reply.

    Attributes:
        status: The HTTP status (a 4xx Hermes does not retry ends the turn at once).
        message: The provider's error message.
    """

    status: int = 400
    message: str = "the request was refused"


@dataclass(frozen=True)
class BoundTurn(ScriptTurn):
    """A script turn that answers only a request offering, or lacking, a tool or a text.

    A delegation's subagent asks the model at the same time as its parent; the subagent's
    requests do not offer ``delegate_task``, so the turns of each side can be told apart.

    Attributes:
        requires_tool: Answer only a request that offers this tool.
        without_tool: Answer only a request that does not offer this tool.
        requires_text: Answer only a request that holds this text of the rig's ``texts``.
        without_text: Answer only a request that does not hold it.
    """

    requires_tool: str | None = None
    without_tool: str | None = None
    requires_text: str | None = None
    without_text: str | None = None


def _fits(turn: ScriptTurn, tools: Sequence[str], texts: Sequence[str]) -> bool:
    if not isinstance(turn, BoundTurn):
        return True
    if turn.requires_text is not None and turn.requires_text not in texts:
        return False
    if turn.without_text is not None and turn.without_text in texts:
        return False
    if turn.requires_tool is not None and turn.requires_tool not in tools:
        return False
    return turn.without_tool is None or turn.without_tool not in tools


class RawFakeModel(FakeModel):
    """`FakeModel` of M2-32 plus the raw request bodies (``raw``) and `BoundTurn` routing."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.raw: list[dict[str, Any]] = []
        self._server.RequestHandlerClass = _RawHandler
        self._used: set[int] = set()

    def play(self, script: Sequence[ScriptTurn]) -> None:
        """Start another script; what is left of the one before is dropped, its latches open."""
        with self._lock:
            for latch in self._released.values():
                latch.set()
            self._held.clear()
            self._released.clear()
            self._used.clear()
            self._script = list(script)
        self.raw.clear()

    def next_turn(self, shape: dict[str, Any]) -> ScriptTurn | None:
        """The first unused script turn that fits a request offering tools (script order)."""
        turn: ScriptTurn | None = None
        with self._lock:
            tools = list(shape["tools"] or ())
            texts = shape.get("scenario_texts") or []
            index = next(
                (
                    i
                    for i, candidate in enumerate(self._script)
                    if i not in self._used and _fits(candidate, tools, texts)
                ),
                None,
            )
            if tools and index is not None:
                turn = self._script[index]
                self._used.add(index)
                self._turns += 1
                shape["turn"] = index + 1
            else:
                shape["turn"] = None
            shape["scripted"] = turn is not None
        self.record(shape)
        return turn


@dataclass
class Profile:
    """How one throwaway Hermes home is configured."""

    busy_input_mode: str = "steer"
    provider: str = "anthropic"
    dotenv: Mapping[str, str] = field(default_factory=lambda: {"anthropic_api_key": "api_key"})
    toolsets: Sequence[str] = ("todo", "clarify")
    config: Mapping[str, Any] = field(default_factory=dict)
    login_file: bool = False


@dataclass
class HermesRig:
    """One gateway with the adapter, its fake model and the FakeServer."""

    world: HermesWorld
    fake: FakeServer
    model: RawFakeModel
    creds: FakeCredentials
    homes: ThrowawayHomes
    home: Path
    egress: EgressRecorder
    gateway: HermesGateway | None = None
    env: dict[str, str] = field(default_factory=dict)
    installed_output: str = ""

    async def until(self, predicate: Callable[[], Any], what: str = "the condition") -> None:
        async def step() -> None:
            if self.gateway is not None and not self.gateway.running():
                raise AssertionError("the gateway exited:\n" + gateway_log(self))
            await asyncio.sleep(0.05)

        await eventually(predicate, what, step=step)

    def play(self, script: Sequence[ScriptTurn]) -> None:
        """Start another case on the running gateway: its script, and nothing recorded yet."""
        self.model.play(script)
        self.fake.requests.clear()
        self.fake.messages.clear()

    def requests(self, operation_id: str) -> list[Any]:
        return [r for r in self.fake.requests if r.operation_id == operation_id]

    def finished(self, run_id: Any) -> bool:
        return self.fake.run_state(run_id).state in ("completed", "failed", "cancelled")

    def model_requests(self, scripted: bool | None = None) -> list[dict[str, Any]]:
        out = self.model.requests()
        if scripted is None:
            return out
        return [r for r in out if bool(r.get("scripted")) == scripted]

    def write_dotenv(self, values: Mapping[str, str]) -> None:
        """Set the credential lines of the profile's ``.env`` (fake credentials only).

        Args:
            values: ``anthropic_api_key`` and ``anthropic_oauth`` to ``api_key`` or ``oauth``.
        """
        path = self.home / ".env"
        names = set(_CREDENTIAL_NAMES.values())
        kept = []
        if path.exists():
            kept = [
                line
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.split("=", 1)[0] not in names
            ]
        for name, kind in values.items():
            secret = self.creds.api_key if kind == "api_key" else self.creds.oauth_token
            kept.append(f"{_CREDENTIAL_NAMES[name]}={secret}")
        path.write_text("\n".join(kept) + "\n", encoding="utf-8")

    def installer(self, *args: str) -> subprocess.CompletedProcess[str]:
        """Run ``python -m bothy_hermes_adapter`` with the profile's Python and environment."""
        return subprocess.run(
            [str(self.world.python), "-m", "bothy_hermes_adapter", *args],
            env=self.env,
            cwd=self.homes.work,
            capture_output=True,
            text=True,
            check=False,
        )

    def state_files(self) -> list[Path]:
        state = self.home / PLATFORM_KEY
        return sorted(p for p in state.rglob("*") if p.is_file()) if state.exists() else []


def retry_run(rig: HermesRig, run: Triggered, *, message_id: UUID | None = None) -> Triggered:
    """The server side of ``retryRun`` (09 5.7): a new run of the same triggering message.

    Same thread, message and person, a run ID and an ``agent.invocation`` of its own; the thread's
    session goes on (``resume``). With ``message_id`` it is the follow-on run of that follow-up
    (09 7) instead.
    """
    world = rig.fake.world
    old = world.runs[run.run_id]
    message = message_id or old.triggering_message_id
    new = RunRecord(
        id=uuid7(),
        thread_id=old.thread_id,
        triggered_by=old.triggered_by,
        triggering_message_id=message,
        queued_at=world.now(),
        billing_mode_expected=old.billing_mode_expected,
        channel_id=old.channel_id,
        trigger_object=str(message),
    )
    world.runs[new.id] = new
    first = next(
        entry.envelope["payload"]
        for entry in rig.fake.hub.log
        if entry.type == "agent.invocation" and entry.envelope["payload"]["run_id"] == str(old.id)
    )
    payload = {**first, "run_id": str(new.id), "message_id": str(message)}
    payload["session_mode"] = "resume"
    session = world.current_session(old.thread_id)
    if session is not None:
        payload["agent_session"] = dict(session)
    world.append(
        "agent.invocation",
        world.envelope(
            "agent.invocation",
            payload,
            resource={"kind": "run", "id": str(new.id)},
            thread_id=old.thread_id,
            actor=world.people[old.triggered_by],
        ),
    )
    return Triggered(new.id, new.thread_id, new.triggering_message_id)


def _base_config(model: FakeModel, profile: Profile) -> dict[str, Any]:
    if profile.provider == "anthropic":
        model_cfg: dict[str, Any] = {"provider": "anthropic", "base_url": model.anthropic_base_url}
    else:
        model_cfg = {"provider": "custom", "base_url": model.openai_base_url}
    model_cfg |= {"default": MODEL_NAME, "context_length": CONTEXT_LENGTH}
    config: dict[str, Any] = {
        "model": model_cfg,
        "platform_toolsets": {PLATFORM_KEY: list(profile.toolsets)},
        "tools": {"tool_search": {"enabled": "off"}},
        "streaming": {"enabled": True},
        "security": {"allow_lazy_installs": False, "tirith_enabled": False},
        "updates": {"check": False},
        "model_catalog": {"enabled": False},
        "models_dev": {"url": model.models_dev_url},
        "auth": {"adopt_external_logins": False},
    }
    for key, value in profile.config.items():
        config[key] = value
    return config


@contextlib.asynccontextmanager
async def hermes_rig(
    world: HermesWorld,
    script: Sequence[ScriptTurn],
    *,
    profile: Profile | None = None,
    texts: Sequence[str] = (),
    billing_mode: str = "organization",
    tool_class: str = "chat",
    start: bool = True,
) -> AsyncIterator[HermesRig]:
    """Start the fake model, the FakeServer and (with ``start``) the gateway with the adapter."""
    profile = profile or Profile()
    creds = FakeCredentials.generate()
    model = RawFakeModel(script, creds, scenario_texts=list(texts))
    egress = EgressRecorder()
    fake = FakeServer(
        clock=WallClock(),
        dpop=False,
        billing_mode=billing_mode,
        tool_class=tool_class,
        timings=FAKE_TIMINGS,
    )
    homes = ThrowawayHomes.create(world.next_dir())
    home = homes.hermes("h")
    model.start()
    egress.start()
    await fake.start()
    rig = HermesRig(world, fake, model, creds, homes, home, egress)
    try:
        (home / "config.yaml").write_text(
            yaml.safe_dump(_base_config(model, profile), sort_keys=True), encoding="utf-8"
        )
        token = home / "token"
        token.write_text(fake.credentials.api_token.reveal(), encoding="utf-8")
        token.chmod(0o600)
        rig.write_dotenv(profile.dotenv)
        if profile.login_file:
            login = homes.home / ".claude" / ".credentials.json"
            login.parent.mkdir(parents=True)
            login.write_text(
                json.dumps(
                    {
                        "claudeAiOauth": {
                            "accessToken": creds.oauth_token,
                            "refreshToken": "fake-refresh",
                            "expiresAt": 4102444800000,
                        }
                    }
                ),
                encoding="utf-8",
            )
        # An empty managed scope: a system-wide /etc/hermes of the machine must not reach the
        # throwaway profile (Hermes reads it unless HERMES_MANAGED_DIR names another directory).
        managed = homes.root / "managed"
        managed.mkdir()
        rig.env = build_environment(
            homes,
            "h",
            egress.url,
            {
                "COVERAGE_PROCESS_START": str(world.coverage_rc),
                "HERMES_MANAGED_DIR": str(managed),
            },
            venv_bin=world.install.venv / "bin",
        )
        installed = rig.installer(
            "install",
            "--profile-home",
            str(home),
            "--server-url",
            fake.base_url,
            "--instance-id",
            str(fake.instance_id),
            "--token-file",
            str(token),
            "--busy-input-mode",
            profile.busy_input_mode,
        )
        if installed.returncode != 0:
            raise AssertionError(f"install failed: {installed.stderr[-2000:]}")
        rig.installed_output = installed.stdout
        if start:
            await _start_gateway(rig)
        yield rig
    finally:
        if rig.gateway is not None:
            # In a thread: the FakeServer answers the adapter's close on this event loop. While
            # the loop waited here, Hermes ran into its disconnect timeouts, 10 s a test.
            await asyncio.to_thread(rig.gateway.stop)
        collect_coverage(world)
        await fake.stop()
        for server in (model, egress):
            server.close()


async def _start_gateway(rig: HermesRig) -> None:
    world = rig.world
    profile_file = rig.homes.root / "sandbox.sb"
    python_home = (world.install.venv / "bin" / "python").resolve().parents[1]
    readable = [*interpreter_dirs(), world.install.root, python_home, SDK_SRC, ADAPTER_SRC]
    ports = [rig.model.port, rig.egress.port, int(rig.fake.origin.rsplit(":", 1)[1])]
    profile_file.write_text(
        sandbox_profile(rig.homes.root.parent, readable=readable, ports=ports), encoding="utf-8"
    )
    launcher = world.install.venv / "bin" / GATEWAY_LAUNCHER
    command = wrap_command(
        [str(world.python), str(launcher), "gateway", "run", "--force"], profile_file
    )
    log = rig.homes.root / "gateway.log"

    def identifies() -> int:
        return sum(1 for f in rig.fake.frames if f.get("op") == "identify")

    def heartbeats() -> int:
        frames = sum(1 for f in rig.fake.frames if f.get("op") == "heartbeat")
        return len(rig.fake.heartbeats) + frames

    def output() -> str:
        return log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""

    for attempt in range(1, _START_ATTEMPTS + 1):
        # A restart reuses the FakeServer, and so does the start after a discarded one: only
        # frames of this start count.
        before, beats = identifies(), heartbeats()
        rig.gateway = HermesGateway(command, env=rig.env, cwd=rig.homes.work, log=log)
        rig.gateway.start()

        def started(gateway: HermesGateway = rig.gateway, before: int = before) -> bool:
            text = output()
            return (
                identifies() > before
                or _NO_PLATFORM in text
                or _TOOL_IMPORT_FAILED in text
                or not gateway.running()
            )

        try:
            # Not rig.until: its step fails on an exited gateway, which here means start again.
            await eventually(started, "the adapter's identify", step=_pause)
        except AssertionError as exc:
            raise AssertionError(f"{exc}\n{gateway_log(rig)}") from None
        if identifies() > before and _TOOL_IMPORT_FAILED not in output():
            break
        # Hermes started without the plugin's platform, exited early or reported a tool module
        # it could not import at its start. The first two never connect; the third logs the
        # module before Hermes opens its inbound gate, which the adapter waits for, so it is
        # seen here before the adapter connects unless this loop was held up. Start again.
        failed = gateway_log(rig)
        rig.gateway.stop()
        log.write_text("", encoding="utf-8")
        if attempt == _START_ATTEMPTS:
            raise AssertionError(
                "Hermes never started with the adapter's platform and every tool module "
                f"imported:\n{failed}"
            )
    await rig.until(lambda: heartbeats() > beats, "the first heartbeat")


async def _pause() -> None:
    await asyncio.sleep(0.05)


def gateway_log(rig: HermesRig) -> str:
    """The gateway's output (for a failure message)."""
    if rig.gateway is None or not rig.gateway.log.exists():
        return ""
    return rig.gateway.log.read_text(encoding="utf-8", errors="replace")[-12000:]


def credential_kinds(rig: HermesRig) -> list[str]:
    """The credential kind of each scripted request the fake model received."""
    return [str(r["credential"]) for r in rig.model_requests(scripted=True)]
