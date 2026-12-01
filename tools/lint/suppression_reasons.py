# SPDX-License-Identifier: Apache-2.0
"""Every Python `# noqa` and every Dart `// ignore` names its rule and says why.

Go holds this rule with nolintlint (`require-explanation` in services/*/.golangci.yml); this tool
holds it for the two languages whose linters do not:

- Python: a `# noqa` lists its rule codes (`# noqa: S310`, never a bare `# noqa`).
- Dart: a `// ignore: <rule>` or `// ignore_for_file: <rule>` names at least one rule.
- Both: the reason is text with a word after the rules on the same line
  (`# noqa: S310 - a constant https URL`, `// ignore: avoid_print - the test reports to the
  console`), or a comment line directly above the line (a line that holds only a comment), or
  the nearest suppression above it, with no blank line between, has the same rules and a reason
  (a block of imports under one comment). Other directives on the line (`# nosec B603`,
  `# type: ignore[...]`, `# pragma: no cover`) are no reason.

Generated code is not checked (GENERATED): its suppressions come from the generator. Nor are
the hash-pinned inputs of recorded fixtures (PINNED), until their next recording.

Usage: python tools/lint/suppression_reasons.py [--root DIR] [FILE...]
Output: one line per finding `file:line: <message>`. Exit 1 on a finding; without FILE arguments
every tracked `*.py` and `*.dart` file of DIR is checked.
"""

from __future__ import annotations

import argparse
import fnmatch
import io
import re
import subprocess
import sys
import tokenize
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
# Generated sources: their suppressions come from the generator, not from a person.
GENERATED = (
    "*/generated/*",
    "*.g.dart",
    "*.freezed.dart",
    "*.gen.dart",
    "*.gen.py",
    "*_pb2.py",
)
# Inputs of recorded fixtures that pin a hash over these files: the Hermes adapter's probe plugin
# and harness (plugins/hermes-adapter/tests/hermes_harness/fixtures.py). An edit there needs a
# new recording against a real Hermes, so their suppressions get reasons with that recording.
PINNED = (
    "plugins/hermes-adapter/tests/recording/probe_plugin/*",
    "plugins/hermes-adapter/tests/hermes_harness/*",
)
_NOQA = re.compile(r"#\s*noqa\b(?P<rest>.*)$", re.IGNORECASE)
_NOQA_CODES = re.compile(r"^:\s*[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*")
_DART_IGNORE = re.compile(r"//\s*ignore(?:_for_file)?:(?P<rest>.*)$")
_DART_RULES = re.compile(r"^\s*[a-z_][a-z0-9_.]*(?:\s*,\s*[a-z_][a-z0-9_.]*)*")
# Directives that may follow a suppression on the same line but explain nothing.
_DIRECTIVE = re.compile(
    r"#\s*(?:nosec(?:\s+B[0-9]+(?:\s*,\s*B[0-9]+)*)?|type:\s*ignore(?:\[[^\]]*\])?"
    r"|pragma:\s*no\s+cover|noqa\b[^#]*)",
    re.IGNORECASE,
)
_WORD = re.compile(r"[A-Za-z]{2,}")


def _explains(text: str) -> bool:
    """Return True if `text` (what follows the rule list) holds a word that is no directive."""
    return bool(_WORD.search(_DIRECTIVE.sub(" ", text)))


def _suppression(line: str, suffix: str) -> tuple[str, str, str] | None:
    """Return (kind, rules, rest) of the suppression on `line`, or None.

    kind is "" for a well-formed suppression, else the message of a missing rule list.
    """
    if suffix == ".py":
        match = _NOQA.search(line)
        if not match:
            return None
        rest = match.group("rest")
        codes = _NOQA_CODES.match(rest)
        if not codes:
            return ("`# noqa` without rule codes (write `# noqa: <code> - <why>`)", "", "")
        return ("", codes.group(0), rest[codes.end() :])
    match = _DART_IGNORE.search(line)
    if not match:
        return None
    rest = match.group("rest")
    rules = _DART_RULES.match(rest)
    if not rules or not rules.group(0).strip():
        return ("`// ignore` without a rule name", "", "")
    return ("", rules.group(0), rest[rules.end() :])


def _python_comments(text: str) -> dict[int, str] | None:
    """Return line index -> comment of every Python comment, or None if `text` does not parse.

    Only real comments count: `# noqa` inside a string (a template, a docstring) is no
    suppression.
    """
    comments: dict[int, str] = {}
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                comments[token.start[0] - 1] = token.string
    except (tokenize.TokenError, SyntaxError):
        return None
    return comments


def _comment_only(line: str, suffix: str) -> bool:
    """Return True if `line` holds only a comment that is no suppression itself."""
    stripped = line.strip()
    marker = "#" if suffix == ".py" else "//"
    return stripped.startswith(marker) and _suppression(line, suffix) is None


def _in_block(lines: list[str], index: int, key: str, explained: dict[int, str | None]) -> bool:
    """Return True if the suppression above, in one block, has the same rules and a reason.

    The block ends at a blank line: one comment above the first of a block of imports explains
    all of them.
    """
    for above in range(index - 1, -1, -1):
        if not lines[above].strip():
            return False
        if above in explained:
            return explained[above] == key  # None for a suppression without a reason
    return False


def check_text(text: str, suffix: str) -> list[tuple[int, str]]:
    """Return (line, message) for each suppression of a `.py` or `.dart` text without a reason."""
    name = "`# noqa`" if suffix == ".py" else "`// ignore`"
    found: list[tuple[int, str]] = []
    # line index -> normalized rules of a suppression with a reason, None for one without
    explained: dict[int, str | None] = {}
    lines = text.splitlines()
    # Python: the comments of the tokenizer; a text that does not parse is read line by line.
    comments = _python_comments(text) if suffix == ".py" else None
    for index, line in enumerate(lines):
        if comments is not None and index not in comments:
            continue
        parsed = _suppression(comments[index] if comments is not None else line, suffix)
        if parsed is None:
            continue
        problem, rules, rest = parsed
        if problem:
            found.append((index + 1, problem))
            continue
        key = re.sub(r"[\s:]", "", rules)
        above = lines[index - 1] if index > 0 else ""
        if (
            _explains(rest)
            or _comment_only(above, suffix)
            or _in_block(lines, index, key, explained)
        ):
            explained[index] = key
            continue
        explained[index] = None
        found.append((index + 1, f"{name} without a reason (same line or comment line above)"))
    return found


def check_python(text: str) -> list[tuple[int, str]]:
    """Return (line, message) for each `# noqa` without rule codes or without a reason."""
    return check_text(text, ".py")


def check_dart(text: str) -> list[tuple[int, str]]:
    """Return (line, message) for each `// ignore` without a rule or without a reason."""
    return check_text(text, ".dart")


def check_file(path: Path) -> list[tuple[int, str]]:
    """Return the findings of one Python or Dart file; other files and binary text give none."""
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    if path.suffix == ".py":
        return check_python(text)
    if path.suffix == ".dart":
        return check_dart(text)
    return []


def tracked_files(root: Path) -> list[str]:
    """Return the tracked `*.py` and `*.dart` files of the repository at `root`."""
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.py", "*.dart"],
        check=True,
        capture_output=True,
    ).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def generated(name: str) -> bool:
    """Return True if the repository-relative path `name` is generated code."""
    return any(fnmatch.fnmatchcase(name, glob) for glob in GENERATED)


def pinned(name: str) -> bool:
    """Return True if the repository-relative path `name` is a hash-pinned recording input."""
    return any(fnmatch.fnmatchcase(name, glob) for glob in PINNED)


def main(argv: list[str] | None = None) -> int:
    """Check the given or all tracked files; returns 1 on a finding."""
    parser = argparse.ArgumentParser(description="Lint suppressions name their rule and reason.")
    parser.add_argument("--root", type=Path, default=REPO)
    parser.add_argument("files", nargs="*")
    args = parser.parse_args(argv)
    names = args.files or tracked_files(args.root)
    problems: list[str] = []
    for name in names:
        rel = Path(name).relative_to(args.root) if Path(name).is_absolute() else Path(name)
        if generated(rel.as_posix()) or pinned(rel.as_posix()) or not (args.root / rel).is_file():
            continue
        problems += [f"{rel.as_posix()}:{n}: {m}" for n, m in check_file(args.root / rel)]
    for problem in problems:
        print(f"suppression: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
