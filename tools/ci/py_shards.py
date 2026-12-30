# SPDX-License-Identifier: Apache-2.0
"""Split the tests of one Python project of `make test` into shards and merge their coverage.

The CI job `test (Hermes adapter)` runs as a matrix of shards (ci.yml): each shard runs
`make test PY_PROJECTS=<project> PY_TEST_SHARD=<i>/<n>`, which runs `py_shards.py test`. The job
`test (Hermes adapter coverage)` downloads what the shards recorded and runs `py_shards.py merge`.
It is the pattern of go_shards.py with a test file as the unit.

Assignment: every file below `<project>/tests` with one of pytest's default names is in exactly
one shard, found on disk, so a new file needs no entry anywhere. go_shards.assign balances the
files by their measured duration (TIMINGS); a file without one weighs the median. A shard runs
its files in the order of the whole run.

Shard: pytest with coverage as in the whole run, but without the coverage threshold, which one
shard cannot reach. It records its files, its coverage data and its JUnit report below RECORDS.

Merge: it checks that every shard 1..n ran and that every test file ran in exactly one of them,
combines the coverage data, applies the project's threshold (`fail_under`) and writes
`<project>/coverage.xml` as the whole run does.

Usage:
  py_shards.py test --project P I/N        run the test files of shard I of N
  py_shards.py merge --project P --from DIR
      merge the records of the shards below DIR
  py_shards.py timings --project P REPORT...
      print the duration of each test file from JUnit reports of the shards as JSON (to refresh
      TIMINGS)

Exit codes: 0 done, 1 a check failed (the reason on stderr), else the one of pytest or coverage.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess  # nosec B404 - runs pytest and coverage of the project
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from xml.etree import ElementTree as ET  # nosec B405 - reads the reports pytest wrote

import go_shards

REPO = Path(__file__).resolve().parents[2]
TIMINGS = Path(__file__).resolve().with_name("py_test_timings.json")
# What a shard leaves for the merge, in a folder per project.
RECORDS = Path(".cache/py-shard")
RECORD = "py-shard.json"
DATA = "coverage.data"
REPORT = "junit.xml"
UV_RUN = ["uv", "run", "--locked"]


def test_files(root: Path, project: str) -> list[str]:
    """The test files of `project` in the order of a whole run, relative to the project."""
    base = root / project
    found = {p for name in ("test_*.py", "*_test.py") for p in (base / "tests").rglob(name)}
    return sorted(p.relative_to(base).as_posix() for p in found)


def shard_files(root: Path, project: str, index: int, total: int) -> list[str]:
    """The test files of shard `index` of `total`, in the order of a whole run."""
    units = [go_shards.Unit(project, f"{project}/{f}") for f in test_files(root, project)]
    shards = go_shards.assign(units, go_shards.load_timings(TIMINGS), total)
    return sorted(u.package.removeprefix(f"{project}/") for u in shards[index - 1])


def _run(args: Sequence[str], cwd: Path) -> int:
    return subprocess.run([*UV_RUN, *args], cwd=cwd, check=False).returncode  # nosec B603


def _test(args: argparse.Namespace) -> int:
    index, total = go_shards.parse_shard(args.shard)
    files = shard_files(args.root, args.project, index, total)
    if not files:
        raise ValueError(f"shard {args.shard}: no test file of {args.project}")
    print(f"py-shard {args.shard} of {args.project}: {len(files)} files", flush=True)
    project = args.root / args.project
    out = args.root / RECORDS / args.project
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    options = ["--cov", "--cov-report=", "--cov-fail-under=0", f"--junitxml={out / REPORT}"]
    code = _run(["pytest", *options, *files], project)
    if code == 0:
        shutil.copyfile(project / ".coverage", out / DATA)
        record = {"shard": index, "total": total, "files": files}
        (out / RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return code


def _merge(args: argparse.Namespace) -> int:
    records = sorted(args.source.resolve().rglob(f"{args.project}/{RECORD}"))
    if not records:
        raise ValueError(f"no shard of {args.project} below {args.source}")
    shards = [json.loads(path.read_text(encoding="utf-8")) for path in records]
    totals = {s["total"] for s in shards}
    ran = sorted(s["shard"] for s in shards)
    if len(totals) != 1 or ran != list(range(1, max(totals) + 1)):
        raise ValueError(f"{args.project}: ran shards {ran} of {sorted(totals)}")
    count = Counter(f for s in shards for f in s["files"])
    wrong = [
        f"{f}: in {count[f]} shards"
        for f in sorted({*count, *test_files(args.root, args.project)})
        if count[f] != 1 or not (args.root / args.project / f).is_file()
    ]
    if wrong:
        raise ValueError(f"{args.project}: every test file runs in one shard: {'; '.join(wrong)}")
    print(f"{args.project}: {len(count)} test files ran once in {len(shards)} shards", flush=True)
    data = [str(path.with_name(DATA)) for path in records]
    for command in (["combine", "--keep", *data], ["xml", "-o", "coverage.xml"], ["report"]):
        code = _run(["coverage", *command], args.root / args.project)
        if code != 0:
            return code
    return 0


def _timings(args: argparse.Namespace) -> int:
    # A test's class name is the dotted path of its file, then its class if it has one.
    modules = {f.removesuffix(".py").replace("/", "."): f for f in args.files}
    seconds: Counter[str] = Counter()
    for report in args.reports:
        # The XML is a report pytest wrote in this checkout, no outside input.
        for case in ET.parse(report).iter("testcase"):  # noqa: S314  # nosec B314
            name = case.attrib["classname"]
            [file] = [f for m, f in modules.items() if f"{name}.".startswith(f"{m}.")]
            seconds[f"{args.project}/{file}"] += float(case.attrib["time"])  # type: ignore[assignment]
    print(json.dumps({f: round(s, 1) for f, s in sorted(seconds.items())}, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point; returns the exit code."""
    parser = argparse.ArgumentParser(description="Shards of the tests of a Python project")
    sub = parser.add_subparsers(dest="command", required=True)
    test = sub.add_parser("test")
    test.add_argument("shard")
    merge = sub.add_parser("merge")
    merge.add_argument("--from", dest="source", type=Path, required=True)
    timings = sub.add_parser("timings")
    timings.add_argument("reports", nargs="+", type=Path)
    for command in (test, merge, timings):
        command.add_argument("--project", required=True)
        command.add_argument("--root", type=Path, default=REPO)
    args = parser.parse_args(argv)
    args.files = test_files(args.root, args.project)
    try:
        return {"test": _test, "merge": _merge, "timings": _timings}[args.command](args)
    except ValueError as exc:
        print(f"py_shards: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
