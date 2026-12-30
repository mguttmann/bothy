# SPDX-License-Identifier: Apache-2.0
"""The client of the local cloud service (`bothy_sdk.cloud`) without the SDK around it.

The MCP server of a session (`claude_code_runner.cloudmcp`) and the hook on each of its tool calls
(`claude_code_runner.cloudguard`) are short processes. Importing ``bothy_sdk`` would cost each of
them several hundred milliseconds, so this module loads the one file and registers it under its
own name: an import of the SDK afterwards finds the same module and the same classes.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_NAME = "bothy_sdk.cloud"


def _load() -> None:
    if _NAME in sys.modules:
        return
    package = importlib.util.find_spec("bothy_sdk")  # finds the package, does not run it
    if package is None or not package.submodule_search_locations:
        raise ImportError("bothy_sdk is not installed")
    path = Path(package.submodule_search_locations[0], "cloud.py")
    spec = importlib.util.spec_from_file_location(_NAME, path)
    if spec is None or spec.loader is None:
        raise ImportError(_NAME)
    module = importlib.util.module_from_spec(spec)
    sys.modules[_NAME] = module
    spec.loader.exec_module(module)


_load()

from bothy_sdk.cloud import (  # noqa: E402 - only after `_load`
    SOCKET_NAME,
    TOOLS,
    CloudTools,
    RefusedError,
    SilentError,
    ask,
    readable,
)

__all__ = [
    "SOCKET_NAME",
    "TOOLS",
    "CloudTools",
    "RefusedError",
    "SilentError",
    "ask",
    "readable",
]
