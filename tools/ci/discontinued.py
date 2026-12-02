# SPDX-License-Identifier: Apache-2.0
"""Abandoned packages in the lock files: discontinued on pub.dev, deprecated on npm.

The advisory gate (`make osv`) reports known vulnerabilities only; a package whose publisher has
given it up stays silent there until its first advisory, and then has no fix (issue #752: five
discontinued packages shipped in the desktop app). This tool asks the registries about every
package of the tracked lock files once a day (`make discontinued`, a step of advisories.yml;
docs/quality/gates.md, "Advisories"):

- `pubspec.lock`: every package with `source: hosted` from pub.dev; pub.dev answers
  `isDiscontinued` (and `replacedBy`) at `/api/packages/<name>`.
- `package-lock.json`: every package under `node_modules/` that comes from the npm registry;
  npm answers `deprecated` (the publisher's message) at `/<name>/<version>`.

A finding fails the run unless `quality/discontinued-allowed.txt` names the package with a reason
(`<ecosystem> <name> <reason>`, ecosystem `pub` or `npm`); an entry that no lock file needs any
more fails too, so the list never keeps a stale excuse. A registry that does not answer is an
error, never a pass. The tool needs the network, so it runs in the daily workflow and not in
`make check`.

Usage:
  discontinued.py [--repo DIR] [--allowed FILE] [--answers FILE]
Exit codes: 0 nothing abandoned, 1 a finding, a stale allow entry or an error.

`--answers` replaces the registries with a JSON file (`{"pub": {"<name>": {...}}, "npm":
{"<name>@<version>": {...}}}`), the answers the registries would give: the tests and a dry run
with a planted entry use it.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

PUB_API = "https://pub.dev/api/packages/"
NPM_REGISTRY = "https://registry.npmjs.org/"
DEFAULT_ALLOWED = "quality/discontinued-allowed.txt"
TIMEOUT_SECONDS = 30
WORKERS = 8
USER_AGENT = "bothy-ci-discontinued"

# Fetches a registry document; raises on any failure.
Fetch = Callable[[str, str, str], dict[str, Any]]


@dataclass(frozen=True, order=True)
class Package:
    """A package of a lock file."""

    ecosystem: str  # "pub" or "npm"
    name: str
    version: str


@dataclass(frozen=True)
class Finding:
    """An abandoned package with the registry's words and the lock files that hold it."""

    package: Package
    message: str
    locks: tuple[str, ...]


def pub_packages(text: str) -> set[Package]:
    """Return the pub.dev packages of a `pubspec.lock`."""
    doc = yaml.safe_load(text) or {}
    out: set[Package] = set()
    for name, entry in (doc.get("packages") or {}).items():
        if not isinstance(entry, dict) or entry.get("source") != "hosted":
            continue
        desc = entry.get("description") or {}
        url = desc.get("url", "") if isinstance(desc, dict) else ""
        if url.rstrip("/") not in ("https://pub.dev", "https://pub.dartlang.org"):
            continue
        out.add(Package("pub", str(name), str(entry.get("version", ""))))
    return out


def npm_packages(text: str) -> set[Package]:
    """Return the npm registry packages of a `package-lock.json` (lockfile version 2 or 3)."""
    doc = json.loads(text)
    out: set[Package] = set()
    for path, entry in (doc.get("packages") or {}).items():
        if "node_modules/" not in path or not isinstance(entry, dict) or entry.get("link"):
            continue
        resolved = str(entry.get("resolved", ""))
        if resolved and not resolved.startswith(NPM_REGISTRY):
            continue
        name = str(entry.get("name") or path.rsplit("node_modules/", 1)[1])
        out.add(Package("npm", name, str(entry.get("version", ""))))
    return out


def lock_files(repo: Path) -> list[str]:
    """Return the tracked `pubspec.lock` and `package-lock.json` files of `repo`."""
    out = subprocess.run(
        [
            "git",
            "ls-files",
            "--",
            "pubspec.lock",
            "*/pubspec.lock",
            "package-lock.json",
            "*/package-lock.json",
        ],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return sorted(line for line in out.splitlines() if line)


def read_locks(repo: Path, locks: Iterable[str]) -> dict[Package, list[str]]:
    """Return every package of `locks` with the lock files that hold it."""
    held: dict[Package, list[str]] = {}
    for lock in locks:
        text = (repo / lock).read_text(encoding="utf-8")
        found = pub_packages(text) if lock.endswith("pubspec.lock") else npm_packages(text)
        for package in found:
            held.setdefault(package, []).append(lock)
    return held


def http_fetch(ecosystem: str, name: str, version: str) -> dict[str, Any]:
    """Return the registry document of a package (pub.dev) or package version (npm)."""
    if ecosystem == "pub":
        url = PUB_API + urllib.parse.quote(name, safe="")
    else:
        url = f"{NPM_REGISTRY}{urllib.parse.quote(name, safe='@')}/{urllib.parse.quote(version)}"
    # Only the two https addresses above, never a scheme from the input.
    request = urllib.request.Request(  # noqa: S310
        url, headers={"Accept": "application/json", "User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310  # nosec B310
        return _document(json.loads(response.read()))


def answers_fetch(path: Path) -> Fetch:
    """Return a fetch that answers from the JSON file `path` (see the module docstring)."""
    answers = json.loads(path.read_text(encoding="utf-8"))

    def fetch(ecosystem: str, name: str, version: str) -> dict[str, Any]:
        key = name if ecosystem == "pub" else f"{name}@{version}"
        doc = answers.get(ecosystem, {}).get(key)
        if doc is None:
            raise LookupError(f"no answer for {ecosystem} {key}")
        return _document(doc)

    return fetch


def _document(value: Any) -> dict[str, Any]:
    """Return `value` when it is a JSON object; raise ValueError otherwise."""
    if not isinstance(value, dict):
        raise ValueError("the registry answered no JSON object")
    return value


def verdict(package: Package, doc: dict[str, Any]) -> str | None:
    """Return the registry's words when `doc` marks `package` abandoned, else None."""
    if package.ecosystem == "pub":
        if doc.get("isDiscontinued") is True:
            replaced = doc.get("replacedBy")
            return "discontinued" + (f", replaced by {replaced}" if replaced else "")
        return None
    deprecated = doc.get("deprecated")
    if isinstance(deprecated, str) and deprecated:
        return f"deprecated: {deprecated}"
    if deprecated is True:
        return "deprecated"
    return None


def read_allowed(path: Path) -> dict[tuple[str, str], str]:
    """Return the allowed (ecosystem, name) pairs of `path` with their reasons.

    Raises:
        ValueError: a line without a reason or with an unknown ecosystem.
    """
    if not path.exists():
        return {}
    allowed: dict[tuple[str, str], str] = {}
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 2)
        if len(parts) < 3 or parts[0] not in ("pub", "npm"):
            raise ValueError(f"{path}:{number}: want '<pub|npm> <name> <reason>'")
        allowed[(parts[0], parts[1])] = parts[2]
    return allowed


def scan(
    held: dict[Package, list[str]], fetch: Fetch, workers: int = WORKERS
) -> tuple[list[Finding], list[str]]:
    """Ask the registry about every package of `held`; return the findings and the errors."""
    # pub.dev answers per package, npm per version.
    queries = sorted(
        {(p.ecosystem, p.name, "" if p.ecosystem == "pub" else p.version) for p in held}
    )

    def ask(query: tuple[str, str, str]) -> tuple[tuple[str, str, str], Any]:
        try:
            return query, fetch(*query)
        except (OSError, ValueError, LookupError, urllib.error.URLError) as err:
            return query, err

    with ThreadPoolExecutor(max_workers=workers) as pool:
        answers = dict(pool.map(ask, queries))
    findings: list[Finding] = []
    errors: list[str] = []
    for package in sorted(held):
        answer = answers[
            (package.ecosystem, package.name, "" if package.ecosystem == "pub" else package.version)
        ]
        if isinstance(answer, Exception):
            errors.append(f"{package.ecosystem} {package.name} {package.version}: {answer}")
            continue
        words = verdict(package, answer)
        if words:
            findings.append(Finding(package, words, tuple(sorted(held[package]))))
    # One error per query is enough.
    return findings, sorted(set(errors))


def main(argv: list[str] | None = None, fetch: Fetch | None = None) -> int:
    """Run the check; see the module docstring."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--allowed", type=Path)
    parser.add_argument("--answers", type=Path)
    args = parser.parse_args(argv)
    repo: Path = args.repo
    try:
        allowed = read_allowed(args.allowed or repo / DEFAULT_ALLOWED)
    except ValueError as err:
        print(f"discontinued: {err}", file=sys.stderr)
        return 1
    if fetch is None:
        fetch = answers_fetch(args.answers) if args.answers else http_fetch
    held = read_locks(repo, lock_files(repo))
    findings, errors = scan(held, fetch)
    failed = False
    for error in errors:
        print(f"discontinued: no answer from the registry: {error}", file=sys.stderr)
        failed = True
    used: set[tuple[str, str]] = set()
    for f in findings:
        key = (f.package.ecosystem, f.package.name)
        where = ", ".join(f.locks)
        if key in allowed:
            used.add(key)
            print(
                f"allowed   {f.package.ecosystem} {f.package.name} {f.package.version} "
                f"({f.message}) in {where}: {allowed[key]}"
            )
            continue
        print(
            f"ABANDONED {f.package.ecosystem} {f.package.name} {f.package.version} "
            f"({f.message}) in {where}"
        )
        failed = True
    names = {(p.ecosystem, p.name) for p in held}
    for key in sorted(allowed):
        if key not in names or key not in used:
            print(
                f"STALE     {key[0]} {key[1]}: allowed, but no lock file holds it abandoned "
                f"any more; remove the line"
            )
            failed = True
    print(
        f"discontinued: {len(held)} packages, {len(findings)} abandoned, "
        f"{len(errors)} without an answer"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
