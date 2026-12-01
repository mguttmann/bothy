# SPDX-License-Identifier: Apache-2.0
"""Check the hand-kept copies of the push kinds and the app histogram bounds in the apps.

The native parts of the app (ClientKit in Swift, the Android push in Kotlin) and the Dart app
keep their own copies of two server facts, which no generator writes and which a change of
another component does not test (finding client-native-7; `wake_ended` was left behind in the
preview kinds of both native copies):

- The histogram bounds "durations up to seconds" (docs/observability/signals.md 4.7), the only
  bounds the server accepts for an app histogram (`histogramBounds` of
  `services/server/internal/stats/domain/clientmetrics.go`): the table row of signals.md, the
  Dart `histogramBounds`, ClientKit's `DisplayCounters.bounds` and Android's
  `DisplayBuckets.BOUNDS` equal the server's list, in order.
- The notification kinds (`NotificationKind` of docs/api/openapi.yaml): the Go `kinds` of
  `notify/domain/kinds.go`, the Dart `HintKind` values (without `unknown`), ClientKit's
  `PushPreview.kinds`, Android's `PushPreview.KINDS` and the placeholder bodies of
  `PushTexts.of` name exactly them. The preview kinds of ClientKit (`PushPayload.previewKinds`)
  and Android (`PushPayload.PREVIEW_KINDS`) are the kinds with a thread, every kind except
  those `Kind.HasThread` of kinds.go excludes (`domain.PreviewKindAllowed`, 13 6.4).

The title and body rules are held by the shared vector
`apps/client/ios/ClientKit/Tests/ClientKitTests/Fixtures/preview_vector.json`, which the Swift,
Kotlin and Dart tests render. `make codegen-check` runs this check for every component
selection.

Usage:
    native_copies.py [--root <repo>]

Exit codes: 0 every copy is equal; 1 a copy differs, or a file cannot be read; 2 usage error.
"""

from __future__ import annotations

import argparse
import functools
import re
import sys
from pathlib import Path

import yaml

OPENAPI = Path("docs/api/openapi.yaml")
GO_KINDS = Path("services/server/internal/notify/domain/kinds.go")
GO_BOUNDS = Path("services/server/internal/stats/domain/clientmetrics.go")
SIGNALS = Path("docs/observability/signals.md")
DART_BOUNDS = Path("apps/client/lib/telemetry/client_metrics.dart")
DART_KINDS = Path("packages/sync_engine/lib/src/notifications.dart")
CLIENTKIT = Path("apps/client/ios/ClientKit/Sources/ClientKit")
SWIFT_BOUNDS = CLIENTKIT / "DisplayCounters.swift"
SWIFT_KINDS = CLIENTKIT / "PreviewClient.swift"
SWIFT_PREVIEW_KINDS = CLIENTKIT / "NotificationProcessor.swift"
ANDROID = Path("apps/client/android/app/src/main/kotlin/com/example/client/push")
KOTLIN_BOUNDS = ANDROID / "PushStore.kt"
KOTLIN_KINDS = ANDROID / "PreviewClient.kt"
KOTLIN_BODIES = ANDROID / "PreviewRenderer.kt"
KOTLIN_PREVIEW_KINDS = ANDROID / "PushPayload.kt"

_NUMBERS = r"([0-9.,\s]+)"


class CopyError(Exception):
    """A source or copy cannot be read or has no list; the message names the file."""


def _find(pattern: str, text: str, where: Path, what: str) -> str:
    m = re.search(pattern, text, re.S)
    if m is None:
        raise CopyError(f"{where}: no {what}")
    return m.group(1)


def _floats(body: str) -> list[float]:
    return [float(v) for v in re.findall(r"[0-9]+(?:\.[0-9]+)?", body)]


def _strings(body: str) -> set[str]:
    return set(re.findall(r"\"([a-z_]+)\"", body))


def bounds(root: Path) -> dict[str, list[float]]:
    """Return the histogram bounds per file, the server's first.

    Raises:
        CopyError: a file has no list.
        OSError: a file cannot be read.
    """

    def read(path: Path, pattern: str, what: str) -> list[float]:
        return _floats(_find(pattern, (root / path).read_text(encoding="utf-8"), path, what))

    return {
        str(GO_BOUNDS): read(
            GO_BOUNDS, r"histogramBounds = \[\]float64\{" + _NUMBERS + r"\}", "histogramBounds"
        ),
        str(SIGNALS): read(
            SIGNALS,
            r"\n\| Durations up to seconds [^\n]*\| " + _NUMBERS + r" \|\n",
            "row 'Durations up to seconds'",
        ),
        str(DART_BOUNDS): read(
            DART_BOUNDS, r"histogramBounds = \[" + _NUMBERS + r"\]", "histogramBounds"
        ),
        str(SWIFT_BOUNDS): read(
            SWIFT_BOUNDS, r"bounds: \[Double\] = \[" + _NUMBERS + r"\]", "DisplayCounters.bounds"
        ),
        str(KOTLIN_BOUNDS): read(
            KOTLIN_BOUNDS, r"BOUNDS = listOf\(" + _NUMBERS + r"\)", "DisplayBuckets.BOUNDS"
        ),
    }


@functools.lru_cache(maxsize=4)
def schema_kinds(text: str) -> tuple[str, ...]:
    """Return the values of `NotificationKind` of the OpenAPI document text.

    Raises:
        CopyError: the document has no NotificationKind enum.
    """
    spec = yaml.safe_load(text)
    try:
        values = spec["components"]["schemas"]["NotificationKind"]["enum"]
    except (KeyError, TypeError) as err:
        raise CopyError(f"{OPENAPI}: no NotificationKind enum") from err
    return tuple(str(v) for v in values)


def kinds(root: Path) -> tuple[list[str], set[str]]:
    """Return the kinds of `NotificationKind` in order and the kinds without a thread.

    Raises:
        CopyError: the schema or kinds.go has no list.
        OSError: a file cannot be read.
    """
    values = schema_kinds((root / OPENAPI).read_text(encoding="utf-8"))
    go = (root / GO_KINDS).read_text(encoding="utf-8")
    consts = dict(re.findall(r"^\s*(Kind\w+) Kind = \"([a-z_]+)\"", go, re.M))
    has_thread = _find(
        r"func \(k Kind\) HasThread\(\) bool \{([^\n]*)\}", go, GO_KINDS, "HasThread"
    )
    excluded = re.findall(r"k != (Kind\w+)", has_thread)
    unknown = [c for c in excluded if c not in consts]
    if unknown:
        raise CopyError(f"{GO_KINDS}: HasThread names unknown constants {unknown}")
    return list(values), {consts[c] for c in excluded}


def kind_copies(root: Path) -> dict[str, tuple[set[str], bool]]:
    """Return each copy of the kinds and whether it holds only the kinds with a thread.

    Raises:
        CopyError: a file has no list.
        OSError: a file cannot be read.
    """

    def text(path: Path) -> str:
        return (root / path).read_text(encoding="utf-8")

    go = text(GO_KINDS)
    consts = dict(re.findall(r"^\s*(Kind\w+) Kind = \"([a-z_]+)\"", go, re.M))
    go_list = _find(r"var kinds = \[\]Kind\{([^}]*)\}", go, GO_KINDS, "kinds list")
    dart = _find(r"enum HintKind[^{]*\{(.*?)\n\}", text(DART_KINDS), DART_KINDS, "enum HintKind")
    dart_values = set(re.findall(r"^\s*\w+\('([a-z_]+)'\)", dart, re.M)) - {"unknown"}
    bodies = re.findall(
        r"\"([a-z_]+)\" to r\.getString\(R\.string\.push_body_\1\)", text(KOTLIN_BODIES)
    )
    return {
        f"{GO_KINDS} kinds": ({consts.get(n, n) for n in re.findall(r"Kind\w+", go_list)}, False),
        f"{DART_KINDS} HintKind": (dart_values, False),
        f"{SWIFT_KINDS} PushPreview.kinds": (
            _strings(
                _find(
                    r"static let kinds: Set<String> = \[([^\]]*)\]",
                    text(SWIFT_KINDS),
                    SWIFT_KINDS,
                    "kinds",
                )
            ),
            False,
        ),
        f"{KOTLIN_KINDS} PushPreview.KINDS": (
            _strings(
                _find(r"val KINDS = setOf\(([^)]*)\)", text(KOTLIN_KINDS), KOTLIN_KINDS, "KINDS")
            ),
            False,
        ),
        f"{KOTLIN_BODIES} PushTexts bodies": (set(bodies), False),
        f"{SWIFT_PREVIEW_KINDS} PushPayload.previewKinds": (
            _strings(
                _find(
                    r"static let previewKinds: Set<String> = \[([^\]]*)\]",
                    text(SWIFT_PREVIEW_KINDS),
                    SWIFT_PREVIEW_KINDS,
                    "previewKinds",
                )
            ),
            True,
        ),
        f"{KOTLIN_PREVIEW_KINDS} PushPayload.PREVIEW_KINDS": (
            _strings(
                _find(
                    r"val PREVIEW_KINDS = setOf\(([^)]*)\)",
                    text(KOTLIN_PREVIEW_KINDS),
                    KOTLIN_PREVIEW_KINDS,
                    "PREVIEW_KINDS",
                )
            ),
            True,
        ),
    }


def _compare(name: str, want: set[str], got: set[str]) -> list[str]:
    return [f"{name}: missing {t}" for t in sorted(want - got)] + [
        f"{name}: unknown {t}" for t in sorted(got - want)
    ]


def check(root: Path) -> list[str]:
    """Return one line per difference between a source and a hand-kept copy.

    Raises:
        CopyError: a source or copy is missing or has no list.
        OSError: a file cannot be read.
        yaml.YAMLError: the OpenAPI document is no YAML.
    """
    problems: list[str] = []
    found = bounds(root)
    want = found.pop(str(GO_BOUNDS))
    problems += [
        f"{name}: bounds {got} differ from {want}" for name, got in found.items() if got != want
    ]
    all_kinds, without_thread = kinds(root)
    with_thread = set(all_kinds) - without_thread
    for name, (got, thread_only) in kind_copies(root).items():
        problems += _compare(name, with_thread if thread_only else set(all_kinds), got)
    return problems


def main(argv: list[str] | None = None) -> int:
    """Command line entry point; see the module docstring for usage and exit codes."""
    parser = argparse.ArgumentParser(prog="native_copies.py")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse ends on usage errors (2) and on --help (0)
        return exc.code if isinstance(exc.code, int) else 2
    try:
        problems = check(args.root)
    except (OSError, yaml.YAMLError, CopyError) as exc:
        print(f"native-copies: {exc}", file=sys.stderr)
        return 1
    for p in problems:
        print(f"native-copies: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
