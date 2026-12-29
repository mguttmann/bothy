# SPDX-License-Identifier: Apache-2.0
"""The launch in a pseudo terminal, against constructed screens (fixtures/README.md).

The screens are constructed; test_recorded.py has those of client 2.1.358.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest
from conftest import SESSION, World

from bothy_cloud_service.launch import LaunchOrder, LaunchProblem, launch, launch_arguments

FIXTURES = Path(__file__).with_name("fixtures")
ORDER = LaunchOrder(
    text="Do the work.",
    title="CA example",
    model="claude-example-1",
    effort="medium",
    environment="env_example1",
)


def draw(name: str, **more: Any) -> dict[str, Any]:
    return {"draw": str(FIXTURES / name), "file": True} | more


# CA-T03
@pytest.mark.parametrize("screen", ["trust.txt", "trust-cursor.txt"])
def test_trust_dialog_then_session(world: World, tmp_path: Path, screen: str) -> None:
    steps = [
        draw(screen, key="\x1b[B"),
        draw("chosen.txt", key="\r"),
        draw("created.txt", chunk=7, pause=0.001),
    ]
    world.plan(launch={"steps": steps})
    result = launch(world.settings, ORDER, tmp_path)
    assert result.session == SESSION  # not the ID that the title names
    assert result.url == f"https://claude.ai/code/{SESSION}"
    assert result.problem is None
    assert world.keys() == b"\x1b[B\r"
    [call] = world.calls("launch")
    assert call["terminal"]
    assert call["cwd"] == str(tmp_path.resolve())
    assert call["argv"] == launch_arguments(ORDER)
    assert "CLAUDE_CODE_ASK_BEFORE_CLOUD_UPLOAD" in call["env"]


def test_arguments() -> None:
    arguments = launch_arguments(ORDER)
    assert arguments[-2:] == ["--cloud", "Do the work."]
    pairs = dict(zip(arguments[::2], arguments[1::2], strict=True))
    settings = json.loads(pairs.pop("--settings"))
    assert settings == {"remote": {"defaultEnvironmentId": "env_example1"}}
    assert pairs == {
        "--setting-sources": "user",
        "--forward-home-settings": "false",
        "--model": "claude-example-1",
        "--effort": "medium",
        "--name": "CA example",
        "--permission-mode": "auto",
        "--cloud": "Do the work.",
    }


@pytest.mark.parametrize("member", ["text", "title", "model", "effort", "environment"])
@pytest.mark.parametrize("value", ["", "--help", "a\0b"])
def test_values_that_the_client_would_read_as_options(member: str, value: str) -> None:
    with pytest.raises(ValueError, match=member):
        launch_arguments(dataclasses.replace(ORDER, **{member: value}))


# CA-T04
@pytest.mark.parametrize(
    "dialog",
    [
        {"draw": str(FIXTURES / "upload.txt"), "file": True},
        {"draw": "Something new. Continue? (y/n) "},
        {"draw": "Press Enter to continue"},
        {"draw": "\u276f Yes, enable it\r\n  No\r\n Esc to cancel"},
    ],
)
def test_unknown_dialog_is_never_answered(
    world: World, tmp_path: Path, dialog: dict[str, Any]
) -> None:
    world.plan(launch={"steps": [dialog | {"listen": True}]})
    result = launch(world.settings, ORDER, tmp_path)
    assert result.problem is LaunchProblem.UNKNOWN_DIALOG
    assert result.session is None
    assert world.keys() == b""
    assert result.screen


# CA-T04
def test_unknown_dialog_after_the_trust_dialog(world: World, tmp_path: Path) -> None:
    steps = [
        draw("trust.txt", key="\x1b[B"),
        draw("chosen.txt", key="\r"),
        draw("upload.txt", listen=True),
    ]
    world.plan(launch={"steps": steps})
    result = launch(world.settings, ORDER, tmp_path)
    assert result.problem is LaunchProblem.UNKNOWN_DIALOG
    assert world.keys() == b"\x1b[B\r"


def test_the_answered_dialog_may_be_drawn_again(world: World, tmp_path: Path) -> None:
    steps = [
        draw("trust.txt", key="\x1b[B"),
        draw("chosen.txt", key="\r"),
        draw("chosen.txt"),
        draw("created.txt", chunk=7, pause=0.01),
    ]
    world.plan(launch={"steps": steps})
    assert launch(world.settings, ORDER, tmp_path).session == SESSION
    assert world.keys() == b"\x1b[B\r"


def test_trust_is_confirmed_only_when_yes_is_selected(world: World, tmp_path: Path) -> None:
    """The arrow key moves nothing: Enter would answer "No, exit" or something unknown."""
    steps = [draw("trust.txt", key="\x1b[B"), {"key": "\x1b[B"}, {"key": "\x1b[B"}]
    world.plan(launch={"steps": steps})
    result = launch(dataclasses.replace(world.settings, launch_timeout=6.0), ORDER, tmp_path)
    assert result.problem is LaunchProblem.TIMEOUT
    assert world.keys() == b"\x1b[B" * 3


# CA-T92
def test_a_lost_key_is_pressed_again(world: World, tmp_path: Path) -> None:
    """Seen with the real client: it took no notice of the first arrow key and drew nothing."""
    steps = [
        draw("trust.txt", key="\x1b[B"),
        {"key": "\x1b[B"},
        draw("chosen.txt", key="\r"),
        draw("created.txt"),
    ]
    world.plan(launch={"steps": steps})
    assert launch(world.settings, ORDER, tmp_path).session == SESSION


# CA-T92
def test_a_lost_enter_is_pressed_again_once(world: World, tmp_path: Path) -> None:
    """A client that took the key erases the dialog at once; this one drew nothing at all."""
    begin = [draw("trust.txt", key="\x1b[B"), draw("chosen.txt", key="\r")]
    world.plan(launch={"steps": [*begin, {"key": "\r"}, draw("created.txt")]})
    assert launch(world.settings, ORDER, tmp_path).session == SESSION
    assert world.keys() == b"\x1b[B\r\r"


# CA-T92
def test_a_second_lost_enter_is_not_repeated(world: World, tmp_path: Path) -> None:
    steps = [draw("trust.txt", key="\x1b[B"), draw("chosen.txt", key="\r"), {"key": "\r"}]
    world.plan(launch={"steps": [*steps, {"listen": True}]})
    result = launch(dataclasses.replace(world.settings, launch_timeout=10.0), ORDER, tmp_path)
    assert result.problem is LaunchProblem.TIMEOUT
    assert world.keys() == b"\x1b[B\r\r"


# CA-T92
@pytest.mark.parametrize("drawn", ["\x1b[2J", "Something else\r\n"])
def test_enter_is_not_repeated_after_anything_was_drawn(
    world: World, tmp_path: Path, drawn: str
) -> None:
    begin = [draw("trust.txt", key="\x1b[B"), draw("chosen.txt", key="\r")]
    world.plan(launch={"steps": [*begin, {"draw": drawn, "listen": True}]})
    result = launch(dataclasses.replace(world.settings, launch_timeout=6.0), ORDER, tmp_path)
    assert result.problem is LaunchProblem.TIMEOUT
    assert world.keys() == b"\x1b[B\r"


# CA-T02
def test_hang(world: World, tmp_path: Path) -> None:
    world.plan(launch={"steps": [{"draw": "Starting"}]})
    result = launch(dataclasses.replace(world.settings, launch_timeout=5.0), ORDER, tmp_path)
    assert result.problem is LaunchProblem.TIMEOUT
    assert result.may_exist  # the client had the order
    assert result.left is None


def test_client_ends_without_a_session(world: World, tmp_path: Path) -> None:
    world.plan(launch={"steps": [{"draw": "Error: not signed in\r\n"}], "end": "exit"})
    result = launch(world.settings, ORDER, tmp_path)
    assert result.problem is LaunchProblem.CLIENT_ENDED
    assert "not signed in" in result.screen
    assert result.may_exist


def test_session_of_a_client_that_ends_at_once(world: World, tmp_path: Path) -> None:
    world.plan(launch={"steps": [draw("created.txt")], "end": "exit"})
    assert launch(world.settings, ORDER, tmp_path).session == SESSION


def test_a_title_alone_names_no_session(world: World, tmp_path: Path) -> None:
    text = "Created cloud session: like session_00WrongWrongWrongWrong00\r\n"
    world.plan(launch={"steps": [{"draw": text}], "end": "exit"})
    assert launch(world.settings, ORDER, tmp_path).session is None


@pytest.mark.parametrize(
    "text",
    [
        "Error: Too many concurrent sessions. Try again later.",
        "You reached the maximum number of\x1b[1Ccloud\x1b[1Csessions",
    ],
)
def test_no_room_in_the_cloud_is_a_reason_to_wait(world: World, tmp_path: Path, text: str) -> None:
    """The wording is constructed; the real one is recorded with CA-07."""
    world.plan(launch={"steps": [{"draw": text}], "end": "exit"})
    result = launch(world.settings, ORDER, tmp_path)
    assert result.problem is LaunchProblem.NO_PLACE
    assert not result.may_exist


@pytest.mark.parametrize(
    "text",
    [
        "You've hit your session limit",
        "You've hit your\x1b[1Cweekly\x1b[1Climit \u00b7 resets 11:20pm (UTC)",
        "Claude usage limit reached",
    ],
)
def test_a_usage_limit_at_the_launch(world: World, tmp_path: Path, text: str) -> None:
    """The wording follows 09 section 18; no launch at a limit is recorded."""
    world.plan(launch={"steps": [{"draw": text}], "end": "exit"})
    result = launch(world.settings, ORDER, tmp_path)
    assert result.problem is LaunchProblem.LIMIT
    assert not result.may_exist


def test_an_order_about_too_many_sessions_is_not_a_refusal(world: World, tmp_path: Path) -> None:
    order = dataclasses.replace(ORDER, title="Fix: too many sessions")
    world.plan(launch={"steps": [{"draw": "Fix: too many sessions\nError: broken"}], "end": "exit"})
    assert launch(world.settings, order, tmp_path).problem is LaunchProblem.CLIENT_ENDED
