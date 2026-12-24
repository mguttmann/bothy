# SPDX-License-Identifier: Apache-2.0
"""The cards for scheduled jobs that the grant ``cron_create`` never covers (Hermes ``v1.1.0``).

D-HERMES-PIN-064c0c9df2d1-7. A new job that can act (write toolset, MCP server, script, another
destination: key ``cron_create_outward``), a changed job and a resumed one (``cron_update``) ask on
their own card while the turn runs. Every case checks the stored job, not only the card. The
requests are German on purpose: Hermes' review of a request knows few phrasings, and these cards
must not depend on the language.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

import pytest
from fake_hermes_kit import HermesRig, HermesWorld, Profile, gateway_log, hermes_rig
from hermes_harness.fake_model import ScriptTurn

pytestmark = pytest.mark.anyio

GRANT = {"command_allowlist": ["cron_create"]}
OTHER = "0197a000-0000-7000-8000-00000000beef"
LONG = "Check the backup folder. " * 200 + "END-OF-TASK"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def _asks(world: HermesWorld) -> None:
    if not (world.install.checkout / "tools" / "cronjob_consent.py").is_file():
        pytest.skip("this Hermes asks for no job")


def _call(action: str, **fields: Any) -> dict[str, Any]:
    return {"name": "cronjob_manage", "arguments": {"action": action, **fields}}


def _new(name: str, **fields: Any) -> dict[str, Any]:
    values = {"schedule": "every 24h", "prompt": "Tell me the weather.", **fields}
    return _call("create", name=name, **values)


def _jobs(rig: HermesRig) -> dict[str, dict[str, Any]]:
    path = rig.home / "cron" / "jobs.json"
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {j["name"]: j for j in (data["jobs"] if isinstance(data, dict) else data)}


class _Chat:
    """One thread: a message per scripted turn, and the card it brings."""

    def __init__(self, rig: HermesRig) -> None:
        self.rig = rig
        self.thread: Any = None

    async def say(self, text: str) -> Any:
        more = {} if self.thread is None else {"thread_id": self.thread, "session_mode": "resume"}
        run = await self.rig.fake.trigger(text, **more)
        self.thread = run.thread_id
        return run.run_id

    def cards(self, run_id: Any) -> list[dict[str, Any]]:
        messages = self.rig.fake.messages
        return [m for m in messages if m["kind"] == "card" and m["run_id"] == str(run_id)]

    async def card(self, run_id: Any) -> dict[str, Any]:
        """The run's one card, shown while the run waits and before the turn's answer."""
        await self._until(
            lambda: self.rig.fake.run_state(run_id).state == "waiting_input", "the card"
        )
        [card] = self.cards(run_id)
        texts = [m for m in self.rig.fake.messages if m["run_id"] == str(run_id)]
        assert texts[-1] is card or texts[-1] == card
        # Once or not at all: no session or permanent grant is offered.
        choices = [c["custom_id"].rsplit(":", 1)[1] for c in card["components"]]
        assert choices == ["once", "deny"], card
        return card

    async def answer(self, run_id: Any, choice: str) -> str:
        card = await self.card(run_id)
        ids = [str(c["custom_id"]) for c in card["components"]]
        clicked = next(i for i in ids if i.endswith(f":{choice}"))
        assert await self.rig.fake.click(run_id, clicked) is not None
        await self.ended(run_id)
        return str(card["content_md"])

    async def ended(self, run_id: Any) -> None:
        await self._until(lambda: self.rig.finished(run_id), "the end of the run")
        assert self.rig.fake.run_state(run_id).state == "completed", gateway_log(self.rig)

    async def _until(self, predicate: Callable[[], Any], what: str) -> None:
        try:
            await self.rig.until(predicate, what)
        except AssertionError as exc:
            raise AssertionError(f"{exc}\n{gateway_log(self.rig)}") from None


def _turns(*calls: dict[str, Any]) -> list[ScriptTurn]:
    return [
        t for c in calls for t in (ScriptTurn(tool_calls=(c,)), ScriptTurn(text=("Finished.",)))
    ]


async def test_a_new_job_that_can_act_asks_in_the_run(world: HermesWorld) -> None:
    acting: dict[str, tuple[dict[str, Any], tuple[str, ...]]] = {
        "terminal": ({"enabled_toolsets": ["terminal"], "prompt": LONG}, (LONG, "terminal")),
        "file": ({"enabled_toolsets": ["file"]}, ("Tell me the weather.", "it can use file")),
        "mcp": ({"enabled_toolsets": ["probe"]}, ("Tell me the weather.", "it can use probe")),
        "mcp-all": ({"enabled_toolsets": ["web"]}, ("it can use your MCP servers",)),
        "script": ({"script": "probe.py", "no_agent": True}, ("print('probe-body')", "script")),
        "other-chat": (
            {"enabled_toolsets": [], "deliver": f"bothy:{OTHER}"},
            ("it posts to", OTHER),
        ),
    }
    calls = [_new(f"{name}-{c}", **a) for name, (a, _) in acting.items() for c in ("deny", "once")]
    profile = Profile(
        toolsets=("cronjob",),
        config={
            **GRANT,
            "mcp_servers": {"probe": {"command": "/usr/bin/false", "connect_timeout": 2}},
        },
    )
    async with hermes_rig(world, _turns(*calls), profile=profile, tool_class="host") as rig:
        scripts = rig.home / "scripts"
        scripts.mkdir(exist_ok=True)
        (scripts / "probe.py").write_text("print('probe-body')\n", encoding="utf-8")
        chat = _Chat(rig)
        for name, (_, shown) in acting.items():
            for choice in ("deny", "once"):
                before = _jobs(rig)
                run_id = await chat.say("Bitte lege einen Job an.")
                text = await chat.answer(run_id, choice)
                assert all(part in text for part in shown), (name, text)
                job = f"{name}-{choice}"
                assert job in text
                saved = _jobs(rig)
                assert set(saved) - set(before) == ({job} if choice == "once" else set()), (
                    name,
                    choice,
                    gateway_log(rig),
                )
        jobs = _jobs(rig)
        assert jobs["terminal-once"]["prompt"] == LONG
        assert jobs["terminal-once"]["enabled_toolsets"] == ["terminal"]
        assert jobs["script-once"]["script"] == "probe.py"
        assert OTHER in jobs["other-chat-once"]["deliver"]


async def test_a_changed_or_resumed_job_asks_in_the_run(world: HermesWorld) -> None:
    change = _call("update", job_id="weather", schedule="every 48h")
    rewrite = _call("update", job_id="weather", prompt="Tell me the tides.")
    resume = _call("resume", job_id="weather")
    script = _turns(
        _new("weather"),
        change,
        change,
        rewrite,
        rewrite,
        _call("pause", job_id="weather"),
        resume,
        resume,
    )
    profile = Profile(toolsets=("cronjob",), config=GRANT)
    async with hermes_rig(world, script, profile=profile, tool_class="host") as rig:
        chat = _Chat(rig)
        await chat.ended(await chat.say("Erinnere mich jeden Tag an das Wetter."))
        assert set(_jobs(rig)) == {"weather"}, gateway_log(rig)

        def job() -> dict[str, Any]:
            return copy.deepcopy(_jobs(rig)["weather"])

        for request, shown, field in (
            ("Bitte ändere den Job auf alle zwei Tage.", "every 1440m -> every 2880m", "schedule"),
            ("Bitte frag stattdessen nach den Gezeiten.", "Tell me the tides.", "prompt"),
        ):
            for choice in ("deny", "once"):
                before = job()
                text = await chat.answer(await chat.say(request), choice)
                assert shown in text, text
                assert request in text, text
                assert (job()[field] != before[field]) is (choice == "once"), gateway_log(rig)
        await chat.ended(await chat.say("Bitte pausiere den Job."))
        assert job()["enabled"] is False
        for choice in ("deny", "once"):
            text = await chat.answer(await chat.say("Bitte setze den Job fort."), choice)
            assert "paused -> active" in text, text
            assert job()["enabled"] is (choice == "once"), gateway_log(rig)


async def test_an_unanswered_job_card_saves_nothing_and_the_thread_goes_on(
    world: HermesWorld,
) -> None:
    script = _turns(
        _new("weather"),
        _new("backup", enabled_toolsets=["terminal"]),
        _call("update", job_id="weather", schedule="every 48h"),
        _call("update", job_id="weather", schedule="every 48h"),
    )
    profile = Profile(
        toolsets=("cronjob",),
        config={**GRANT, "approvals": {"timeout": 8, "gateway_timeout": 8}},
    )
    async with hermes_rig(world, script, profile=profile, tool_class="host") as rig:
        chat = _Chat(rig)
        await chat.ended(await chat.say("Every day the weather please."))
        for _ in range(2):
            before = _jobs(rig)
            run_id = await chat.say("And one more.")
            await chat.card(run_id)
            await chat.ended(run_id)
            assert _jobs(rig) == before, gateway_log(rig)
        await chat.answer(await chat.say("Again."), "once")
        assert _jobs(rig)["weather"]["schedule"]["minutes"] == 2880, gateway_log(rig)
