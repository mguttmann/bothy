# SPDX-License-Identifier: Apache-2.0
"""The adapter's test suite against a Hermes checkout, second step of ``hermes-compat``.

Run by ``ops/hermes-compat`` in the adapter's own development environment (``uv run``) after
the symbol check passed. It runs the unit tests and the Fake-Hermes scenarios
(``tests/unit``, ``tests/fake_hermes``) with ``--hermes-canary`` and ``--hermes-python``: the
scenarios install the checkout's HEAD commit from its own lock with that interpreter into a
throwaway directory and drive real Hermes gateways with the adapter against a fake
server and a fake model. It adds a ``suite`` part to the report of ``--out`` and sets
``result`` to ``broken`` when a test fails (rulings: D-HERMES-FAST-UPDATE-9).

Exit 0 when every test passed, 1 when one failed, 2 when the suite could not run.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess  # nosec B404 - argument lists, never a shell
import sys
import tempfile
import time
import xml.etree.ElementTree as ET  # nosec B405 - our own pytest's JUnit file
from pathlib import Path
from typing import Any

COMPONENT = Path(__file__).resolve().parents[1]
SUITE = ("tests/unit", "tests/fake_hermes")
SUITE_TIMEOUT_S = 3 * 3600
EXIT_OK, EXIT_BROKEN, EXIT_ERROR = 0, 1, 2


def failed_tests(junit: Path) -> tuple[int, int, list[str]]:
    """Tests run, skipped, and the ids of the failed ones (failures and errors) of a JUnit file."""
    root = ET.parse(junit).getroot()  # noqa: S314  # nosec B314 - written by our own pytest
    total = skipped = 0
    failed: list[str] = []
    for case in root.iter("testcase"):
        total += 1
        if case.find("skipped") is not None:
            skipped += 1
        if case.find("failure") is not None or case.find("error") is not None:
            failed.append(f"{case.get('classname', '')}::{case.get('name', '')}")
    return total, skipped, failed


def _dirty(canary: Path) -> bool:
    done = subprocess.run(  # nosec B603 B607 - fixed argument list, git from PATH
        [
            "git",
            "--no-optional-locks",
            "-C",
            str(canary),
            "status",
            "--porcelain",
            "--untracked-files=no",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise OSError(f"{canary}: git status failed: {done.stderr.strip()}")
    return bool(done.stdout.strip())


def run_suite(canary: Path, python: str, log: Path) -> dict[str, Any]:
    """Run the suite against ``canary`` and return the ``suite`` part of the report."""
    with tempfile.TemporaryDirectory(prefix="hermes-suite-") as scratch:
        junit = Path(scratch) / "junit.xml"
        command = [
            sys.executable,
            "-B",
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-q",
            "-rfE",
            *SUITE,
            f"--hermes-canary={canary}",
            f"--hermes-python={python}",
            f"--junitxml={junit}",
        ]
        started = time.monotonic()
        with log.open("w", encoding="utf-8") as handle:
            # The operator's own canary and interpreter (D-HERMES-FAST-UPDATE-10).
            done = subprocess.run(  # nosec B603 - fixed argument list  # NOSONAR
                command,
                cwd=COMPONENT,
                # The caller's PYTEST_ADDOPTS could select or skip tests (--collect-only).
                env={
                    **{k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"},
                    "HERMES_COMPAT_IN_SUITE": "1",
                },
                stdout=handle,
                stderr=subprocess.STDOUT,
                timeout=SUITE_TIMEOUT_S,
                check=False,
            )
        total, skipped, failed = failed_tests(junit) if junit.is_file() else (0, 0, [])
    return {
        "ran": True,
        "paths": list(SUITE),
        "exit_code": done.returncode,
        "tests": total,
        "skipped": skipped,
        "failed": failed,
        "duration_s": round(time.monotonic() - started),
        "log": str(log),
    }


def main(argv: list[str] | None = None) -> int:
    """``hermes_suite.py --canary C --python P --out F``: run the suite, extend the report."""
    parser = argparse.ArgumentParser(prog="hermes-compat (suite)")
    parser.add_argument("--canary", type=Path, required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    report = json.loads(args.out.read_text(encoding="utf-8"))
    log = args.out.with_name(args.out.name + ".suite.log")
    try:
        if _dirty(args.canary.resolve()):
            raise OSError(f"{args.canary} has local changes: the suite installs its HEAD commit")
        suite = run_suite(args.canary.resolve(), args.python, log)
    except (OSError, subprocess.SubprocessError, ET.ParseError) as exc:
        suite = {"ran": False, "error": f"{type(exc).__name__}: {exc}", "log": str(log)}
    report["suite"] = suite
    if (
        not suite["ran"]
        or suite["exit_code"] not in (0, 1)
        or (suite["exit_code"] == 1 and not suite["failed"])
        or not suite["tests"]  # no test ran: no verdict
    ):
        # pytest itself could not run (usage, collection, interruption): no verdict.
        report["result"] = "error"
        report["error"] = f"the test suite did not run through, see {log}"
        code = EXIT_ERROR
    elif suite["failed"]:
        report["result"] = "broken"
        report.pop("error", None)
        code = EXIT_BROKEN
    else:
        report["result"] = "passt"
        report.pop("error", None)
        code = EXIT_OK
    tmp = args.out.with_name(args.out.name + ".tmp")
    tmp.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(args.out)
    if code == EXIT_OK:
        print(f"hermes-compat: suite passed ({suite['tests']} tests, {suite['duration_s']} s)")
    elif code == EXIT_BROKEN:
        print(f"hermes-compat: {len(suite['failed'])} failed tests (log {log}):")
        for name in suite["failed"]:
            print(f"  {name}")
    else:
        print(f"hermes-compat: error: {report['error']}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
