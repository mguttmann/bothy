# SPDX-License-Identifier: Apache-2.0
"""A self-contained plugin directory: the install survives a new Hermes environment (09 17.2).

Hermes replaces the Python environment of a profile on many CLI commands; whatever the installer
put into one environment (a ``.pth`` file, ``attrs``) is gone in the next one. These tests hold
the plugin directory self-contained: it names where each package lives, copies what lay inside
the installing environment, loads the packages without the environment's help and names a
missing package in the gateway log; ``check`` reports it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from adapter_kit import MemoryBridge

from bothy_hermes_adapter.__main__ import copy_package, locate, place_file
from bothy_hermes_adapter.installer import (
    ADAPTER_LOADABLE,
    ADAPTER_NOT_LOADABLE,
    CHECK_PROBLEM,
    PACKAGES_FILE,
    SDK_DEPENDENCIES,
    InstallError,
    InstallRequest,
    PackageSource,
    check,
    install,
    loadable,
    locate_packages,
)

INSTANCE = UUID("0192f4a0-7b1c-7000-8000-000000000001")


def _request(token_file: Path = Path("/srv/hermes/token")) -> InstallRequest:
    return InstallRequest(
        server_url="https://example.com/api/v1",
        instance_id=INSTANCE,
        token_file=token_file,
        busy_input_mode="steer",
    )


def _token(tmp_path: Path) -> Path:
    token = tmp_path / "token"
    token.write_text("bothy_at_canary\n", encoding="utf-8")
    token.chmod(0o600)
    return token


def _fake_tree(root: Path, name: str) -> Path:
    directory = root / name
    directory.mkdir(parents=True)
    (directory / "__init__.py").write_text(f"NAME = {name!r}\n", encoding="utf-8")
    return directory


def test_locate_packages_copies_the_environment_and_the_added_packages(tmp_path: Path) -> None:
    environment = tmp_path / "env"
    sources = tmp_path / "checkout"
    found = {
        "bothy_hermes_adapter": _fake_tree(sources, "bothy_hermes_adapter"),
        "bothy_sdk": _fake_tree(environment / "site", "bothy_sdk"),
        "attr": _fake_tree(environment / "site", "attr"),
        "attrs": _fake_tree(tmp_path / "deps", "attrs"),
    }
    placed = {p.name: p for p in locate_packages(found.get, environment)}
    assert set(placed) == set(found)
    assert (placed["bothy_hermes_adapter"].copy, placed["bothy_hermes_adapter"].first) == (
        False,
        True,
    )
    assert (placed["bothy_sdk"].copy, placed["bothy_sdk"].first) == (True, True)
    assert (placed["attr"].copy, placed["attr"].first) == (True, False)
    # An added package is copied wherever it lay: its directory need not outlive the install.
    assert (placed["attrs"].copy, placed["attrs"].first) == (True, False)


def test_locate_packages_refuses_a_missing_package(tmp_path: Path) -> None:
    found = {"bothy_hermes_adapter": _fake_tree(tmp_path, "bothy_hermes_adapter")}
    with pytest.raises(InstallError, match="bothy_sdk"):
        locate_packages(found.get, tmp_path / "env")


def _installed(tmp_path: Path) -> tuple[MemoryBridge, Path]:
    """Install with the packages of this test process; the test environment is copied."""
    home = tmp_path / "home"
    bridge = MemoryBridge(home)
    packages = locate_packages(locate, Path(sys.prefix))
    install(bridge, _request(_token(tmp_path)), place_file, packages, copy_package)
    return bridge, home / "plugins" / "bothy"


def test_install_writes_a_self_contained_plugin_directory(tmp_path: Path) -> None:
    bridge, plugin = _installed(tmp_path)
    assert {p.name for p in plugin.iterdir()} >= {"plugin.yaml", "__init__.py", PACKAGES_FILE}
    manifest = json.loads((plugin / PACKAGES_FILE).read_text(encoding="utf-8"))
    assert set(manifest["first"]) == {"bothy_hermes_adapter", "bothy_sdk"}
    assert set(manifest["last"]) == {"attr", "attrs"}
    # attrs lies in this test's environment: copied, named relative to the plugin directory.
    assert manifest["last"]["attrs"] == "vendor/attrs"
    assert (plugin / "vendor" / "attrs" / "__init__.py").is_file()
    assert not list((plugin / "vendor").rglob("__pycache__"))
    # The source trees lie outside the environment: named by their absolute directory.
    assert Path(manifest["first"]["bothy_sdk"]).is_absolute()
    # A second install replaces the copy instead of failing on it.
    install(
        bridge,
        _request(),
        place_file,
        locate_packages(locate, Path(sys.prefix)),
        copy_package,
    )


_LOAD = """
import importlib.util, sys
from pathlib import Path
plugin = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location(
    "hermes_plugins.under_test", plugin / "__init__.py", submodule_search_locations=[str(plugin)])
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
calls = []
class Ctx:
    def register_platform(self, **kw): calls.append(kw["name"])
    def register_hook(self, name, cb): calls.append(name)
module.register(Ctx())
import attrs
print(calls[0])
print(Path(attrs.__file__).resolve().is_relative_to(plugin.resolve()))
print(importlib.util.find_spec("bothy_sdk").origin)
"""


def _load(plugin: Path) -> subprocess.CompletedProcess[str]:
    # -S: no site-packages and no .pth file of any environment; only the plugin directory.
    return subprocess.run(
        [sys.executable, "-S", "-c", _LOAD, str(plugin)],
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": "/usr/bin:/bin"},
    )


def test_plugin_loads_its_packages_without_the_environment(tmp_path: Path) -> None:
    _, plugin = _installed(tmp_path)
    done = _load(plugin)
    assert done.returncode == 0, done.stderr
    name, attrs_inside, sdk_origin = done.stdout.split()
    assert name == "bothy"
    assert attrs_inside == "True"
    sdk = json.loads((plugin / PACKAGES_FILE).read_text(encoding="utf-8"))["first"]["bothy_sdk"]
    assert Path(sdk_origin) == Path(sdk) / "__init__.py"


def test_plugin_names_a_missing_package_in_the_log(tmp_path: Path) -> None:
    _, plugin = _installed(tmp_path)
    shutil.rmtree(plugin / "vendor" / "attrs")
    done = _load(plugin)
    assert done.returncode != 0
    assert "ImportError" in done.stderr
    assert "attrs" in done.stderr
    assert "install" in done.stderr


def test_plugin_installed_without_a_package_list_names_the_fix(tmp_path: Path) -> None:
    _, plugin = _installed(tmp_path)
    (plugin / PACKAGES_FILE).unlink()
    done = _load(plugin)
    assert done.returncode != 0
    assert "install" in done.stderr


def _available(missing: set[str]) -> Any:
    return lambda name: name not in missing


def _versions(**over: str | None) -> Any:
    versions = {
        "cryptography": "50.0.1",
        "httpx": "0.28.1",
        "pyjwt": "2.13.0",
        "websockets": "15.0.1",
    }
    versions.update(over)
    return versions.get


def test_check_reports_a_loadable_and_a_missing_adapter(tmp_path: Path) -> None:
    bridge, plugin = _installed(tmp_path)
    lines = check(bridge, _available(set()), _versions())
    assert ADAPTER_LOADABLE in lines
    assert loadable(lines)
    shutil.rmtree(plugin / "vendor" / "attrs")
    lines = check(bridge, _available({"httpx"}), _versions(httpx=None))
    problem = next(line for line in lines if line.startswith(ADAPTER_NOT_LOADABLE))
    assert "attrs" in problem
    assert "httpx" in problem
    assert not loadable(lines)
    # No value in the output: no path of the profile or of a package.
    assert str(tmp_path) not in "\n".join(lines)


def test_check_reports_a_plugin_entry_that_is_gone(tmp_path: Path) -> None:
    bridge, plugin = _installed(tmp_path)
    shutil.rmtree(plugin)
    lines = check(bridge, _available(set()), _versions())
    assert not loadable(lines)
    assert any("plugin entry" in line for line in lines)


def test_check_reports_a_plugin_that_is_not_enabled(tmp_path: Path) -> None:
    bridge, _ = _installed(tmp_path)
    bridge.config["plugins"] = {"enabled": []}
    lines = check(bridge, _available(set()), _versions())
    assert not loadable(lines)
    assert any("not enabled" in line for line in lines)


def test_check_without_an_install_needs_no_plugin_directory(tmp_path: Path) -> None:
    lines = check(MemoryBridge(tmp_path), _available(set()), _versions())
    assert "platform: not installed" in lines
    assert loadable(lines)


def test_package_source_is_a_value() -> None:
    source = PackageSource("attrs", Path("/x/attrs"), copy=True, first=False)
    assert source == PackageSource("attrs", Path("/x/attrs"), copy=True, first=False)


def _leftovers(home: Path) -> list[str]:
    return sorted(p.name for p in (home / "plugins").iterdir() if p.name.startswith(".install-"))


def test_a_failed_copy_keeps_the_old_plugin_and_configuration(tmp_path: Path) -> None:
    # #1303: the packages were copied after config.yaml and over the running plugin's directory.
    bridge, plugin = _installed(tmp_path)
    before = json.dumps(bridge.config, sort_keys=True)
    entry = (plugin / "__init__.py").read_text(encoding="utf-8")

    def broken(source: Path, target: Path) -> None:
        raise OSError(28, "No space left on device")

    packages = locate_packages(locate, Path(sys.prefix))
    queue = InstallRequest(**{**_request().__dict__, "busy_input_mode": "queue"})
    with pytest.raises(OSError, match="No space"):
        install(bridge, queue, place_file, packages, broken)
    assert json.dumps(bridge.config, sort_keys=True) == before
    assert (plugin / "__init__.py").read_text(encoding="utf-8") == entry
    assert (plugin / "vendor" / "attrs" / "__init__.py").is_file()
    assert _leftovers(tmp_path / "home") == []


def test_a_failed_first_copy_enables_nothing(tmp_path: Path) -> None:
    bridge = MemoryBridge(tmp_path / "home")

    def broken(source: Path, target: Path) -> None:
        raise OSError(13, "Permission denied")

    with pytest.raises(OSError, match="Permission denied"):
        install(bridge, _request(), place_file, locate_packages(locate, Path(sys.prefix)), broken)
    assert bridge.config == {}
    assert not (tmp_path / "home" / "plugins" / "bothy").exists()
    assert _leftovers(tmp_path / "home") == []


def test_a_failed_configuration_write_puts_the_old_plugin_back(tmp_path: Path) -> None:
    bridge, plugin = _installed(tmp_path)
    marker = plugin / "vendor" / "attrs" / "marker"
    marker.write_text("old", encoding="utf-8")

    class Failing(MemoryBridge):
        def write_config(self, config: Any) -> None:
            raise OSError(30, "Read-only file system")

    failing = Failing(bridge.home, config=bridge.config)
    with pytest.raises(OSError, match="Read-only"):
        install(
            failing, _request(), place_file, locate_packages(locate, Path(sys.prefix)), copy_package
        )
    assert marker.read_text(encoding="utf-8") == "old"
    assert _leftovers(tmp_path / "home") == []


def test_a_reinstall_switches_the_whole_directory(tmp_path: Path) -> None:
    bridge, plugin = _installed(tmp_path)
    stale = plugin / "vendor" / "attrs" / "stale.py"
    stale.write_text("", encoding="utf-8")
    install(bridge, _request(), place_file, locate_packages(locate, Path(sys.prefix)), copy_package)
    assert not stale.exists()
    assert (plugin / "vendor" / "attrs" / "__init__.py").is_file()
    assert _leftovers(tmp_path / "home") == []


def test_the_plugin_manifest_carries_the_adapter_version(tmp_path: Path) -> None:
    from bothy_hermes_adapter import __version__

    _, plugin = _installed(tmp_path)
    assert f"version: {__version__}" in (plugin / "plugin.yaml").read_text(encoding="utf-8")


def test_main_reports_a_file_error_without_a_traceback_or_a_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from bothy_hermes_adapter import __main__ as cli

    def fail(*args: Any, **kwargs: Any) -> list[str]:
        raise PermissionError(13, "Permission denied", str(tmp_path / "secret"))

    monkeypatch.setattr(cli, "_Bridge", MemoryBridge)
    monkeypatch.setattr(cli, "check", fail)
    assert cli.main(["check", "--profile-home", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("failed: ")
    assert "Permission denied" in err
    assert str(tmp_path) not in err


def _problems(lines: list[str]) -> list[str]:
    return [line.removeprefix(f"{CHECK_PROBLEM}: ") for line in lines if line.startswith("problem")]


def test_check_reports_each_reason_connect_would_fail_on_its_own_line(tmp_path: Path) -> None:
    # #1304: check said "adapter: loadable" while connect refused the section or the token.
    bridge, _ = _installed(tmp_path)
    assert _problems(check(bridge, _available(set()), _versions())) == []
    extra = bridge.config["gateway"]["platforms"]["bothy"]["extra"]
    extra["hermes_adapter.server_url"] = "http://chat.example.com/api/v1"
    (tmp_path / "token").chmod(0o644)
    extra["hermes_adapter.dpop_key_file"] = str(tmp_path / "no-key.pem")
    bridge.config["thread_sessions_per_user"] = "true"
    lines = check(bridge, _available(set()), _versions(httpx="0.29.0"))
    problems = _problems(lines)
    assert problems == [
        "hermes_adapter.server_url: only https and wss are allowed off the loopback host",
        "hermes_adapter.token_file: readable or writable by group or others",
        "hermes_adapter.dpop_key_file: not readable, or open to group or others",
        "package httpx 0.29.0 is outside the SDK's range >=0.28.1,<0.29",
        "thread_sessions_per_user is on; the adapter needs one Hermes session per thread",
    ]
    assert ADAPTER_LOADABLE in lines
    assert not loadable(lines)
    assert str(tmp_path) not in "\n".join(lines)
    assert "chat.example.com" not in "\n".join(lines)


def test_check_reports_a_section_connect_refuses(tmp_path: Path) -> None:
    bridge, _ = _installed(tmp_path)
    bridge.config["gateway"]["platforms"]["bothy"]["extra"]["hermes_adapter.typo"] = "x"
    lines = check(bridge, _available(set()), _versions())
    assert _problems(lines) == ["hermes_adapter.typo: unknown configuration key"]
    assert not loadable(lines)


def test_check_reports_a_missing_token_file(tmp_path: Path) -> None:
    bridge, _ = _installed(tmp_path)
    (tmp_path / "token").unlink()
    assert _problems(check(bridge, _available(set()), _versions())) == [
        "hermes_adapter.token_file: file not readable"
    ]


def test_install_refuses_a_clear_text_url_off_the_loopback_host(tmp_path: Path) -> None:
    request = InstallRequest(**{**_request().__dict__, "server_url": "http://chat.example.com"})
    with pytest.raises(InstallError, match="only https and wss"):
        install(MemoryBridge(tmp_path), request, place_file, [], copy_package)
    loopback = InstallRequest(**{**_request().__dict__, "server_url": "http://127.0.0.1:8443"})
    install(MemoryBridge(tmp_path), loopback, place_file, [], copy_package)


def test_sdk_dependencies_equal_the_sdk_project() -> None:
    sdk = tomllib.loads(
        (Path(__file__).parents[4] / "sdk" / "python" / "pyproject.toml").read_text("utf-8")
    )
    ranges = {}
    for requirement in sdk["project"]["dependencies"]:
        name, spec = re.match(r"([A-Za-z0-9_.-]+)(.*)", requirement).groups()  # type: ignore[union-attr]
        ranges[name.lower()] = spec.strip()
    assert {k: ranges[k] for k in SDK_DEPENDENCIES} == SDK_DEPENDENCIES
    assert set(ranges) - set(SDK_DEPENDENCIES) == {"attrs"}


@pytest.mark.parametrize(
    ("value", "shown"),
    [(True, "yes"), ("true", "yes"), ("on", "yes"), (False, "no"), ("false", "no"), (None, "no")],
)
def test_summary_reads_the_platform_switch_as_hermes_does(
    tmp_path: Path, value: Any, shown: str
) -> None:
    # Backlog FIX-adapter-install-keeps-disabled: a quoted "true" showed "no".
    bridge, _ = _installed(tmp_path)
    section = bridge.config["gateway"]["platforms"]["bothy"]
    if value is None:
        del section["enabled"]
    else:
        section["enabled"] = value
    lines = check(bridge, _available(set()), _versions())
    assert any(line.startswith(f"platform enabled: {shown}") for line in lines)
