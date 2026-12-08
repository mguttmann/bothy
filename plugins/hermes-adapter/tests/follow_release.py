# SPDX-License-Identifier: Apache-2.0
"""The pin follows the newest upstream release of Hermes Agent (D-HERMES-V1-1).

Production runs an upstream release without local patches since Hermes Agent ``v1.0.0``, so the
pin names the newest release tag and the commit it points to. The scheduled workflow
``.github/workflows/hermes-pin.yml`` runs ``bump`` once a day (D-HERMES-PIN-2): it reads the
release tags of the pinned repository with ``git ls-remote --tags`` and, when a release newer
than the pin exists and no maintainer works on the open proposal, rewrites the pin file
(``tag``, ``commit``, ``recorded_on``) and the sentence "Current pin: ..." of spec 09 section
17.10. The workflow then records again and runs the component's tests. A release tag is ``v`` and
dot-separated numbers only; canaries and release candidates never count (D-HERMES-COMPAT-1).
Standard library only, so the workflow runs it without the project environment:

    uv run --no-project --python 3.14 plugins/hermes-adapter/tests/follow_release.py \
        bump --root . [--proposal REF] [--github-output PATH]

Exit codes: 0 done (``propose=true|false`` in the output), 1 an error, 2 a usage error.
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

#: The standing ruling of the pin; the pin file and 17.10 name it.
FOLLOW_RELEASE: Final = "D-HERMES-V1-1"
#: The branch of the one open proposal; the workflow force-pushes it while only the bot wrote it.
BRANCH: Final = "bot/hermes-release-pin"
#: Commit identity of the workflow (the GitHub Actions bot).
BOT_NAME: Final = "github-actions[bot]"
BOT_EMAIL: Final = "41898282+github-actions[bot]@users.noreply.github.com"
PIN_PATH: Final = "plugins/hermes-adapter/tests/hermes_pin.toml"
CHAPTER_PATH: Final = "docs/spec/09-agents.md"
#: Hermes tagged its releases by date (``v2026.9.24``) until September 2026 and by version since
#: then (``v0.22.5``, D-HERMES-COMPAT-1): every version tag is newer than every date tag.
FIRST_CALENDAR_YEAR: Final = 2000

_SHA: Final = re.compile(r"[0-9a-f]{40}")
_RELEASE: Final = re.compile(r"v[0-9]+(\.[0-9]+)*")
_COMMIT_LINE: Final = re.compile(r'^commit = "[0-9a-f]{40}"$', re.MULTILINE)
_DAY_LINE: Final = re.compile(r"^recorded_on = \d{4}-\d{2}-\d{2}$", re.MULTILINE)
_TAG_LINE: Final = re.compile(r'^tag = "[^"\n]*"$', re.MULTILINE)
_SENTENCE: Final = re.compile(
    r"^Current pin: upstream release `v[0-9.]+` \(commit `[0-9a-f]{12}`\), recorded on "
    r"\d{4}-\d{2}-\d{2} " + re.escape(f"({FOLLOW_RELEASE}).") + "$",
    re.MULTILINE,
)


class FollowReleaseError(RuntimeError):
    """Upstream gave no release, or a file is not in the form this module rewrites."""


@dataclass(frozen=True)
class Release:
    """One upstream release: its tag and the commit the tag points to."""

    tag: str
    commit: str


@dataclass(frozen=True)
class Decision:
    """Whether the workflow proposes ``newest``, and why (for the job log)."""

    propose: bool
    reason: str


def release_rank(tag: str) -> tuple[int, tuple[int, ...]] | None:
    """The order of a release tag (date tags before version tags); ``None`` for any other tag."""
    if not _RELEASE.fullmatch(tag):
        return None
    version = tuple(int(n) for n in tag[1:].split("."))
    return (0 if version[0] >= FIRST_CALENDAR_YEAR else 1, version)


def newest_in(ls_remote: str) -> Release:
    """The newest release in the output of ``git ls-remote --tags``; fails closed without one.

    The commit an annotated tag points to (its ``^{}`` line) wins over the tag object.
    """
    commits: dict[str, str] = {}
    for line in ls_remote.splitlines():
        commit, _, ref = line.strip().partition("\t")
        if not ref.startswith("refs/tags/"):
            continue
        tag = ref.removeprefix("refs/tags/")
        if tag.endswith("^{}"):
            commits[tag[:-3]] = commit
        else:
            commits.setdefault(tag, commit)
    ranked = [(rank, tag) for tag in commits if (rank := release_rank(tag)) is not None]
    if not ranked:
        raise FollowReleaseError("no release tag upstream")
    _, tag = max(ranked)
    if not _SHA.fullmatch(commits[tag]):
        raise FollowReleaseError(f"release {tag} names no full commit: {commits[tag]!r}")
    return Release(tag, commits[tag])


def current_pin_sentence(tag: str, commit: str, day: datetime.date) -> str:
    """The sentence of 09 17.10 that names the current pin (one line of its own)."""
    return (
        f"Current pin: upstream release `{tag}` (commit `{commit[:12]}`), recorded on "
        f"{day.isoformat()} ({FOLLOW_RELEASE})."
    )


def _replace_once(pattern: re.Pattern[str], text: str, new: str, what: str) -> str:
    found = pattern.findall(text)
    if len(found) != 1:
        raise FollowReleaseError(f"expected exactly one {what}, found {len(found)}")
    return pattern.sub(lambda _m: new, text)


def _check(release: Release) -> None:
    if release_rank(release.tag) is None:
        raise FollowReleaseError(f"not a release tag: {release.tag!r}")
    if not _SHA.fullmatch(release.commit):
        raise FollowReleaseError(f"not a full commit SHA: {release.commit!r}")


def bump_pin_text(text: str, release: Release, day: datetime.date) -> str:
    """The pin file naming ``release`` (``tag`` and ``commit``) and ``recorded_on = day``."""
    _check(release)
    tag_line = f'tag = "{release.tag}"'
    commit_line = f'commit = "{release.commit}"'
    if _TAG_LINE.search(text):
        text = _replace_once(_TAG_LINE, text, tag_line, "tag line")
        text = _replace_once(_COMMIT_LINE, text, commit_line, "commit line")
    else:  # a pin of the main era: the tag line goes right before the commit line
        text = _replace_once(_COMMIT_LINE, text, tag_line + "\n" + commit_line, "commit line")
    return _replace_once(_DAY_LINE, text, f"recorded_on = {day.isoformat()}", "recorded_on line")


def bump_chapter_text(text: str, release: Release, day: datetime.date) -> str:
    """Chapter 09 with the "Current pin" sentence of 17.10 naming ``release`` and ``day``."""
    _check(release)
    head, sep, rest = text.partition("### 17.10 ")
    if not sep:
        raise FollowReleaseError("chapter 09 has no section 17.10")
    section, sep_end, tail = rest.partition("\n## ")
    sentence = current_pin_sentence(release.tag, release.commit, day)
    section = _replace_once(_SENTENCE, section, sentence, "'Current pin' sentence in 17.10")
    return head + sep + section + sep_end + tail


def _git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        env={"GIT_TERMINAL_PROMPT": "0", **_path_env()},
    )


def _path_env() -> dict[str, str]:
    keep = ("PATH", "HOME", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "SSL_CERT_FILE")
    return {k: v for k, v in os.environ.items() if k in keep}


def newest_release(repository: str) -> Release:
    """The newest release tag of ``repository`` and its commit; fails closed on anything else."""
    done = _git("ls-remote", "--tags", "--", repository)
    if done.returncode != 0:
        raise FollowReleaseError(f"git ls-remote failed: {done.stderr.strip()}")
    return newest_in(done.stdout)


def decide(
    *, newest: Release, pinned: Release, proposal: Release | None, proposal_authors: list[str]
) -> Decision:
    """Propose ``newest`` only when it is newer than the pin and the open proposal is the bot's.

    A release that does not rank above the pinned one never moves the pin (no step back); a newer
    tag on the pinned commit does move it, so the pin always names the newest tag.
    """
    newer = (release_rank(newest.tag) or (0, ())) > (release_rank(pinned.tag) or (0, ()))
    if newest == pinned or not newer:
        return Decision(False, f"main already pins the newest upstream release {pinned.tag}")
    if any(author != BOT_EMAIL for author in proposal_authors):
        return Decision(False, f"a maintainer works on the open proposal ({BRANCH}); left as is")
    if proposal == newest:
        return Decision(False, f"the open proposal already names {newest.tag}")
    return Decision(True, f"propose upstream release {newest.tag} ({newest.commit[:12]})")


def _field(text: str, name: str, pattern: str) -> str:
    match = re.search(rf'^{name} = "({pattern})"$', text, re.MULTILINE)
    if match is None:
        raise FollowReleaseError(f"the pin file has no {name} line")
    return match.group(1)


def _pinned(text: str) -> Release:
    """The pinned release; a pin without a tag (of the main era) ranks below every release."""
    commit = _field(text, "commit", "[0-9a-f]{40}")
    tag = re.search(r'^tag = "([^"\n]*)"$', text, re.MULTILINE)
    return Release(tag.group(1) if tag else "", commit)


def _proposal(root: Path, ref: str | None) -> tuple[Release | None, list[str]]:
    """Pinned release and commit authors (beyond HEAD) of the open proposal ``ref``, if any."""
    if not ref or _git("rev-parse", "--verify", "-q", f"{ref}^{{commit}}", cwd=root).returncode:
        return None, []
    shown = _git("show", f"{ref}:{PIN_PATH}", cwd=root)
    pinned = _pinned(shown.stdout) if shown.returncode == 0 else None
    log = _git("log", "--format=%ae%n%ce", f"HEAD..{ref}", cwd=root)
    if log.returncode != 0:
        raise FollowReleaseError(f"git log of {ref} failed: {log.stderr.strip()}")
    return pinned, sorted({a for a in log.stdout.splitlines() if a})


def main(argv: list[str] | None = None) -> int:
    """Command line entry point (see the module docstring)."""
    parser = argparse.ArgumentParser(description="Follow the newest upstream release of Hermes.")
    sub = parser.add_subparsers(dest="command", required=True)
    bump = sub.add_parser("bump")
    bump.add_argument("--root", type=Path, default=Path())
    bump.add_argument("--proposal", help="git ref of the open proposal branch, if fetched")
    bump.add_argument("--tag", help="use this release tag instead of git ls-remote (with --commit)")
    bump.add_argument("--commit", help="the commit of --tag")
    bump.add_argument("--today", type=datetime.date.fromisoformat)
    bump.add_argument("--github-output", type=Path)
    args = parser.parse_args(argv)
    if (args.tag is None) != (args.commit is None):
        parser.error("--tag and --commit go together")
    root: Path = args.root
    pin_file, chapter_file = root / PIN_PATH, root / CHAPTER_PATH
    try:
        pin_text = pin_file.read_text(encoding="utf-8")
        if args.tag:
            newest = Release(args.tag, args.commit)
            _check(newest)
        else:
            newest = newest_release(_field(pin_text, "repository", '[^"]+'))
        proposal, authors = _proposal(root, args.proposal)
        decision = decide(
            newest=newest, pinned=_pinned(pin_text), proposal=proposal, proposal_authors=authors
        )
        if decision.propose:
            day = args.today or datetime.datetime.now(datetime.UTC).date()
            new_pin = bump_pin_text(pin_text, newest, day)
            new_chapter = bump_chapter_text(chapter_file.read_text(encoding="utf-8"), newest, day)
            pin_file.write_text(new_pin, encoding="utf-8")
            chapter_file.write_text(new_chapter, encoding="utf-8")
    except (FollowReleaseError, OSError) as exc:
        print(f"follow_release: {exc}", file=sys.stderr)
        return 1
    print(decision.reason)
    lines = [f"propose={str(decision.propose).lower()}", f"reason={decision.reason}"]
    if decision.propose:
        lines += [f"tag={newest.tag}", f"commit={newest.commit}", f"short={newest.commit[:12]}"]
    if args.github_output:
        with args.github_output.open("a", encoding="utf-8") as out:
            out.write("".join(line + "\n" for line in lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
