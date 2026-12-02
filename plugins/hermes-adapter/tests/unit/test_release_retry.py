# SPDX-License-Identifier: Apache-2.0
"""The provisioning runs again after a broken GitHub release download, and only then."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
import release_retry
from hermes_harness.provision import ProvisionError

# The error of runs 46534400873 and 46633635857 (RED-RUNS-2026-12-01/8), as provision raised it.
BROKEN = (
    "uv sync failed (2): Creating virtual environment at: /tmp/h1/i/venv | error: Failed to "
    "generate package metadata for `kittentts==0.8.1 @ direct+https://github.com/KittenML/"
    "KittenTTS/releases/download/0.8.1/kittentts-0.8.1-py3-none-any.whl` |   cause: Failed to "
    "read from zip file |   cause: Encountered an unexpected header (actual: 0x783f3c0a, "
    "expected: 0x4034b50)."
)


@pytest.fixture
def pauses(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    slept: list[float] = []
    monkeypatch.setattr(release_retry, "_sleep", slept.append)
    return slept


class _Roots:
    """make_root of the callers: fresh directories with a read-only checkout once used."""

    def __init__(self, tmp: Path) -> None:
        self.tmp = tmp
        self.made: list[Path] = []

    def __call__(self) -> Path:
        root = self.tmp / f"root{len(self.made)}"
        root.mkdir()
        self.made.append(root)
        return root


def _attempt(errors: list[str]) -> Callable[[Path], str]:
    """An attempt that leaves a read-only checkout and raises the next error, then succeeds."""

    def attempt(root: Path) -> str:
        checkout = root / "i" / "checkout"
        checkout.mkdir(parents=True)
        (checkout / "f").write_text("x", encoding="utf-8")
        (checkout / "f").chmod(0o444)
        checkout.chmod(0o555)
        if errors:
            raise ProvisionError(errors.pop(0))
        return f"installed in {root.name}"

    return attempt


def test_a_broken_release_download_provisions_again_in_a_fresh_root(
    tmp_path: Path, pauses: list[float], capsys: pytest.CaptureFixture[str]
) -> None:
    roots = _Roots(tmp_path)
    first = roots()
    result, root = release_retry.with_release_retry(_attempt([BROKEN]), first, roots)
    assert result == "installed in root1"
    assert root == roots.made[1]
    assert not first.exists()  # the failed root is gone, read-only checkout and all
    assert pauses == [release_retry.RELEASE_RETRY_PAUSES_S[0]]
    assert "a GitHub release asset came back broken" in capsys.readouterr().err


def test_the_attempts_are_bounded_and_leave_only_the_callers_root(
    tmp_path: Path, pauses: list[float]
) -> None:
    roots = _Roots(tmp_path)
    first = roots()
    with pytest.raises(ProvisionError, match="unexpected header"):
        release_retry.with_release_retry(_attempt([BROKEN] * 9), first, roots)
    assert pauses == list(release_retry.RELEASE_RETRY_PAUSES_S)
    assert [p for p in roots.made if p.exists()] == []


def test_another_failure_is_raised_at_once(tmp_path: Path, pauses: list[float]) -> None:
    roots = _Roots(tmp_path)
    first = roots()
    with pytest.raises(ProvisionError, match="No solution found"):
        release_retry.with_release_retry(
            _attempt(["uv sync failed (1): error: No solution found"]), first, roots
        )
    assert pauses == []
    assert roots.made == [first]


@pytest.mark.parametrize("error", [OSError("disk full"), KeyboardInterrupt()])
def test_any_other_error_after_a_retry_removes_the_fresh_root(
    tmp_path: Path, pauses: list[float], error: BaseException
) -> None:
    roots = _Roots(tmp_path)
    first = roots()
    attempts = _attempt([BROKEN])

    def attempt(root: Path) -> str:
        if root == first:
            return attempts(root)
        attempts(root)
        raise error

    with pytest.raises(type(error)):
        release_retry.with_release_retry(attempt, first, roots)
    assert pauses == [release_retry.RELEASE_RETRY_PAUSES_S[0]]
    assert [p for p in roots.made if p.exists()] == []


def test_another_error_in_the_callers_root_leaves_it_to_the_caller(
    tmp_path: Path, pauses: list[float]
) -> None:
    roots = _Roots(tmp_path)
    first = roots()

    def attempt(root: Path) -> str:
        raise OSError("disk full")

    with pytest.raises(OSError, match="disk full"):
        release_retry.with_release_retry(attempt, first, roots)
    assert first.exists()


@pytest.mark.parametrize(
    ("message", "broken"),
    [
        (BROKEN, True),
        ("https://github.com/o/r/releases/download/1/x.whl: HTTP status (618 jwt:expired)", True),
        ("https://github.com/o/r/releases/download/1/x.whl: 403 Forbidden", True),
        ("https://pypi.org/simple/x/: 403 Forbidden", False),
        ("https://github.com/o/r/releases/download/1/x.whl: No solution found", False),
    ],
)
def test_only_a_refused_or_broken_release_asset_counts(message: str, broken: bool) -> None:
    assert release_retry.broken_release_download(message) is broken
