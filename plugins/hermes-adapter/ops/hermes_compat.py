# SPDX-License-Identifier: Apache-2.0
"""Compatibility check of this adapter against a Hermes checkout (``hermes-compat``).

Run by ``ops/hermes-compat`` with the Python of the Hermes checkout's environment, isolated
(``-I -B``: no user site, no ``PYTHONPATH``, no byte code written) and with a throwaway ``HOME``
and ``HERMES_HOME``. It puts the checkout, the SDK and the adapter source trees first on
``sys.path`` and checks, without starting a gateway and without writing into the checkout:

1. every Hermes internal of ``bothy_hermes_adapter.hermes_internals.INTERNALS`` resolves;
2. every signature the adapter's type stubs (``typings/``) declare matches the real object (a
   parameter of ``hermes_internals.NEWER_PARAMETERS`` may be missing in an older Hermes);
3. ``bothy_hermes_adapter.platform`` imports (the module that binds them at load).

It writes one JSON document to ``--out`` (rulings and the format:
docs/decisions.d/HERMES-FAST-UPDATE.md, docs/operations/hermes-update.md) and exits 0 when
nothing is broken (``"result": "passt"``), 1 with the list of broken symbols, 2 on a usage or
environment error.
"""

from __future__ import annotations

import argparse
import ast
import importlib
import inspect
import json
import subprocess  # nosec B404 - argument lists, never a shell
import sys
import traceback
from pathlib import Path
from typing import Any

COMPONENT = Path(__file__).resolve().parents[1]
REPO = COMPONENT.parents[1]
TYPINGS = COMPONENT / "typings"
RESULT_OK = "passt"
EXIT_OK, EXIT_BROKEN, EXIT_ERROR = 0, 1, 2


class CheckEnvironmentError(Exception):
    """The check cannot run: arguments, the interpreter or a non-Hermes dependency."""


def stub_signatures(typings: Path = TYPINGS) -> dict[str, dict[str, Any]]:
    """``module:qualname`` of every stubbed function to its parameter shape."""
    found: dict[str, dict[str, Any]] = {}
    for path in sorted(typings.rglob("*.pyi")):
        rel = path.relative_to(typings).with_suffix("")
        module = ".".join(p for p in rel.parts if p != "__init__")
        tree = ast.parse(path.read_text(encoding="utf-8"))

        def visit(body: list[ast.stmt], prefix: str, mod: str = module) -> None:
            for node in body:
                if isinstance(node, ast.ClassDef):
                    visit(node.body, f"{prefix}{node.name}.")
                elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    if any(
                        isinstance(d, ast.Name) and d.id == "property" for d in node.decorator_list
                    ):
                        found[f"{mod}:{prefix}{node.name}"] = {"property": True}
                        continue
                    args = node.args
                    found[f"{mod}:{prefix}{node.name}"] = {
                        "params": [a.arg for a in args.posonlyargs + args.args],
                        "kwonly": [a.arg for a in args.kwonlyargs],
                        "varkw": args.kwarg is not None,
                        "async": isinstance(node, ast.AsyncFunctionDef),
                    }

        visit(tree.body, "")
    return found


def real_signature(key: str) -> dict[str, Any] | None:
    """The parameter shape of the real object ``module:qualname``; ``None`` when it is missing."""
    module, qual = key.split(":")
    try:
        obj: Any = importlib.import_module(module)
        for part in qual.split("."):
            obj = inspect.getattr_static(obj, part) if inspect.isclass(obj) else getattr(obj, part)
    except (ImportError, AttributeError):
        return None
    if isinstance(obj, property):
        return {"property": True}
    fn = getattr(obj, "__func__", obj)
    try:
        params = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return {"unreadable": True}
    kinds = (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    return {
        "params": [p.name for p in params if p.kind in kinds],
        "kwonly": [p.name for p in params if p.kind is inspect.Parameter.KEYWORD_ONLY],
        "varkw": any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params),
        "async": inspect.iscoroutinefunction(fn),
        "optional": [p.name for p in params if p.default is not inspect.Parameter.empty],
    }


def additive(stub: dict[str, Any], real: dict[str, Any]) -> bool:
    """Whether ``real`` only adds parameters with defaults to ``stub`` (no caller breaks).

    The stub's positional parameters are the first ones of the real object in the same order,
    every keyword-only one of the stub exists, and every added parameter has a default.
    """
    if "params" not in stub or "params" not in real:
        return False
    params, kwonly = stub["params"], stub["kwonly"]
    if real["params"][: len(params)] != params or not set(kwonly) <= set(real["kwonly"]):
        return False
    if stub["async"] != real["async"] or (stub["varkw"] and not real["varkw"]):
        return False
    added = [*real["params"][len(params) :], *(k for k in real["kwonly"] if k not in kwonly)]
    return set(added) <= set(real["optional"])


def for_older(key: str, stub: dict[str, Any], real: dict[str, Any] | None) -> dict[str, Any]:
    """``stub`` without the declared newer parameters that ``real`` lacks.

    ``hermes_internals.NEWER_PARAMETERS`` names what the pin has, an older Hermes lacks and the
    adapter never passes (D-HERMES-PIN-064c0c9df2d1-1).
    """
    from bothy_hermes_adapter import hermes_internals  # noqa: PLC0415 - after the path setup

    if real is None or "params" not in stub or "params" not in real:
        return stub
    present = {*real["params"], *real["kwonly"]}
    lacks = hermes_internals.NEWER_PARAMETERS.get(key, frozenset()) - present
    return {
        **stub,
        "params": [p for p in stub["params"] if p not in lacks],
        "kwonly": [p for p in stub["kwonly"] if p not in lacks],
    }


def _public(key: str, entries: frozenset[str] | None) -> bool | None:
    from bothy_hermes_adapter import hermes_internals  # noqa: PLC0415 - after the path setup

    return None if entries is None else hermes_internals.is_public(key, entries)


def check(canary: Path) -> dict[str, Any]:
    """Run the three checks in this interpreter; the report without the adapter fields."""
    from bothy_hermes_adapter import hermes_internals  # noqa: PLC0415 - after the path setup

    broken: list[dict[str, Any]] = list(hermes_internals.missing())
    entries = hermes_internals.plugin_api_entries()
    seen = {(b["module"], b["name"]) for b in broken}
    drift: list[dict[str, Any]] = []
    for key, declared in sorted(stub_signatures().items()):
        real = real_signature(key)
        stub = for_older(key, declared, real)
        shape = None if real is None else {k: v for k, v in real.items() if k != "optional"}
        if shape == stub:
            continue
        module, name = key.split(":")
        if (module, name) in seen:
            continue
        if real is not None and additive(stub, real):
            added = sorted(
                set(real["params"] + real["kwonly"]) - set(stub["params"] + stub["kwonly"])
            )
            drift.append(
                {
                    "module": module,
                    "name": name,
                    "reason": f"adds parameters with defaults: {added}",
                }
            )
            continue
        reason = "missing" if real is None else f"signature differs: stub {stub}, Hermes {shape}"
        broken.append(
            {"module": module, "name": name, "reason": reason, "public": _public(key, entries)}
        )
    try:
        importlib.import_module("bothy_hermes_adapter.platform")
    except ImportError as exc:
        # A Hermes module or symbol the canary lacks is a break; any other missing module (an
        # SDK dependency the interpreter lacks) means the interpreter is the wrong one.
        root = (getattr(exc, "name", None) or "").split(".")[0]
        hermes = bool(broken) or "Hermes internal missing" in str(exc)
        hermes = hermes or (
            bool(root) and ((canary / root).is_dir() or (canary / f"{root}.py").is_file())
        )
        if not hermes:
            raise CheckEnvironmentError(f"the adapter does not import here: {exc}") from exc
        broken.append(
            {
                "module": "bothy_hermes_adapter.platform",
                "name": "(import)",
                "reason": f"{type(exc).__name__}: {exc}",
                "public": None,
            }
        )
    try:
        version: str | None = str(importlib.import_module("hermes_cli").__version__)
    except (ImportError, AttributeError):
        version = None
    tested = hermes_internals.TESTED_HERMES_VERSIONS
    return {
        "hermes_canary": str(canary),
        "hermes_commit": git_describe(canary),
        "hermes_version": version,
        "tested_versions": list(tested),
        "version_tested": version is not None and f"v{version.lstrip('v')}" in tested,
        "fallbacks_used": hermes_internals.fallbacks_used(),
        "result": RESULT_OK if not broken else "broken",
        "broken": broken,
        "stub_drift": drift,
    }


def git_describe(path: Path) -> str | None:
    """The commit of the checkout at ``path`` (``-dirty`` for local changes); ``None`` if none.

    Read-only: ``git describe`` refreshes no index with ``--no-optional-locks``.
    """
    try:
        out = subprocess.run(  # nosec B603 B607 - fixed git argument list, no shell
            [
                "git",
                "--no-optional-locks",
                "-C",
                str(path),
                "describe",
                "--always",
                "--dirty",
                "--abbrev=40",
                "--exclude=*",
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None


def _write(out: Path, report: dict[str, Any]) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".{out.name}.tmp")
    tmp.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(out)  # NOSONAR - the operator's own --out (D-HERMES-FAST-UPDATE-10)


def main(argv: list[str] | None = None) -> int:
    """Entry point; returns the exit code (0 passt, 1 broken, 2 usage or environment)."""
    parser = argparse.ArgumentParser(prog="hermes-compat")
    parser.add_argument("--canary", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    # Set by ops/hermes-compat when the test suite follows: until it ends, the report says
    # error, so a suite that never starts or crashes cannot leave a passing report behind.
    parser.add_argument("--suite-follows", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return EXIT_ERROR
    canary = args.canary.resolve()
    report: dict[str, Any] = {
        "adapter_path": str(REPO),
        "adapter_commit": git_describe(REPO),
        "python": sys.executable,
    }
    code = EXIT_ERROR
    try:
        if not (canary / "hermes_cli").is_dir():
            raise CheckEnvironmentError(f"{canary} is no Hermes checkout (no hermes_cli/)")
        sys.path[:0] = [str(canary), str(REPO / "sdk" / "python" / "src"), str(COMPONENT / "src")]
        report.update(check(canary))
        code = EXIT_OK if report["result"] == RESULT_OK else EXIT_BROKEN
    except CheckEnvironmentError as exc:
        report.update({"result": "error", "error": str(exc)})
    except Exception as exc:  # report every other failure as an error of the check
        report.update(
            {"result": "error", "error": "".join(traceback.format_exception_only(exc)).strip()}
        )
    written = report
    if code == EXIT_OK and args.suite_follows:
        pending = f"the test suite did not run through, see {args.out}.suite.log"
        written = {**report, "result": "error", "error": pending, "symbol_check": RESULT_OK}
    try:
        _write(args.out, written)
    except OSError as exc:
        print(f"hermes-compat: cannot write {args.out}: {exc}", file=sys.stderr)
        return EXIT_ERROR
    if code == EXIT_OK:
        print(f"hermes-compat: {RESULT_OK} (Hermes {report.get('hermes_version')})")
        for item in report["stub_drift"]:
            print(f"  note, stub to update: {item['module']}:{item['name']}: {item['reason']}")
    elif code == EXIT_BROKEN:
        print("hermes-compat: broken Hermes internals:")
        for item in report["broken"]:
            print(f"  {item['module']}:{item['name']}: {item['reason']}")
    else:
        print(f"hermes-compat: error: {report.get('error')}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
