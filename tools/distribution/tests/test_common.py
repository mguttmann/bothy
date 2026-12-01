# SPDX-License-Identifier: Apache-2.0
"""Tests of tools/distribution/common.py: runner, waits, the local update host, branding."""

from __future__ import annotations

import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import appdist
import common
import pytest
import yaml
from fakes import FakeRun


def test_runner_runs_prints_and_hides_passwords(capsys: pytest.CaptureFixture[str]) -> None:
    run = common.Runner()
    done = run(
        [sys.executable, "-c", "import sys; print(sys.stdin.read().upper())", "pw-123"],
        stdin="key",
        capture=True,
        redact=["pw-123"],
    )
    assert done.stdout.strip() == "KEY"
    printed = capsys.readouterr().out
    assert "***" in printed
    assert "pw-123" not in printed


def test_runner_reports_failures(capsys: pytest.CaptureFixture[str]) -> None:
    run = common.Runner()
    code = [sys.executable, "-c", "import sys; print('out'); sys.exit(3)", "secret-x"]
    with pytest.raises(common.StepError, match=r"exited with 3: out") as err:
        run(code, capture=True, redact=["secret-x"])
    assert "secret-x" not in str(err.value)
    assert run(code, capture=True, check=False).returncode == 3
    with pytest.raises(common.StepError, match="is not installed"):
        run(["no-such-program-of-the-trial"])
    env = run(
        [sys.executable, "-c", "import os; print(os.environ['TRIAL_X'])"],
        env={"TRIAL_X": "y"},
        capture=True,
    )
    assert env.stdout.strip() == "y"


def test_wait_for_returns_or_gives_up() -> None:
    now = [0.0]
    states = iter([False, False, True])
    common.wait_for(
        "x",
        lambda: next(states),
        clock=lambda: now[0],
        sleep=lambda s: now.__setitem__(0, now[0] + s),
    )
    with pytest.raises(common.StepError, match="gave up waiting for the installer"):
        common.wait_for(
            "the installer",
            lambda: False,
            patience=3,
            clock=lambda: now[0],
            sleep=lambda s: now.__setitem__(0, now[0] + s),
        )


def test_serve_on_loopback(tmp_path: Path) -> None:
    (tmp_path / "beta.appinstaller").write_text("<AppInstaller/>", encoding="utf-8")
    with common.serve(tmp_path) as base:
        assert base.startswith("http://127.0.0.1:")
        assert base.endswith("/")
        # The test server on 127.0.0.1.
        with urllib.request.urlopen(base + "beta.appinstaller", timeout=30) as resp:  # noqa: S310
            assert resp.headers["Content-Type"] == "application/appinstaller"
            assert resp.read() == b"<AppInstaller/>"


def test_branding_for_takes_the_identity_from_the_distribution(tmp_path: Path) -> None:
    cfg: dict[str, Any] = {
        "bundle_id": "org.acme.chat",
        "android": {"package_name": "org.acme.chat", "update_url": "https://a.acme.test/p"},
    }
    out = common.branding_for(common.DEFAULT_BRANDING, cfg, tmp_path / "b.yaml", "android")
    doc = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert doc["bundle_id"] == "org.acme.chat"
    assert doc["application_id"] == "org.acme.chat"
    assert doc["app_name"] == "ExampleChat"
    with pytest.raises(common.StepError, match="branding file"):
        common.branding_for(tmp_path / "missing.yaml", cfg, tmp_path / "c.yaml", "android")
    bad = tmp_path / "bad.yaml"
    bad.write_text("- a\n", encoding="utf-8")
    with pytest.raises(common.StepError, match="no mapping"):
        common.branding_for(bad, cfg, tmp_path / "d.yaml", "android")


def test_branding_for_passes_the_crash_report_target(tmp_path: Path) -> None:
    # crash_reports.target of distribution.yaml reaches the build as crash_dsn (the define
    # CRASH_DSN of tool/branding_defines.dart); empty or absent sends none.
    cfg: dict[str, Any] = {
        "bundle_id": "org.acme.chat",
        "android": {"package_name": "org.acme.chat", "update_url": "https://a.acme.test/p"},
        "crash_reports": {"target": "https://key@crash.acme.test/1"},
    }
    out = common.branding_for(common.DEFAULT_BRANDING, cfg, tmp_path / "b.yaml", "android")
    assert yaml.safe_load(out.read_text(encoding="utf-8"))["crash_dsn"] == (
        "https://key@crash.acme.test/1"
    )
    cfg["crash_reports"]["target"] = ""
    out = common.branding_for(common.DEFAULT_BRANDING, cfg, tmp_path / "c.yaml", "android")
    assert "crash_dsn" not in yaml.safe_load(out.read_text(encoding="utf-8"))
    del cfg["crash_reports"]
    out = common.branding_for(common.DEFAULT_BRANDING, cfg, tmp_path / "d.yaml", "android")
    assert "crash_dsn" not in yaml.safe_load(out.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("platform", "want"),
    [
        ("ios", "https://testflight.apple.com/join/AbCdEf12"),
        ("android", "https://play.google.com/store/apps/details?id=org.acme.chat"),
        # The download page, not the directory of the archives (fn-distribution-release-8).
        ("macos", "https://www.acme.test/download/"),
        ("windows", "https://updates.acme.test/windows/stable.appinstaller"),
    ],
)
def test_branding_for_writes_the_update_path_of_the_platform(
    tmp_path: Path, platform: str, want: str
) -> None:
    # Brief M7-13 requirement 16: the app opens the path of its channel from the build.
    cfg: dict[str, Any] = {
        "bundle_id": "org.acme.chat",
        "ios": {"update_url": "https://testflight.apple.com/join/AbCdEf12"},
        "android": {
            "package_name": "org.acme.chat",
            "update_url": "https://play.google.com/store/apps/details?id=org.acme.chat",
        },
        "apple": {
            "download_page": "https://www.acme.test/download/",
            "sparkle": {"download_url": "https://updates.acme.test/macos/"},
        },
        "windows": {"update_url": "https://updates.acme.test/windows/"},
    }
    out = common.branding_for(common.DEFAULT_BRANDING, cfg, tmp_path / "b.yaml", platform)
    assert yaml.safe_load(out.read_text(encoding="utf-8"))["update_url"] == want
    # The trial's update host on 127.0.0.1 is plain http: the build gets no path then.
    cfg["windows"]["update_url"] = "http://127.0.0.1:4711/"
    out = common.branding_for(common.DEFAULT_BRANDING, cfg, tmp_path / "c.yaml", "windows")
    assert "update_url" not in yaml.safe_load(out.read_text(encoding="utf-8"))


def test_branded_tree_restores_the_branding_after_a_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(common, "CLIENT", tmp_path)
    (tmp_path / "a.yaml").write_text("a: 1\n", encoding="utf-8")
    (tmp_path / "b.yaml").write_text("b: 1\n", encoding="utf-8")
    run = FakeRun()
    with (
        pytest.raises(RuntimeError),
        common.branded_tree(run, tmp_path / "a.yaml", tmp_path / "b.yaml"),
    ):
        raise RuntimeError
    assert [c[-1] for c in run.calls] == ["b.yaml", "a.yaml"]


def test_a_failed_restore_does_not_hide_the_error_of_the_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#1601: the build's error is raised, the restore's error is a note on it."""
    monkeypatch.setattr(common, "CLIENT", tmp_path)
    (tmp_path / "a.yaml").write_text("a: 1\n", encoding="utf-8")
    (tmp_path / "b.yaml").write_text("b: 1\n", encoding="utf-8")

    def dart(args: list[str], _: dict[str, object]) -> subprocess.CompletedProcess[str] | None:
        failed = args[-1] == "a.yaml"
        return subprocess.CompletedProcess(args, 1 if failed else 0, "", "")

    run = FakeRun({"dart": dart})
    with (
        pytest.raises(RuntimeError, match="the build") as caught,
        common.branded_tree(run, tmp_path / "a.yaml", tmp_path / "b.yaml"),
    ):
        raise RuntimeError("the build")
    notes = caught.value.__notes__
    assert any("restoring the native branding files failed too" in n for n in notes)
    # Without an error of the build, a failed restore is the error.
    with (
        pytest.raises(common.StepError, match="exited with 1"),
        common.branded_tree(run, tmp_path / "a.yaml", tmp_path / "b.yaml"),
    ):
        pass


def test_the_dart_code_of_a_build_must_report_its_version(tmp_path: Path) -> None:
    code = tmp_path / "app.so"
    code.write_bytes(b"\x7fELF\x00\x0a1.2.3\x00client@\x00")
    common.check_dart_version([code], "1.2.3")
    # The version of the pubspec, a longer number that only contains the version, and a number
    # the version only starts or ends: none of them is the version.
    for other in (b"0.0.0", b"11.2.3", b"1.2.30", b"1.2.3.4", b"0.1.2.3", b"1x2x3"):
        code.write_bytes(b"\x7fELF\x00" + other + b"\x00")
        with pytest.raises(
            common.StepError,
            match=r"app\.so: the Dart code of the build does not report the version 1\.2\.3",
        ):
            common.check_dart_version([code], "1.2.3")
    with pytest.raises(common.StepError, match="no compiled Dart code at"):
        common.check_dart_version([tmp_path / "missing"], "1.2.3")


def test_the_trial_versions_grow_and_are_app_versions() -> None:
    old, new = (appdist.app_version(v) for v in common.TRIAL_VERSIONS)
    assert old.build < new.build


def test_branding_inputs_are_relative_to_the_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = tmp_path / "client"
    client.mkdir()
    (client / "branding.example.yaml").write_text("a: 1\n", encoding="utf-8")
    outside = tmp_path / "release.yaml"
    outside.write_text("b: 2\n", encoding="utf-8")
    monkeypatch.setattr(common, "CLIENT", client)
    run = FakeRun()
    with common.branded_tree(run, client / "branding.example.yaml", outside):
        pass
    assert [c[-1] for c in run.calls] == [
        "build/branding/input-release.yaml",
        "branding.example.yaml",
    ]
    assert (client / "build" / "branding" / "input-release.yaml").read_text("utf-8") == "b: 2\n"
    assert all(c[:3] == ["dart", "run", "tool/branding_defines.dart"] for c in run.calls)


def test_require_env_names_every_missing_secret() -> None:
    assert common.require_env(["A"], {"A": "1"}, "release-x") == {"A": "1"}
    with pytest.raises(
        common.StepError, match=r"needs the secrets A, B of the environment release-x"
    ):
        common.require_env(["A", "B"], {"A": ""}, "release-x")


def test_fail(capsys: pytest.CaptureFixture[str]) -> None:
    assert common.fail("broken") == 1
    assert capsys.readouterr().err == "error: broken\n"


def test_runner_stops_a_command_that_hangs() -> None:
    hang = [sys.executable, "-c", "import sys; sys.stdin.read(); import time; time.sleep(60)"]
    with pytest.raises(common.StepError, match="still ran after 1 seconds; stopped"):
        common.Runner()(hang, patience=1)


def test_an_optional_command_that_hangs_is_skipped() -> None:
    hang = [sys.executable, "-c", "import time; time.sleep(60)"]
    assert common.Runner()(hang, patience=1, optional=True, check=False).returncode == 124


@pytest.mark.parametrize(
    ("header", "status", "body", "content_range"),
    [
        ("bytes=2-5", 206, b"2345", "bytes 2-5/10"),
        ("bytes=7-", 206, b"789", "bytes 7-9/10"),
        ("bytes=-3", 206, b"789", "bytes 7-9/10"),
        ("bytes=8-99", 206, b"89", "bytes 8-9/10"),
        ("", 200, b"0123456789", None),
    ],
)
def test_serve_answers_byte_ranges(
    tmp_path: Path, header: str, status: int, body: bytes, content_range: str | None
) -> None:
    (tmp_path / "a.msix").write_bytes(b"0123456789")
    with common.serve(tmp_path) as base:
        request = urllib.request.Request(  # noqa: S310 - the test server on 127.0.0.1
            base + "a.msix", headers={"Range": header} if header else {}
        )
        with urllib.request.urlopen(request, timeout=30) as resp:  # noqa: S310  # nosec B310
            assert resp.status == status
            assert resp.read() == body
            assert resp.headers["Content-Range"] == content_range
            assert resp.headers["Accept-Ranges"] == "bytes"
            assert resp.headers["Content-Type"] == "application/msix"


def test_serve_refuses_a_range_past_the_end(tmp_path: Path) -> None:
    (tmp_path / "a.msix").write_bytes(b"0123456789")
    with common.serve(tmp_path) as base:
        # The test server on 127.0.0.1.
        request = urllib.request.Request(base + "a.msix", headers={"Range": "bytes=10-"})  # noqa: S310
        with pytest.raises(urllib.error.HTTPError, match="416") as err:
            urllib.request.urlopen(request, timeout=30)  # noqa: S310
        err.value.close()
