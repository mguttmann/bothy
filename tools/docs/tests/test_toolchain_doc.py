# SPDX-License-Identifier: Apache-2.0
"""Version guard: docs/quality/toolchain.md names exactly the pinned versions.

Sources of pins: the Python and Node locks, tools/bin/tools.lock.json, the Makefile, the
SonarQube compose file, the pre-commit configuration, the workflows, the `tool` directives of
the Go modules under services/ and the code generators in the locks of the SDKs under sdk/.
The generator row of docs/spec/06-api.md 14 names the same versions.
"""

from __future__ import annotations

import datetime
import json
import re
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
DOC = REPO / "docs" / "quality" / "toolchain.md"
_ROW = re.compile(r"^\| `(?P<name>[^`]+)` \| `(?P<version>[^`]+)` \|", re.MULTILINE)
_USES = re.compile(r"uses: (?P<name>[\w.-]+/[\w.-]+)(?:/[\w./-]+)?@[0-9a-f]{40} # (?P<version>\S+)")


def doc_versions(section: str) -> dict[str, str]:
    text = DOC.read_text(encoding="utf-8")
    part = text.split(f"## {section}", 1)[1].split("\n## ", 1)[0]
    return {m.group("name"): m.group("version") for m in _ROW.finditer(part)}


_GO_TOOL = re.compile(r"^\s*(?:tool\s+)?(?P<path>[\w.\-]+(?:/[\w.\-]+)+)\s*$")
_GO_REQUIRE = re.compile(
    r"^\s*(?:require\s+)?(?P<module>[\w.\-]+(?:/[\w.\-]+)+)\s+(?P<version>v\S+)"
)


def go_tools() -> dict[str, str]:
    """Go tools pinned by `tool` directives of the Go modules under services/.

    The name is the last element of the tool's package path, the version that of the longest
    required module that contains the package (go.mod is the pin, `go tool` runs it).
    """
    tools: dict[str, str] = {}
    for mod in sorted((REPO / "services").glob("*/go.mod")):
        lines = mod.read_text(encoding="utf-8").splitlines()
        block = ""
        paths: list[str] = []
        modules: dict[str, str] = {}
        for line in lines:
            text = line.split("//", 1)[0].rstrip()
            if text.strip() in ("tool (", "require ("):
                block = text.split()[0]
                continue
            if text.strip() == ")":
                block = ""
                continue
            is_tool = text.startswith("tool ") or block == "tool"
            is_require = text.startswith("require ") or block == "require"
            if is_tool and (m := _GO_TOOL.match(text)):
                paths.append(m.group("path"))
            elif is_require and (m := _GO_REQUIRE.match(text)):
                modules[m.group("module")] = m.group("version")
        for path in paths:
            owners = [m for m in modules if path == m or path.startswith(m + "/")]
            assert owners, f"{mod}: tool {path} has no required module"
            tools[path.rsplit("/", 1)[-1]] = modules[max(owners, key=len)]
    return tools


def test_go_tools_are_read_from_go_mod() -> None:
    assert go_tools().get("oapi-codegen") == "v2.8.0"


# Code generators pinned inside the SDK components (docs/DECISIONS.md M2-23/2): name to the
# lock that pins it. Only the generators are read from these locks; the other dev tools of the
# SDKs share their versions with tools/ (M2-23/10).
# Generators of the SDKs: their cores and, with typedoc, the TypeScript API reference of
# `make docs` and the doc gate of `npm run lint` (docs/decisions.d/M2-30.md D-M2-30-12).
SDK_GENERATORS = {
    "openapi-python-client": "sdk/python/uv.lock",
    "openapi-typescript": "sdk/typescript/package-lock.json",
    "typedoc": "sdk/typescript/package-lock.json",
}
SDK_RUNTIME = {"openapi-fetch": "sdk/typescript/package-lock.json"}


def sdk_pins() -> dict[str, str]:
    """Locked versions of the SDK code generators and of the TypeScript runtime client."""
    pins: dict[str, str] = {}
    for name, lock in {**SDK_GENERATORS, **SDK_RUNTIME}.items():
        path = REPO / lock
        if lock.endswith("uv.lock"):
            packages = tomllib.loads(path.read_text())["package"]
            [version] = [p["version"] for p in packages if p["name"].lower() == name]
        else:
            version = json.loads(path.read_text())["packages"][f"node_modules/{name}"]["version"]
        pins[name] = version
    return pins


def test_sdk_generators_are_pinned_exactly_in_the_manifests() -> None:
    pins = sdk_pins()
    project = tomllib.loads((REPO / "sdk" / "python" / "pyproject.toml").read_text())
    assert (
        f"openapi-python-client=={pins['openapi-python-client']}"
        in project["dependency-groups"]["dev"]
    )
    package = json.loads((REPO / "sdk" / "typescript" / "package.json").read_text())
    assert package["devDependencies"]["openapi-typescript"] == pins["openapi-typescript"]
    assert package["devDependencies"]["typedoc"] == pins["typedoc"]


def test_node_tool_overrides_are_the_versions_the_lock_resolves() -> None:
    # OSV-Scanner reads the lock and never the `overrides` entry, so an override that moves
    # without its lock entry fixes nothing. `npm ci` refuses that mismatch at bootstrap; this
    # holds it in the test run too, for every copy of the package the lock holds.
    node = REPO / "tools" / "node"
    overrides = json.loads((node / "package.json").read_text())["overrides"]
    packages = json.loads((node / "package-lock.json").read_text())["packages"]
    for name, version in overrides.items():
        locked = {
            meta["version"]
            for path, meta in packages.items()
            if path.rpartition("node_modules/")[2] == name
        }
        assert locked == {version}, f"{name}: overridden to {version}, the lock has {locked}"


def test_codegen_table_of_chapter_06_names_the_pins() -> None:
    text = (REPO / "docs" / "spec" / "06-api.md").read_text(encoding="utf-8")
    part = text.split("## 14. Code generation", 1)[1].split("\n## ", 1)[0]
    rows = {
        r.split("|")[1].strip(): r.split("|")[2] for r in part.splitlines() if r.startswith("| ")
    }
    pins = sdk_pins()
    typescript = rows["TypeScript SDK"]
    python = rows["Python SDK and Hermes adapter"]
    assert re.findall(r"openapi-typescript ([0-9][0-9A-Za-z.+-]*[0-9])", typescript) == [
        pins["openapi-typescript"]
    ]
    assert re.findall(r"openapi-fetch ([0-9][0-9A-Za-z.+-]*[0-9])", typescript) == [
        pins["openapi-fetch"]
    ]
    assert re.findall(r"openapi-python-client ([0-9][0-9A-Za-z.+-]*[0-9])", python) == [
        pins["openapi-python-client"]
    ]


_UV_STEP = re.compile(
    r"uses: astral-sh/setup-uv@[0-9a-f]{40}[^\n]*\n\s+with:\n\s+version: \"(?P<version>[^\"]+)\""
)


def ci_uv_version() -> str:
    """The uv that CI installs: the `version` input of every `astral-sh/setup-uv` step.

    tools/ci/tests/test_ci_toolchains.py holds that every step names it; a developer's host
    brings its own uv.
    """
    found = set()
    for wf in (REPO / ".github" / "workflows").glob("*.yml"):
        found |= {m.group("version") for m in _UV_STEP.finditer(wf.read_text())}
    assert len(found) == 1, f"one uv version in the workflows, found {sorted(found)}"
    return next(iter(found))


def pinned_tools() -> dict[str, str]:
    pins: dict[str, str] = dict(go_tools())
    lock = tomllib.loads((REPO / "tools" / "uv.lock").read_text())
    for pkg in lock["package"]:
        pins[pkg["name"].lower()] = pkg["version"]
    # Semgrep has a locked project of its own (Python 3.12, #755); only its own pin is listed.
    semgrep = tomllib.loads((REPO / "tools" / "semgrep" / "uv.lock").read_text())
    pins.update(
        {pkg["name"]: pkg["version"] for pkg in semgrep["package"] if pkg["name"] == "semgrep"}
    )
    npm = json.loads((REPO / "tools" / "node" / "package-lock.json").read_text())
    for path, meta in npm["packages"].items():
        if path.startswith("node_modules/") and path.count("node_modules/") == 1:
            pins[path.removeprefix("node_modules/")] = meta["version"]
    binaries = json.loads((REPO / "tools" / "bin" / "tools.lock.json").read_text())
    for name, tool in binaries["tools"].items():
        pins[name] = tool["version"]
    makefile = (REPO / "Makefile").read_text()
    for var, name in [
        ("GOVULNCHECK_VERSION", "govulncheck"),
        ("GO_LICENSES_VERSION", "go-licenses"),
    ]:
        m = re.search(rf"^{var} := (\S+)$", makefile, re.MULTILINE)
        assert m, var
        pins[name] = m.group(1)
    compose = (REPO / "tools" / "sonarqube" / "compose.yaml").read_text()
    for image in ("sonarqube", "postgres"):
        m = re.search(rf"image: {image}:([^@\s]+)@sha256:[0-9a-f]{{64}}", compose)
        assert m, image
        pins[image] = m.group(1)
    hooks = (REPO / ".pre-commit-config.yaml").read_text()
    m = re.search(r"pre-commit-hooks\n\s+rev: [0-9a-f]{40}  # frozen: (\S+)", hooks)
    assert m, "pre-commit-hooks"
    pins["pre-commit-hooks"] = m.group(1)
    trial = (REPO / "tools" / "ci" / "release_trial.py").read_text()
    m = re.search(r'"registry:([^@"]+)@sha256:[0-9a-f]{64}"', trial)
    assert m, "registry image of the trial release"
    pins["registry"] = m.group(1)
    scancode = (REPO / "tools" / "scancode" / "Dockerfile").read_text()
    m = re.search(r"^ARG SCANCODE_VERSION=(\S+)$", scancode, re.MULTILINE)
    assert m, "ScanCode version"
    pins["scancode-toolkit"] = m.group(1)
    # Release downloads of the app and host builds, pinned with their SHA-256 (#1599).
    for path, var, name in [
        ("apple.py", "SPARKLE_VERSION", "sparkle"),
        ("android.py", "BUNDLETOOL_VERSION", "bundletool"),
    ]:
        source = (REPO / "tools" / "distribution" / path).read_text()
        m = re.search(rf'^{var} = "([^"]+)"$', source, re.MULTILINE)
        assert m, var
        pins[name] = m.group(1)
    pins["uv"] = ci_uv_version()
    pins.update({k: v for k, v in sdk_pins().items() if k in SDK_GENERATORS})
    return pins


def pinned_actions() -> dict[str, str]:
    found: dict[str, set[str]] = {}
    # The workflows and the local composite actions they use (.github/actions, V3-82).
    sources = [
        *(REPO / ".github" / "workflows").glob("*.yml"),
        *(REPO / ".github" / "actions").glob("*/action.yml"),
    ]
    for wf in sources:
        for m in _USES.finditer(wf.read_text()):
            found.setdefault(m.group("name"), set()).add(m.group("version"))
    inconsistent = {k: v for k, v in found.items() if len(v) > 1}
    assert not inconsistent, f"one action, several versions: {inconsistent}"
    return {k: next(iter(v)) for k, v in found.items()}


@pytest.mark.parametrize("name", sorted(doc_versions("Gate tools")))
def test_tool_version_matches_pin(name: str) -> None:
    pins = pinned_tools()
    assert name in pins, f"{name} is documented but not pinned anywhere"
    assert doc_versions("Gate tools")[name] == pins[name]


def test_every_pinned_gate_tool_is_documented() -> None:
    documented = set(doc_versions("Gate tools"))
    binaries = json.loads((REPO / "tools" / "bin" / "tools.lock.json").read_text())["tools"]
    node = json.loads((REPO / "tools" / "node" / "package.json").read_text())
    # A transitive package pinned through `overrides` is a tool decision of its own.
    npm = set(node["devDependencies"]) | set(node.get("overrides", {}))
    project = tomllib.loads((REPO / "tools" / "pyproject.toml").read_text())
    direct = [re.split(r"[=<>]", d)[0].lower() for d in project["project"]["dependencies"]]
    direct += [re.split(r"[=<>]", d)[0].lower() for d in project["dependency-groups"]["dev"]]
    expected = set(binaries) | set(npm) | {d for d in direct if not d.startswith("types-")}
    expected |= set(go_tools())
    expected |= set(SDK_GENERATORS)
    assert expected - documented == set()


def test_actions_table_matches_workflows() -> None:
    assert doc_versions("GitHub Actions") == pinned_actions()


_REVIEW = re.compile(r"Next review:\s+`(\d{4}-\d{2}-\d{2})`")


def test_every_review_date_of_the_page_lies_ahead() -> None:
    """The pin review and the Trivy and WiX holds have a date that has not passed (#757).

    The test fails on the day after a review date, like an expired OSV exception: the review
    raises the pins or confirms the hold and sets the next date.
    """
    text = DOC.read_text(encoding="utf-8")
    sections = {
        section: _REVIEW.findall(text.split(f"## {section}", 1)[1].split("\n## ", 1)[0])
        for section in ("Updates", "Trivy: keep the version", "WiX: keep the version")
    }
    assert all(len(dates) == 1 for dates in sections.values()), sections
    today = datetime.date.today()
    passed = {s: d[0] for s, d in sections.items() if datetime.date.fromisoformat(d[0]) < today}
    assert passed == {}, f"review dates passed in docs/quality/toolchain.md: {passed}"
