# SPDX-License-Identifier: Apache-2.0
r"""Fail on German text in the tracked files of the repository.

All repository content is English (ruling D-L5). This gate reads every tracked text file and
reports two signs of German:

- German prose: a run of `WINDOW` consecutive words of which at least `MIN_HITS` are German
  function words (articles, pronouns, conjunctions, prepositions, auxiliary verbs). The list
  leaves out words that English text uses as well ("die", "was", "also", "an", "so", "will"),
  so an English sentence does not reach the threshold. One finding per German passage.
- A word with an umlaut or sharp s (a, o, u with diaeresis, sharp s), which English text does
  not need; also when JSON or code writes the letter as an escape such as `\u00fc`.

The allow list (default tools/docs/language-allow.txt) names exceptions: a line `path: <glob>`
excludes the matching files (the German-English glossary, German test samples, this module
with its word list), any other line is a word that may appear verbatim (a proper name).
German that the product itself specifies, such as the output of the `de` locale that a golden
test holds byte for byte, stands between a marker line `language-check: off` and a marker line
`language-check: on`; those lines are skipped. A marker line holds only the marker, optionally
inside a comment (`<!-- ... -->`, `#`, `//`, `%%`), so prose that names a marker is no marker.
An `off` marker without a later `on` marker is a finding.
Binary files (NUL byte in the first block) and text that is not UTF-8 are skipped;
tools/hooks/text_rules.py reports the latter.

Not covered: a single German word without umlaut inside English text (a noun such as
"Abschnitt"). Review and docs/glossary.md handle those.

With `--spec-refs` the gate also checks references into docs/spec, where German leftovers of
the translation (D-W-94) hide as single words:

- a path `spec/NN-name.md` names a file that exists in docs/spec;
- a quoted label after a chapter reference of the form `spec/NN-name.md [section] "Label"` or
  `NN section N.N "Label"` is a section number of chapter NN or text of that chapter (headings,
  table cells and run-in labels count; case, backticks, asterisks and quotes are ignored);
- no old name of the renames file (default tools/docs/spec-ref-renames.txt, lines `old => new`)
  appears; `--fix` replaces each with its new name in place.

Files excluded by the allow list or by a `path: <glob>` line of the renames file, and the
renames file itself, are skipped (merged migrations cannot change, ruling logs and briefs record
history). Not covered: a quoted label after a bare chapter number (`06 "Label"`), since bare
numbers also name ADRs, tickets and sizes; the renames file holds the known ones.

Usage: python tools/docs/language_check.py [--root DIR] [--allow FILE] [--spec-refs
[--renames FILE] [--fix]] [FILE...]
(exit 1 on a finding; without FILE arguments every tracked file of DIR is checked)
"""

from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_ALLOW = REPO / "tools" / "docs" / "language-allow.txt"
DEFAULT_RENAMES = REPO / "tools" / "docs" / "spec-ref-renames.txt"
WINDOW = 12
MIN_HITS = 4
_BINARY_PROBE = 8192
# German function words that are not also common English words or code tokens; one string
# keeps the list readable.
GERMAN_WORDS = frozenset(
    """
    aber alle allen aller alles als auch auf aus bei beim beide beiden bereits bzw dabei
    dadurch dafür daher damit danach dann darf darauf darin darum das dass davon dazu dem denn
    der deren derselbe dessen dich die dies diese diesem diesen dieser dieses doch dort durch
    dürfen ein eine einem einen einer eines einmal etwa euch falls für gegen gibt haben hat
    hatte hier ihm ihn ihnen ihr ihre ihrem ihren ihrer ihres immer indem jede jedem jeden
    jeder jedes jetzt kann kein keine keinem keinen keiner können könnte mehr mich mit
    muss müssen nach nicht nichts noch nur ob oder ohne seine seinem seinen seiner seit
    selbst sich sie sind soll sollen sondern sonst sowie über und uns unser unter vom von
    vor wann warum weil welche welchem welchen welcher welches wenn werden wer wie wieder
    wir wird wurde wurden während zum zur zwischen zwar
    """.split()  # noqa: SIM905 (a word list, not a structure)
)
_UMLAUT = re.compile(r"[äöüÄÖÜß]")
_ESCAPED_UMLAUT = re.compile(r"\\u00(e4|f6|fc|c4|d6|dc|df)", re.IGNORECASE)
_WORD = re.compile(r"[A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)*")
# A word with an umlaut inside markup or code (`[word](x.md)`, `title="word"`, `f("word")`).
_UMLAUT_WORD = re.compile(r"[A-Za-zÄÖÜäöüß]*[ÄÖÜäöüß][A-Za-zÄÖÜäöüß]*(?:-[A-Za-zÄÖÜäöüß]+)*")
_STRIP = "\"'`*_()[]{}<>.,;:!?|/\\#=+~^"
OFF = "language-check: off"
ON = "language-check: on"
_MARKER = re.compile(r"^\s*(?:<!--|#|//|%%)?\s*language-check: (off|on)\s*(?:-->)?\s*$")


@dataclass(frozen=True)
class AllowList:
    """Excluded path globs and words that may appear verbatim."""

    paths: tuple[str, ...]
    words: frozenset[str]

    def excludes(self, name: str) -> bool:
        """Return True if the repository-relative path `name` matches an excluded glob."""
        return any(fnmatch.fnmatchcase(name, glob) for glob in self.paths)


def load_allow_list(path: Path) -> AllowList:
    """Read an allow list: `path: <glob>` lines, word lines, `#` comments and blank lines."""
    paths: list[str] = []
    words: set[str] = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("path:"):
            paths.append(line.removeprefix("path:").strip())
        else:
            words.add(line)
    return AllowList(tuple(paths), frozenset(words))


def _words(text: str) -> tuple[list[tuple[int, str]], int | None]:
    """Return (line, word) of each plain word outside marked regions and an unclosed `off` line."""
    out: list[tuple[int, str]] = []
    off: int | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        marker = _MARKER.match(line)
        if off is None and marker and marker.group(1) == "off":
            off = number
            continue
        if off is not None:
            if marker and marker.group(1) == "on":
                off = None
            continue
        for token in line.split():
            word = token.strip(_STRIP)
            if _WORD.fullmatch(word):
                out.append((number, word))
            else:
                # Markup or code around a word (`[word](x.md)`, `title="word"`, `f("word")`):
                # its umlaut words still count; a lone letter (a dollar-quote tag) is no word.
                out += [(number, w) for w in _UMLAUT_WORD.findall(token) if len(w) > 1]
    return out, off


def _prose(words: list[tuple[int, str]]) -> Iterable[tuple[int, int]]:
    """Yield (line, hits) for each passage where a window reaches `MIN_HITS` German words."""
    hits = [w.lower() in GERMAN_WORDS for _, w in words]
    index = 0
    while index < len(words):
        count = sum(hits[index : index + WINDOW])
        if count >= MIN_HITS:
            start = index + hits[index : index + WINDOW].index(True)
            end = start
            # Extend the passage while the window keeps reaching the threshold.
            while end < len(words) and sum(hits[end : end + WINDOW]) >= MIN_HITS:
                end += 1
            yield words[start][0], count
            index = end + WINDOW
        else:
            index += 1


def check_text(text: str, allowed: frozenset[str]) -> list[tuple[int, str]]:
    """Return (line, message) for German prose and for umlaut words not in `allowed`."""
    words, unclosed = _words(_ESCAPED_UMLAUT.sub(lambda m: chr(int(m.group(1), 16)), text))
    found = [
        (line, f"German prose ({hits} of {WINDOW} words are German function words)")
        for line, hits in _prose(words)
    ]
    for line, word in words:
        if _UMLAUT.search(word) and word not in allowed:
            found.append((line, f"word with umlaut or sharp s: {word!r}"))
    if unclosed is not None:
        found.append((unclosed, f"{OFF!r} without a later {ON!r}"))
    return sorted(found)


def check_file(path: Path, allow: AllowList) -> list[str]:
    """Return one message per finding in `path` as `path:line: message`."""
    data = path.read_bytes()
    if b"\x00" in data[:_BINARY_PROBE]:
        return []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return []
    return [f"{path}:{line}: {message}" for line, message in check_text(text, allow.words)]


@dataclass(frozen=True)
class Renames:
    """Old spec references with their new form, and path globs the reference check skips."""

    paths: tuple[str, ...]
    pairs: tuple[tuple[str, str], ...]

    def excludes(self, name: str) -> bool:
        """Return True if the repository-relative path `name` matches an excluded glob."""
        return any(fnmatch.fnmatchcase(name, glob) for glob in self.paths)


def load_renames(path: Path) -> Renames:
    """Read a renames file: `path: <glob>` lines, `old => new` lines, `#` comments, blanks."""
    paths: list[str] = []
    pairs: list[tuple[str, str]] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("path:"):
            paths.append(line.removeprefix("path:").strip())
            continue
        old, sep, new = line.partition(" => ")
        if not sep or not old.strip() or not new.strip():
            raise ValueError(f"{path}:{number}: expected `old => new` or `path: <glob>`")
        pairs.append((old.strip(), new.strip()))
    # Longest first, so that a longer old name wins over a shorter one inside it.
    return Renames(tuple(paths), tuple(sorted(pairs, key=lambda p: -len(p[0]))))


_SPEC_PATH = re.compile(r"\bspec/(?P<name>(?P<nn>\d\d)-[a-z0-9-]+\.md)")
_CITED_LABEL = re.compile(
    r"(?:\bspec/(?P<file>\d\d)-[a-z0-9-]+\.md|\b(?P<chapter>\d\d) section)"
    r"(?:,? (?:section|sections|item|rule|row|table))?"
    r"(?:,? \d+(?:\.\d+)*)?"
    r"(?:,? (?:item|rule|row|table|column|point)(?: \d+)?)?"
    r',? \(?"(?P<label>[^"\n]{2,80})"'
)
_SECTION = re.compile(r"(?m)^#{1,6}\s+(\d+(?:\.\d+)*)\.?\s")


def _norm(text: str) -> str:
    """Lower case without backticks, asterisks and quotes, with single spaces."""
    text = re.sub(r"[`*\"]", "", text).lower()
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True)
class SpecIndex:
    """File names, section numbers and normalized text of the chapters of docs/spec."""

    names: frozenset[str]
    sections: dict[str, frozenset[str]]
    texts: dict[str, str]

    @classmethod
    def load(cls, spec_dir: Path) -> SpecIndex:
        """Index the chapters `NN-name.md` of `spec_dir`."""
        names: set[str] = set()
        sections: dict[str, frozenset[str]] = {}
        texts: dict[str, str] = {}
        for path in sorted(spec_dir.glob("[0-9][0-9]-*.md")):
            text = path.read_text(encoding="utf-8")
            names.add(path.name)
            sections[path.name[:2]] = frozenset(_SECTION.findall(text))
            texts[path.name[:2]] = _norm(text)
        return cls(frozenset(names), sections, texts)

    def resolves(self, chapter: str, label: str) -> bool:
        """Return True if `label` is a section number or text of chapter `chapter`."""
        if chapter not in self.texts:
            return True  # no chapter of that number: not a reference this check knows
        bare = label.strip().rstrip(".")
        if bare in self.sections[chapter]:
            return True
        wanted = _norm(re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", label.strip())).strip(" .:,")
        return bool(wanted) and wanted in self.texts[chapter]


def check_spec_refs(text: str, index: SpecIndex, renames: Renames) -> list[tuple[int, str]]:
    """Return (line, message) for missing spec files, unresolved labels and old names."""
    found: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for match in _SPEC_PATH.finditer(line):
            if match.group("name") not in index.names:
                found.append((number, f"docs/spec has no file {match.group('name')!r}"))
        for match in _CITED_LABEL.finditer(line):
            chapter = match.group("file") or match.group("chapter")
            if not index.resolves(chapter, match.group("label")):
                found.append(
                    (number, f"chapter {chapter} has no section or text {match.group('label')!r}")
                )
        for old, new in renames.pairs:
            if old in line:
                found.append((number, f"old spec reference {old!r}, write {new!r}"))
    return found


def fix_spec_refs(text: str, renames: Renames) -> str:
    """Return `text` with every old name of `renames` replaced by its new name."""
    for old, new in renames.pairs:
        text = text.replace(old, new)
    return text


def tracked_files(root: Path) -> list[str]:
    """Return the tracked files of the repository at `root`, relative to it."""
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"], check=True, capture_output=True
    ).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def _spec_ref_problems(
    path: Path, rel: str, index: SpecIndex, renames: Renames, *, fix: bool
) -> list[str]:
    """Return the spec reference findings of one file; with `fix` first apply the renames."""
    data = path.read_bytes()
    if b"\x00" in data[:_BINARY_PROBE]:
        return []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return []
    if fix:
        fixed = fix_spec_refs(text, renames)
        if fixed != text:
            path.write_bytes(fixed.encode("utf-8"))
            text = fixed
    return [f"{rel}:{line}: {message}" for line, message in check_spec_refs(text, index, renames)]


def main(argv: list[str] | None = None) -> int:
    """Check the given or all tracked files; returns 1 if German text was found."""
    parser = argparse.ArgumentParser(description="Fail on German text in tracked files.")
    parser.add_argument("--root", type=Path, default=REPO)
    parser.add_argument("--allow", type=Path, default=DEFAULT_ALLOW)
    parser.add_argument("--spec-refs", action="store_true", help="also check spec references")
    parser.add_argument("--renames", type=Path, default=DEFAULT_RENAMES)
    parser.add_argument("--fix", action="store_true", help="replace old spec references")
    parser.add_argument("files", nargs="*")
    args = parser.parse_args(argv)
    if args.fix and not args.spec_refs:
        parser.error("--fix needs --spec-refs")
    allow = load_allow_list(args.allow)
    renames = load_renames(args.renames) if args.spec_refs else None
    index = SpecIndex.load(args.root / "docs" / "spec") if args.spec_refs else None
    names = args.files or tracked_files(args.root)
    problems: list[str] = []
    for name in names:
        rel = Path(name).relative_to(args.root) if Path(name).is_absolute() else Path(name)
        path = args.root / rel
        if allow.excludes(rel.as_posix()) or not path.is_file():
            continue
        problems += [
            p.replace(f"{path}:", f"{rel.as_posix()}:", 1) for p in check_file(path, allow)
        ]
        if renames is None or index is None or renames.excludes(rel.as_posix()):
            continue
        if path.resolve() == args.renames.resolve():
            continue  # the renames file names every old form on purpose
        problems += _spec_ref_problems(path, rel.as_posix(), index, renames, fix=args.fix)
    for problem in problems:
        print(f"language: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
