# SPDX-License-Identifier: Apache-2.0
"""The Unix socket of the service, for programs of the same user (28-cloud-agents.md 20.2).

One connection carries one request and one answer, each a JSON object on one line.
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
import socketserver
import struct
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from bothy_cloud_service.desk import RequestRefusedError
from bothy_cloud_service.journal import failure, note

__all__ = ["SocketServer", "peer_uid"]

_PATH_BYTES = 100  # `sun_path` holds 104 bytes on macOS and 108 on Linux
_LINE_BYTES = 262144
_READ_SECONDS = 10.0
_LOCAL_PEERCRED = 1  # sys/un.h of macOS, on level SOL_LOCAL (0)
_SO_PEERCRED = 17  # Linux
_XUCRED = struct.Struct("=IIh2x16I")

Handler = Callable[[Mapping[str, Any]], dict[str, Any]]


def peer_uid(connection: socket.socket) -> int | None:
    """User ID of the process at the other end, None when the system does not say."""
    system: str = sys.platform  # a plain text, so that both branches are type checked
    try:
        if system == "darwin":
            data = connection.getsockopt(0, _LOCAL_PEERCRED, _XUCRED.size)
            return int(_XUCRED.unpack(data)[1])
        data = connection.getsockopt(socket.SOL_SOCKET, _SO_PEERCRED, 12)
        return int(struct.unpack("=iII", data)[1])
    except (OSError, struct.error):
        return None


class _Connection(socketserver.StreamRequestHandler):
    timeout = _READ_SECONDS
    server: SocketServer

    def handle(self) -> None:
        if peer_uid(self.connection) != os.getuid():
            note("foreign_peer")
            return
        with contextlib.suppress(OSError):  # the caller went away; the order is on disk
            line = self.rfile.readline(_LINE_BYTES + 1)
            answer = self.server.answer(line)
            self.wfile.write(json.dumps(answer).encode() + b"\n")


class SocketServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    """Answers every connection in a thread of its own."""

    daemon_threads = True
    request_queue_size = 64

    def __init__(self, path: Path, handler: Handler) -> None:
        """Listen on `path`; the caller holds the lock of the service, so an old one is dead.

        Raises:
            ValueError: the path is too long for a socket.
        """
        if len(os.fsencode(path)) > _PATH_BYTES:
            raise ValueError(f"the path of the socket has more than {_PATH_BYTES} bytes")
        self._handler = handler
        path.unlink(missing_ok=True)
        old = os.umask(0o177)
        try:
            super().__init__(str(path), _Connection)
        finally:
            os.umask(old)

    def answer(self, line: bytes) -> dict[str, Any]:
        """Carry out the request of one line."""
        try:
            if len(line) > _LINE_BYTES or not line.endswith(b"\n"):
                raise ValueError
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return _refusal("bad_request", "A request is one JSON object on one line.")
        try:
            return {"ok": True} | self._handler(request)
        except RequestRefusedError as refused:
            note("refused", code=refused.code)
            return _refusal(refused.code, str(refused))
        except Exception as error:
            failure("request_failed", error)
            return _refusal("internal", "The service could not do this. Its log says where.")


def _refusal(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message}}
