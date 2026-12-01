# SPDX-License-Identifier: Apache-2.0
"""Tests for suppression_reasons: every Python `# noqa` and Dart `// ignore` names its rule and
gives a reason, on the same line, in a comment line above or for a block of imports."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import suppression_reasons as sr


def test_python_reason_on_the_same_line_passes() -> None:
    text = "x = urlopen(URL)  # noqa: S310 - a constant https URL\n"
    assert sr.check_python(text) == []


def test_python_reason_after_a_nosec_directive_passes() -> None:
    assert sr.check_python("run(cmd)  # noqa: S603  # nosec B603 - fixed argument list\n") == []


def test_python_codes_without_reason_fail() -> None:
    assert sr.check_python("x = urlopen(URL)  # noqa: S310  # nosec B310\n") == [
        (1, "`# noqa` without a reason (same line or comment line above)")
    ]


def test_python_bare_noqa_fails() -> None:
    assert sr.check_python("import os  # noqa\n") == [
        (1, "`# noqa` without rule codes (write `# noqa: <code> - <why>`)")
    ]


def test_python_comment_line_above_passes() -> None:
    text = "# A state of the run, not an error.\nclass RunEnded(Exception):  # noqa: N818\n"
    assert sr.check_python(text) == []


def test_python_block_of_imports_under_one_reason_passes() -> None:
    text = (
        "install()\n\n"
        "# The hand layer imports the generated models, so it comes after install().\n"
        "from a import (  # noqa: E402\n"
        "    b,\n"
        ")\n"
        "from c import d  # noqa: E402\n"
        "from e import f  # noqa: E402\n"
    )
    assert sr.check_python(text) == []


def test_python_block_ends_at_a_blank_line_and_at_other_rules() -> None:
    text = (
        "# Lazy: keeps the module light.\n"
        "from a import b  # noqa: PLC0415\n"
        "from c import d  # noqa: E402\n"
        "\n"
        "from e import f  # noqa: PLC0415\n"
    )
    assert [line for line, _ in sr.check_python(text)] == [3, 5]


def test_python_block_after_an_unexplained_suppression_fails() -> None:
    text = "from a import b  # noqa: E402\nfrom c import d  # noqa: E402\n"
    assert [line for line, _ in sr.check_python(text)] == [1, 2]


def test_python_noqa_inside_a_string_is_no_suppression() -> None:
    text = 'TEMPLATE = """\nimport b  # noqa: E402\n"""\nNOTE = "write `# noqa: <code>`"\n'
    assert sr.check_python(text) == []


def test_python_that_does_not_parse_is_read_line_by_line() -> None:
    assert sr.check_python("def f(:\n    import os  # noqa\n") != []


def test_dart_reason_on_the_same_line_passes() -> None:
    assert sr.check_dart("  : _api = api; // ignore: prefer_initializing_formals - private\n") == []


def test_dart_comment_line_above_passes() -> None:
    text = "    // The runner reads the marker.\n    // ignore: avoid_print\n    print(m);\n"
    assert sr.check_dart(text) == []


def test_dart_without_reason_fails() -> None:
    text = "  }) : _api = api, // ignore: prefer_initializing_formals\n"
    assert sr.check_dart(text) == [
        (1, "`// ignore` without a reason (same line or comment line above)")
    ]


def test_dart_without_rule_fails() -> None:
    assert sr.check_dart("// ignore: \n") == [(1, "`// ignore` without a rule name")]


def test_dart_ignore_for_file_needs_a_reason() -> None:
    assert sr.check_dart("// ignore_for_file: avoid_print\n") != []
    assert sr.check_dart("// The tool prints its report.\n// ignore_for_file: avoid_print\n") == []


def test_main_skips_generated_and_reports_tracked_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = {
        "a.py": "import os  # noqa\n",
        "lib/generated/b.py": "import os  # noqa\n",
        "c.g.dart": "// ignore: avoid_print\n",
        "d.dart": "// ignore: avoid_print\n",
        "e.go": "x := 1 //nolint:gosec\n",
    }
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    assert sr.main(["--root", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "a.py:1:" in err
    assert "d.dart:1:" in err
    assert "generated" not in err
    assert "c.g.dart" not in err
    assert "e.go" not in err


def test_hash_pinned_recording_inputs_are_skipped() -> None:
    # The recorded fixtures of the Hermes adapter pin a hash over the probe plugin and the
    # harness; an edit there needs a new recording against a real Hermes.
    assert sr.pinned("plugins/hermes-adapter/tests/recording/probe_plugin/probe.py")
    assert sr.pinned("plugins/hermes-adapter/tests/hermes_harness/observations.py")
    assert not sr.pinned("plugins/hermes-adapter/tests/unit/test_fixtures.py")
