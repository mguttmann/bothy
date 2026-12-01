# SPDX-License-Identifier: Apache-2.0
"""Wiring of `make ops-check`: Makefile, Renovate and the image versions of the Compose stack.

Renovate itself cannot run offline. The regex managers of renovate.json are applied here with
Python's `re` (the patterns use only syntax both engines share, after renaming the named
groups), so a change of the files or the patterns that loses an image shows up in the tests.
"""

from __future__ import annotations

import functools
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
ENV_EXAMPLE = REPO / "infra" / "compose" / ".env.example"
COMPOSE = REPO / "infra" / "compose" / "compose.yaml"
# Overlays whose image defaults read a variable of .env.example (the nginx edge, M2-47).
OVERLAYS = [
    REPO / "infra" / "compose" / "compose.multi-node.yaml",
    REPO / "infra" / "compose" / "test" / "compose.terminal.yaml",
]
VALIDATORS = ["otelcol-contrib", "promtool", "amtool", "loki", "tempo"]
_COMMENT = re.compile(r"^# renovate: datasource=docker depName=(\S+)$")
_VERSION_LINE = re.compile(r"^(BOTHY_[A-Z0-9_]+_VERSION)=(\S*)$")
_IMAGE_DEFAULT = re.compile(r"image: (\S+):\$\{(BOTHY_[A-Z0-9_]+_VERSION):-([^}]+)\}")
# make must not inherit the flags of an outer `make test`.
_DROPPED = {"MAKEFLAGS", "MAKELEVEL", "MFLAGS"}


def make(*args: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k not in _DROPPED}
    return subprocess.run(
        ["make", *args], cwd=REPO, env=env, capture_output=True, text=True, check=False
    )


def renovate() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((REPO / "renovate.json").read_text(encoding="utf-8"))
    return data


def manager_for(path: str) -> dict[str, Any]:
    """The one custom regex manager whose file pattern matches `path`."""
    found = [
        m
        for m in renovate()["customManagers"]
        if any(re.search(p.strip("/"), path) for p in m["managerFilePatterns"])
    ]
    assert len(found) == 1, path
    return found[0]


def extract(manager: dict[str, Any], text: str) -> set[tuple[str, str, str]]:
    """(datasource, depName, currentValue) of every match, as the regex manager reads them."""
    deps = set()
    for pattern in manager["matchStrings"]:
        for match in re.finditer(pattern.replace("(?<", "(?P<"), text):
            groups = match.groupdict()
            datasource = groups.get("datasource") or manager.get("datasourceTemplate", "")
            deps.add((datasource, groups["depName"], groups["currentValue"]))
    return deps


def managers_for(path: str) -> list[dict[str, Any]]:
    """Every custom regex manager whose file pattern matches `path`."""
    return [
        m
        for m in renovate()["customManagers"]
        if any(re.search(p.strip("/"), path) for p in m["managerFilePatterns"])
    ]


def extract_all(path: str, text: str) -> set[tuple[str, str, str]]:
    """What all custom regex managers of `path` read from `text`."""
    deps: set[tuple[str, str, str]] = set()
    for manager in managers_for(path):
        deps |= extract(manager, text)
    return deps


def compose_images() -> dict[str, tuple[str, str]]:
    """Variable -> (image, default version) of every `${BOTHY_<X>_VERSION:-...}` image of
    compose.yaml and the overlays; one variable names the same image and default everywhere."""
    images: dict[str, tuple[str, str]] = {}
    for path in [COMPOSE, *OVERLAYS]:
        for image, var, default in _IMAGE_DEFAULT.findall(path.read_text(encoding="utf-8")):
            assert images.setdefault(var, (image, default)) == (image, default), (path, var)
    return images


# ---- Makefile -----------------------------------------------------------------------------


def test_ops_check_is_a_gate_after_api_lint() -> None:
    database = make("-pq", "gates").stdout  # -q: question mode, no recipe runs
    [line] = [x for x in database.splitlines() if x.startswith("gates:")]
    gates = line.split(":", 1)[1].split()
    assert "ops-check" in gates
    assert gates.index("ops-check") > gates.index("api-lint")
    [phony] = [x for x in database.splitlines() if x.startswith(".PHONY:")]
    assert "ops-check" in phony.split()


def test_ops_check_runs_the_tool() -> None:
    result = make("-n", "ops-check")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().endswith("python tools/opscheck/opscheck.py")
    assert "## Operations configuration valid with the pinned upstream tools" in (
        REPO / "Makefile"
    ).read_text(encoding="utf-8")


def test_bandit_scans_opscheck() -> None:
    lines = make("-n", "lint").stdout.splitlines()
    [bandit] = [x for x in lines if " bandit -q -c tools/pyproject.toml " in x]
    assert "tools/opscheck" in bandit.split()


# ---- .env.example and compose.yaml --------------------------------------------------------


def test_every_image_version_has_exactly_one_renovate_comment() -> None:
    """Each image variable has the comment directly above it, naming the image of compose.yaml.

    This covers the section "Images of the helper services" and every other image variable whose
    default compose.yaml reads (Tailscale), so both regex managers see the same images.
    """
    lines = ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()
    images = compose_images()
    start = next(
        i for i, x in enumerate(lines) if x.startswith("# --- Images of the helper services")
    )
    section = []
    for line in lines[start + 1 :]:
        if line.startswith("# ---"):
            break
        if match := _VERSION_LINE.match(line):
            section.append(match.group(1))
    assert len(section) == 8
    assert set(section) <= set(images)
    for index, line in enumerate(lines):
        match = _VERSION_LINE.match(line)
        if match is not None and match.group(1) in images:
            above = _COMMENT.match(lines[index - 1])
            assert above is not None, f"{match.group(1)}: no renovate comment directly above"
            assert above.group(1) == images[match.group(1)][0]
    comments = [i for i, x in enumerate(lines) if _COMMENT.match(x)]
    below = [_VERSION_LINE.match(lines[i + 1]) for i in comments]
    assert all(m is not None and m.group(1) in images for m in below)
    assert len(comments) == len(images)


def test_env_example_and_compose_defaults_agree() -> None:
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    env = dict(m.groups() for x in text.splitlines() if (m := _VERSION_LINE.match(x)))
    for variable, (_, default) in compose_images().items():
        assert env.get(variable) == default, variable


# ---- renovate.json ------------------------------------------------------------------------


def test_regex_managers_extract_the_same_images_from_both_files() -> None:
    env_text = ENV_EXAMPLE.read_text(encoding="utf-8")
    compose_text = COMPOSE.read_text(encoding="utf-8")
    env_deps = extract(manager_for("infra/compose/.env.example"), env_text)
    compose_deps = extract(manager_for("infra/compose/compose.yaml"), compose_text)
    for overlay in OVERLAYS:
        path = overlay.relative_to(REPO).as_posix()
        compose_deps |= {
            dep
            for dep in extract_all(path, overlay.read_text(encoding="utf-8"))
            if dep[1] == "nginx/nginx-unprivileged"
        }
    expected = {("docker", image, version) for image, version in compose_images().values()}
    assert env_deps == expected
    assert compose_deps == expected
    assert ("docker", "nginx/nginx-unprivileged", "1.30.8-alpine") in expected
    assert ("docker", "otel/opentelemetry-collector-contrib", "0.166.0") in expected


def test_seaweedfs_test_image_follows_the_compose_version() -> None:
    """The image constant of the S3 driver tests is found by its own manager, carries the version
    of the Compose service seaweedfs and joins the group Compose-Images (M3-02/13)."""
    path = "services/server/internal/files/adapters/s3/seaweed_test.go"
    deps = extract(manager_for(path), (REPO / path).read_text(encoding="utf-8"))
    image, version = compose_images()["BOTHY_SEAWEEDFS_VERSION"]
    assert deps == {("docker", image, version)}
    groups = [
        r.get("groupName") for r in renovate()["packageRules"] if r.get("matchFileNames") == [path]
    ]
    assert groups == ["Compose-Images"]


def test_compose_images_are_one_group_with_the_validator_note() -> None:
    rules = [
        r
        for r in renovate()["packageRules"]
        if set(r.get("matchFileNames", []))
        == {
            "infra/compose/.env.example",
            "infra/compose/compose.yaml",
            *(o.relative_to(REPO).as_posix() for o in OVERLAYS),
        }
    ]
    assert len(rules) == 1
    [rule] = rules
    assert rule["groupName"] == "Compose-Images"
    notes = " ".join(rule["prBodyNotes"])
    assert "make tools-lock" in notes
    for validator in VALIDATORS:
        assert validator in notes


def test_validator_pins_are_off_for_renovate() -> None:
    [rule] = [r for r in renovate()["packageRules"] if r.get("matchDepNames") == VALIDATORS]
    assert rule["enabled"] is False
    assert rule["matchFileNames"] == ["tools/bin/tools.lock.json"]
    assert "make tools-lock" in rule["description"]


@pytest.mark.parametrize("tool", ["sloth", "tofu"])
def test_other_validators_stay_with_the_release_binaries(tool: str) -> None:
    disabled = [r for r in renovate()["packageRules"] if r.get("enabled") is False]
    assert all(tool not in r.get("matchDepNames", []) for r in disabled)
    lock = (REPO / "tools" / "bin" / "tools.lock.json").read_text(encoding="utf-8")
    version = json.loads(lock)["tools"][tool]["version"]
    deps = extract(manager_for("tools/bin/tools.lock.json"), lock)
    assert ("github-releases", tool, version) in deps


def test_renovate_description_names_the_tag_based_compose_images() -> None:
    """The file summary must not promise digest pins the Compose-Images rule turns off."""
    description = renovate()["description"]
    assert "Compose-Images" in description
    assert "version tags" in description


def test_release_downloads_of_the_distribution_steps_have_a_manager() -> None:
    """Sparkle, bundletool and WiX are found by one manager with their pinned versions (#1599)."""
    pins = {
        "tools/distribution/apple.py": ("github-releases", "sparkle-project/Sparkle", "SPARKLE"),
        "tools/distribution/android.py": ("github-releases", "google/bundletool", "BUNDLETOOL"),
        "tools/distribution/hostdist.py": ("nuget", "wix", "WIX"),
    }
    for path, (datasource, dep, prefix) in pins.items():
        text = (REPO / path).read_text(encoding="utf-8")
        version = re.search(rf'^{prefix}_VERSION = "([^"]+)"$', text, re.MULTILINE)
        assert version, path
        assert extract(manager_for(path), text) == {(datasource, dep, version.group(1))}
        assert re.search(rf'^{prefix}_SHA256 = "[0-9a-f]{{64}}"$', text, re.MULTILINE), path
    [hold] = [r for r in renovate()["packageRules"] if r.get("matchPackageNames") == ["wix"]]
    assert hold["allowedVersions"] == "<6"


# ---- every pin has an update path (ADR 0041, issue #639) -----------------------------------

# Renovate's own managers for Dockerfiles (FROM lines) and Compose files (image lines), with their
# default file patterns; renovate.json adds the demo overlay to the Compose manager.
_DOCKERFILE_FILES = [
    r"(^|/|\.)([Dd]ocker|[Cc]ontainer)file$",
    r"(^|/)([Dd]ocker|[Cc]ontainer)file[^/]*$",
]
_COMPOSE_FILES = [r"(^|/)(?:docker-)?compose[^/]*\.ya?ml$"]
_MARKER = re.compile(r"^[ \t]*((?:#|//) renovate: )", re.MULTILINE)
# Searched backwards from each "@sha256:" within its line, so long lines stay cheap.
_PIN = re.compile(r"[a-z0-9][a-z0-9./_-]*:[A-Za-z0-9._-]+@(sha256:[0-9a-f]{64})")
# Files whose digest pins no manager reads, with the reason.
_PINS_WITHOUT_MANAGER = {
    "docs/": "documentation quotes pins of the files below; it is not read by a build",
    "infra/compose/test/install/README.md": "documentation of INSTALL_TEST_IMAGE of the Makefile",
}


@functools.cache
def tracked_texts() -> dict[str, str]:
    """Path -> text of every tracked file that is UTF-8 text."""
    paths = (
        subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True)
        .stdout.decode()
        .split("\0")
    )
    texts = {}
    for path in filter(None, paths):
        file = REPO / path
        if file.is_symlink() or not file.is_file():
            continue
        try:
            texts[path] = file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
    return texts


def pins_of(text: str) -> list[re.Match[str]]:
    """The digest pins of text: each "@sha256:<64 hex>" with the image and tag before it."""
    pins = []
    for at in (m.start() for m in re.finditer("@sha256:", text)):
        line_start = text.rfind("\n", 0, at) + 1
        pins += [p for p in _PIN.finditer(text, line_start, at + 72) if p.start(1) == at + 1]
    return pins


def matches(path: str, text: str) -> list[re.Match[str]]:
    """Every match of the custom regex managers of `path` in `text`."""
    return [
        match
        for manager in managers_for(path)
        for pattern in manager["matchStrings"]
        for match in re.finditer(pattern.replace("(?<", "(?P<"), text)
    ]


def test_every_renovate_comment_is_read_by_a_manager() -> None:
    """A `# renovate:` or `// renovate:` comment starts a match of a custom manager of its file;
    a comment no manager reads is a promise of updates that never come."""
    found, dead = 0, []
    for path, text in tracked_texts().items():
        if " renovate: " not in text:
            continue
        markers = [m.start(1) for m in _MARKER.finditer(text)]
        if not markers:
            continue
        starts = {m.start() for m in matches(path, text)}
        for offset in markers:
            found += 1
            if offset not in starts:
                dead.append(f"{path}:{text.count(chr(10), 0, offset) + 1}")
    assert not dead, f"renovate comments without a manager: {dead}"
    assert found > 20  # the scan sees the comments at all


def test_every_digest_pin_has_an_update_path() -> None:
    """Each `<image>:<tag>@sha256:<digest>` of the tracked tree is read by a Renovate manager or
    stands in _PINS_WITHOUT_MANAGER with a reason."""
    compose_files = _COMPOSE_FILES + [
        p.strip("/") for p in renovate()["docker-compose"]["managerFilePatterns"]
    ]
    found, orphans = 0, []
    for path, text in tracked_texts().items():
        if "@sha256:" not in text or any(path.startswith(p) for p in _PINS_WITHOUT_MANAGER):
            continue
        pins = pins_of(text)
        if not pins:
            continue
        digests = {
            m.span("currentDigest")
            for m in matches(path, text)
            if "currentDigest" in m.groupdict() and m.group("currentDigest")
        }
        for pin in pins:
            found += 1
            line_start = text.rfind("\n", 0, pin.start()) + 1
            line = text[line_start : text.find("\n", pin.start())].strip()
            builtin = (
                any(re.search(p, path) for p in _DOCKERFILE_FILES) and line.startswith("FROM ")
            ) or (any(re.search(p, path) for p in compose_files) and line.startswith("image: "))
            if not builtin and pin.span(1) not in digests:
                orphans.append(f"{path}:{text.count(chr(10), 0, pin.start()) + 1}")
    assert not orphans, f"digest pins without an update path: {orphans}"
    assert found > 30


def test_checksum_pins_carry_the_note_for_the_maintainer() -> None:
    """restic and ScanCode keep checksums, gosu the commit of its tag, next to the version that
    Renovate cannot raise; the pull request tells the maintainer to raise them."""
    [rule] = [
        r
        for r in renovate()["packageRules"]
        if r.get("matchDepNames")
        == ["restic/restic", "tianon/gosu", "aboutcode-org/scancode-toolkit"]
    ]
    notes = " ".join(rule["prBodyNotes"])
    dockerfile = (REPO / "services/server/images/bothy-postgres/Dockerfile").read_text("utf-8")
    for arg in re.findall(r"^ARG (RESTIC_[A-Z0-9_]*SHA256[A-Z0-9_]*)=", dockerfile, re.M):
        assert arg in notes
    assert "SCANCODE_SHA256" in notes
    assert "GOSU_COMMIT" in notes
    assert re.search(r"^ARG GOSU_COMMIT=", dockerfile, re.M)
    assert "SCANCODE_SHA256" in (REPO / "tools/scancode/Dockerfile").read_text("utf-8")


def test_pre_commit_manager_is_on() -> None:
    """The hooks of .pre-commit-config.yaml are pinned to commit SHAs; Renovate's pre-commit
    manager is off by default."""
    assert renovate()["pre-commit"]["enabled"] is True
