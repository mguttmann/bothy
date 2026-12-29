# SPDX-License-Identifier: Apache-2.0
"""Cloud service: cloud sessions of the owner (docs/spec/28-cloud-agents.md, ADR 0080).

`service` is the program: `desk` takes orders from the socket, `engine` carries them through.
`launch` starts a session, `Conversation` keeps its messages and its transcript and tells whether
its turn is over. `WorkRepository` carries an order to the cloud and its result back.
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "0.0.0"
"""The component version; equal to ``VERSION`` and ``pyproject.toml``."""
