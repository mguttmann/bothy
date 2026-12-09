# SPDX-License-Identifier: Apache-2.0
# Stub of the pinned Hermes Agent version (tests/hermes_pin.toml): exactly the symbols the
# adapter uses; test_hermes_stubs_match_pinned_version holds the signatures equal.

from collections.abc import Mapping
from pathlib import Path
from typing import Any

def set_secret_scope(
    secrets: Mapping[str, str] | None, *, profile_home: str | None = None
) -> Any: ...
def reset_secret_scope(token: Any) -> None: ...
def current_secret_scope() -> Mapping[str, str] | None: ...
def build_profile_secret_scope(
    hermes_home: Path,
    *,
    process_home: bool | None = None,
    template_env: dict[str, str] | None = None,
) -> dict[str, str]: ...
def _is_process_home(hermes_home: Path) -> bool: ...
