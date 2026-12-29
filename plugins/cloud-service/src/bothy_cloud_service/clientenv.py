# SPDX-License-Identifier: Apache-2.0
"""The environment of the client, built from nothing (docs/spec/28-cloud-agents.md 5.1).

Nothing is taken from the environment of the service: a client that inherits the variables of
another session behaves like its child, and an inherited key or token would replace the login.
"""

from __future__ import annotations

import os
import pwd
from pathlib import Path

__all__ = ["ConfigFolderError", "client_environment"]


class ConfigFolderError(ValueError):
    """The login folder is not one of the cloud service."""


def client_environment(config_dir: Path, *, terminal: bool) -> dict[str, str]:
    """Return the whole environment of one client process.

    Args:
        config_dir: absolute login folder of the account.
        terminal: whether the client draws on a pseudo terminal (the launch). The launch also
            answers the upload question in advance: the launch folder holds nothing but what is
            meant for the session, and an account without a code host link needs the upload.

    Raises:
        ConfigFolderError: the folder is relative or the everyday login folder of the user,
            whose login another program renews.
    """
    account = pwd.getpwuid(os.getuid())
    if not config_dir.is_absolute():
        raise ConfigFolderError("the login folder must be an absolute path")
    everyday = Path(account.pw_dir) / ".claude"
    # The same folder can have another spelling where the file system ignores case.
    same = config_dir.exists() and everyday.exists() and config_dir.samefile(everyday)
    if same or config_dir.resolve() == everyday.resolve():
        raise ConfigFolderError("the everyday login folder is never used for cloud sessions")
    environment = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": account.pw_dir,
        # Without the user name the client does not find its login.
        "USER": account.pw_name,
        "LOGNAME": account.pw_name,
        "LANG": "en_US.UTF-8",
        "TERM": "xterm-256color" if terminal else "dumb",
        "DISABLE_AUTOUPDATER": "1",
        "CLAUDE_CONFIG_DIR": str(config_dir),
    }
    if terminal:
        environment["CLAUDE_CODE_ASK_BEFORE_CLOUD_UPLOAD"] = "0"
    return environment
