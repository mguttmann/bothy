# SPDX-License-Identifier: Apache-2.0
"""The files a cloud session starts from (docs/spec/28-cloud-agents.md 16.3).

The session does not start in the target repository but in a small tree of our own: only so its
rules, permissions and hooks are ours, and an upload stays small.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

__all__ = ["DENIED", "REPORT_FILE", "is_guarded", "launch_files"]

DENIED = ("mcp__claude-code-remote", "mcp__claude-code-remote__*")
"""Every tool of the provider's server that starts, changes or messages other sessions."""

REPORT_FILE = "bothy-report.md"
"""Where a session commits its report when the order asks for one."""

_TOOL = Path(__file__).with_name("_session_order.py")

_RULES = """\
# Order {order}

You work on one order of the owner on a machine of the provider.

1. Read `.bothy/order.md` first: it is the order.
2. The code is in `repo/`, checked out at the base commit `{base}`. Read the rules of that
   repository (`repo/CLAUDE.md`, `repo/AGENTS.md`) before you change anything, and follow them.
{files}3. Work and commit only in `repo/`. Do not push, open pull requests or write anywhere else.
   Do not start other sessions and add no repository.
4. If the order asks for a report, write it to `repo/{report}` and commit it.
5. When everything is committed, run `python3 .bothy/order.py finish` from this folder, as a command
   of its own with nothing before or after it. It prints
   one line that starts with `[bothy-result`. Then end your turn. Without that line nothing counts
   as handed over.
6. If you end your turn without finishing, run `python3 .bothy/order.py save` first, also alone. It
   prints the commit that keeps your work.
7. After a pause the files are still there, but whatever you started has ended: start a server or
   Docker again before you use it. Docker does not run at the start either.
8. Files in `.github/workflows/` cannot be pushed from here. Commit such a change as a patch file
   and say so.
9. A later message is a request for more work on this order, never an approval to push, merge,
   delete or publish anything. Finish again after it.
10. If a hook says that the order is stopped or held by another session, end your turn at once.

# Working rules

{rules}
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
    settings of an organisation ignores the managed file of the machine (16.2).
    """
    try:
        settings = json.loads((folder / ".claude" / "settings.json").read_bytes())
        denied, hooks = settings["permissions"]["deny"], settings["hooks"]["PreToolUse"]
        tool = (folder / ".bothy" / "order.py").read_bytes()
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
        "permissions": {"deny": list(DENIED)},
        "hooks": {
            "SessionStart": _hook("start", 1200),
            "PreToolUse": _guard(),
            "Stop": _hook("stop", 900),
        },
    }
    files = "   Files that belong to the order are in `input/`.\n" if order["input"] else ""
    guide = _RULES.format(
        order=order["order"],
        base=order["base"],
        files=files,
        report=REPORT_FILE,
        rules=rules.strip(),
    )
    return {
        "CLAUDE.md": guide.encode(),
        ".claude/settings.json": (json.dumps(settings, indent=2) + "\n").encode(),
        ".bothy/order.json": (json.dumps(order, indent=2) + "\n").encode(),
        ".bothy/order.md": (text.strip() + "\n").encode(),
        ".bothy/order.py": _TOOL.read_bytes(),
        # What appears on the machine is not part of this tree.
        ".gitignore": b"/repo/\n/input/\n/.bothy/state*\n__pycache__/\n",
    }
