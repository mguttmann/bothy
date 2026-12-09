# SPDX-License-Identifier: Apache-2.0
"""Tests of tools/e2e/id_t16.sh: the run ends the adb server its device discovery started.

FIX-no-adb-host: patrol asks adb also for an iOS simulator, and the first adb command starts an
adb server in a session of its own that outlives the run unless the run ends it.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]

# Stands in for infra/compose/e2e.sh: starts an `adb` daemon in a session of its own with its
# working directory in the tree (as `adb devices` of a device discovery does), then ends with
# the exit code of FAKE_E2E_RC.
FAKE_E2E = """#!/bin/sh
cd "$(dirname "$0")/../../apps/client"
python3 -c '
import os, subprocess, sys
p = subprocess.Popen([sys.argv[1], "300"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
open(sys.argv[2], "w").write(str(p.pid))
' "$FAKE_ADB" "$FAKE_PID"
exit "$FAKE_E2E_RC"
"""


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _tree(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for rel in (
        "tools/e2e/id_t16.sh",
        "tools/ci/device_leftovers.py",
        "infra/compose/test/compose.id-t16.yaml",
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, root / rel)
    e2e = root / "infra" / "compose" / "e2e.sh"
    e2e.write_text(FAKE_E2E, encoding="utf-8")
    e2e.chmod(0o755)
    (root / "apps" / "client").mkdir(parents=True)
    return root


@pytest.mark.skipif(sys.platform == "win32", reason="a bash script with ps and sessions")
@pytest.mark.parametrize("rc", [0, 1, 2])
def test_the_run_ends_the_adb_server_it_started(tmp_path: Path, rc: int) -> None:
    root = _tree(tmp_path)
    adb = tmp_path / "bin" / "adb"
    adb.parent.mkdir()
    # A link keeps the signed binary and makes `adb` the command that ps shows.
    adb.symlink_to(shutil.which("sleep") or "/bin/sleep")
    pid_file = tmp_path / "adb.pid"
    env = {
        **os.environ,
        "FAKE_ADB": str(adb),
        "FAKE_PID": str(pid_file),
        "FAKE_E2E_RC": str(rc),
    }
    done = subprocess.run(
        ["bash", str(root / "tools" / "e2e" / "id_t16.sh")],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    pid = int(pid_file.read_text(encoding="utf-8"))
    try:
        assert done.returncode == rc, done.stdout + done.stderr
        assert f"ended adb pid {pid} of this run" in done.stdout, done.stdout + done.stderr
        assert not _alive(pid)
    finally:
        if _alive(pid):
            os.kill(pid, 9)
