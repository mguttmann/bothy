# SPDX-License-Identifier: Apache-2.0
"""Cloud service: cloud sessions of the owner (docs/spec/28-cloud-agents.md, ADR 0080).

Built so far is the layer below the service: `launch` starts a session, `Conversation` keeps its
messages and its transcript and tells whether its turn is over, `WorkRepository` carries its order
to the cloud and its result back. The program around it (orders,
limits, socket) comes with CA-06.
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "0.0.0"
"""The component version; equal to ``VERSION`` and ``pyproject.toml``."""
