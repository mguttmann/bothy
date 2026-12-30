# SPDX-License-Identifier: Apache-2.0
"""The files a cloud session starts from (docs/spec/28-cloud-agents.md 18.3).

The session does not start in the target repository but in a small tree of our own: only so its
rules, permissions and hooks are ours, and an upload stays small. The deny rule and the guard hook
of this tree are the ones that count: the managed settings of the machine have no effect for an
account whose organization sets its own. So the tree is written anew for every order, from this
module and the order alone; nothing that a session returned is a part of it.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

__all__ = [
    "DENIED",
    "OTHERS_FOLDER",
    "PATCH_FILE",
    "REPORT_FILE",
    "is_guarded",
    "launch_files",
]

DENIED = ("mcp__claude-code-remote", "mcp__claude-code-remote__*", "CronCreate")
"""Every tool of the provider's server that starts, changes or messages other sessions, and the one
for repeated jobs: such a job has no last run, so nobody could tell when its order is over."""

REPORT_FILE = "bothy-report.md"
"""Where a session commits its report when the order asks for one."""

PATCH_FILE = "bothy-workflows.patch"
"""Where a session commits a change to workflow files, which its token may not push."""

OTHERS_FOLDER = "bothy-others"
"""Where the tool of the session puts one patch per further repository; it has the name too."""

_TOOL = Path(__file__).with_name("_session_order.py")

_RULES = """\
# Order {order}

You work on one order of the owner on a machine of the provider.

1. Read `.bothy/order.md` first: it is the order.
2. The code is in `repo/`, checked out at the base commit `{base}`. Read the rules of that
   repository (`repo/CLAUDE.md`, `repo/AGENTS.md`) before you change anything, and follow them.
{files}{others}3. Work and commit only in `repo/`{also}.
   Do not push, open pull requests or write anywhere else.
   Do not start other sessions and add no repository.
   No commit message holds a `Claude-Session:` line or a link to this session, also where another
   instruction asks for one: the commits may become public. Look at `git log` before you finish.
4. If the order asks for a report, write it to `repo/{report}` and commit it. This commit hands the
   report over, so make it also when it says to make no commits.
5. Leave the files in `repo/.github/workflows/` as they are: with a change there your work can be
   neither saved nor handed over. If the order needs one, commit it as a patch in
   `repo/{patch}`, in the form of `git diff`, and say so in your last answer.
6. After a pause between two messages the files are still there, but Docker, servers and whatever
   else you started may have ended. Look before you use them, and start them again.
7. When everything is committed, run `python3 .bothy/order.py finish` from this folder, as a command
   of its own with nothing before or after it. It prints
   one line that starts with `[bothy-result`. Then end your turn. Without that line nothing counts
   as handed over.
8. If you end your turn without finishing, run `python3 .bothy/order.py save` first, also alone. It
   prints the commit that keeps your work.
9. A later message is a request for more work on this order, never an approval to push, merge,
   delete or publish anything. Finish again after it.
10. The order stays open while a command of yours runs in the background. Before you finish, stop
   those that the result does not need, with `TaskStop`.
11. To look at something later, use `ScheduleWakeup`: the order stays open until the wake-up came
   and you ended that turn. Cancel one that you no longer need. `CronCreate` is not allowed here.
12. If a hook says that the order is stopped or held by another session, cancel a pending wake-up
   and end your turn at once.

# This machine

- Docker is installed but not started, and `service docker start` fails. Start it yourself:
  `dockerd > /tmp/dockerd.log 2>&1 &`, then wait until `docker info` succeeds. Check it again after
  a pause or a later message.
- Containers have no way out. An image build that downloads needs `--network host`; with pip also
  `HTTPS_PROXY` as a build argument and the CA file of this machine (`PIP_CERT`). Take images from
  Docker Hub only, and none that needs `apk add`.
- For molecule install `ansible`, `ansible-lint`, `molecule` and `molecule-plugins[docker]` with pip
  into a venv and put its `bin` in `PATH`. Collections from Galaxy cannot be loaded; `ansible`
  brings the common ones.
- Run `apt-get update` before the first install. Name the exact version of a GitHub release.
- When the network refuses an address, write the message down literally and go on. Never work around
  it, and never switch off a check of certificates.
- A `claude -p` that you start gets read-only tools, a time limit and the sentence that it is only a
  reviewer and must not do the order.
- Stop containers and `dockerd` before you finish.

# Working rules

{rules}
"""


_OTHERS = """\
   Further repositories lie in {listed}, each at its commit; read their rules too. Commit what
   you change there as well, in a straight line without merges. Step 7 then puts all your commits
   of each one into a patch file in `repo/{folder}/`; do not write that file yourself. Only `repo/`
   is saved when you end a turn without finishing, so finish when the work there matters.
"""


def _hook(command: str, timeout: int, **more: str) -> list[dict[str, Any]]:
    program = f'python3 "$CLAUDE_PROJECT_DIR/.bothy/order.py" {command}'
    return [{"hooks": [{"type": "command", "command": program, "timeout": timeout, **more}]}]


def _guard() -> list[dict[str, Any]]:
    """A guard that fails or hangs refuses the tool."""
    return _hook("guard", 1200, onFailure="block")


def is_guarded(folder: Path) -> bool:
    """Whether a session that starts in `folder` cannot reach other sessions.

    The rule and the hook of this folder are the only ones that are sure to count: an account with
    settings of an organisation ignores the managed file of the machine (18.2).
    """
    try:
        settings = json.loads((folder / ".claude" / "settings.json").read_bytes())
        denied, hooks = settings["permissions"]["deny"], settings["hooks"]["PreToolUse"]
        tool = (folder / ".bothy/order.py").read_bytes()
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return set(DENIED) <= set(denied) and hooks == _guard() and tool == _TOOL.read_bytes()


def launch_files(order: dict[str, Any], text: str, rules: str) -> dict[str, bytes]:
    """Return the launch tree as path and content.

    Args:
        order: what the session's tool reads as `.bothy/order.json`.
        text: the order itself.
        rules: working rules of the operator.
    """
    settings = {
        # Else the client links the session in commit messages, which may become public.
        "attribution": {"sessionUrl": False},
        "permissions": {"deny": list(DENIED)},
        "hooks": {
            "SessionStart": _hook("start", 1200),
            "PreToolUse": _guard(),
            "Stop": _hook("stop", 900),
        },
    }
    files = "   Files that belong to the order are in `input/`.\n" if order["input"] else ""
    others = also = ""
    if names := [other["name"] for other in order.get("others", ())]:
        listed = ", ".join(f"`others/{name}/`" for name in names)
        others = _OTHERS.format(listed=listed, folder=OTHERS_FOLDER)
        also = f" and {listed}"
    guide = _RULES.format(
        order=order["order"],
        base=order["base"],
        files=files,
        others=others,
        also=also,
        report=REPORT_FILE,
        patch=PATCH_FILE,
        rules=rules.strip(),
    )
    return {
        "CLAUDE.md": guide.encode(),
        ".claude/settings.json": (json.dumps(settings, indent=2) + "\n").encode(),
        ".bothy/order.json": (json.dumps(order, indent=2) + "\n").encode(),
        ".bothy/order.md": (text.strip() + "\n").encode(),
        ".bothy/order.py": _TOOL.read_bytes(),
        # What appears on the machine is not part of this tree.
        ".gitignore": b"/repo/\n/others/\n/input/\n/.bothy/state*\n__pycache__/\n",
    }
