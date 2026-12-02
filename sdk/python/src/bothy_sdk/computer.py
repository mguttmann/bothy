# SPDX-License-Identifier: Apache-2.0
"""The agent runtime's side of the request folder of computer use (27 10.1, 10.2; ADR 0079).

``bothy-computer-mcp`` (C1 of docs/spec/27-computer-use.md) never holds a credential of the run.
It writes ``<uuid>.request.json`` into a folder of the run, and the runtime that started it (the
Claude Code runner, CU-06, or the Hermes adapter, CU-09) checks the request against the run's
nonce (`parse_request`), calls ``computer.desktops.list`` or ``computer.open`` with the run's agent
token, DPoP proof and invocation token (`server_call`), and writes ``<uuid>.answer.json``
(`RequestFolder`). The agent token, the DPoP key and the invocation token stay in the runtime's
SDK client; only the single-use attach token and the host's key data reach C1.

This module holds the parts both runtimes share: the variables of C1's environment
(`server_env`), the nonce (`new_nonce`), the check of a request, the projection of the server's
answer, the call through the SDK client and the folder service. How a runtime starts C1 (a
per-turn MCP file for the CLI, a child process for Hermes) and what it does after a computer run
stays with the runtime.

No function of this module logs a request body, an answer body, a nonce or a path; log lines carry
event codes and ids.

Examples:
    >>> parse_request("x", b'{"v": 1, "nonce": "n", "op": "list"}', "n").op
    'list'
    >>> parse_request("x", b'{"v": 1, "nonce": "other", "op": "list"}', "n") is None
    True
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import secrets
import tempfile
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

__all__ = [
    "ANSWER_SUFFIX",
    "CA_FILE_ENV",
    "ENV_NAMES",
    "FAILED_ANSWER",
    "OPENED_MARK",
    "REFUSED_ANSWER",
    "REQUEST_SUFFIX",
    "TMP_SUFFIX",
    "Call",
    "ComputerRequest",
    "RequestFolder",
    "answer_of_problem",
    "ca_file_of",
    "new_nonce",
    "parse_request",
    "project_result",
    "server_call",
    "server_env",
]

_LOG = logging.getLogger("bothy_sdk.computer")

ENV_NAMES = (
    "BOTHY_COMPUTER_DIR",
    "BOTHY_COMPUTER_NONCE",
    "BOTHY_COMPUTER_TIMEOUT_MS",
    "BOTHY_COMPUTER_PINS",
    "BOTHY_COMPUTER_SERVER",
)
"""The five variables of C1's environment (27 10.1, D-CU-05-2), in this order."""

CA_FILE_ENV = "BOTHY_COMPUTER_CA_FILE"
"""The optional sixth variable (27 10.1, D-CU-06-12): the CA file the runtime itself trusts,
added by C1's attach connection to the system roots."""

REQUEST_SUFFIX = ".request.json"
ANSWER_SUFFIX = ".answer.json"
TMP_SUFFIX = ".tmp"
OPENED_MARK = "opened"
"""The file in the request folder that says the run opened a session; C1 never reads it. Its
content is what the runtime's ``mark`` returns (`RequestFolder`)."""

REFUSED_ANSWER: dict[str, Any] = {
    "v": 1,
    "ok": False,
    "status": 0,
    "code": "request_refused",
    "reason": None,
}
"""The answer to a wrong nonce or a malformed request (27 10.2 item 3)."""

FAILED_ANSWER: dict[str, Any] = {
    "v": 1,
    "ok": False,
    "status": 0,
    "code": "request_failed",
    "reason": None,
}
"""The answer when the runtime could not get an answer of the server: the network or the server
failed, or its answer lacks a member of 27 12.2 (D-CU-06-3). C1 maps it to ``host_offline``."""

_DESKTOP_MEMBERS = ("host_id", "name", "platform", "online", "locked", "busy")
"""The members of a desktop of ``listComputerDesktops`` (27 12.2) that C1 decodes."""
_GRANT_MEMBERS = (
    "session_id",
    "token",
    "attach_path",
    "noise_public_key",
    "key_fingerprint",
    "key_generation",
    "expires_at",
)
"""The members of the answer of ``openComputerSession`` (27 12.2) that C1 decodes."""


def ca_file_of(environ: Mapping[str, str]) -> str | None:
    """Return the CA file a runtime trusts, ``SSL_CERT_FILE`` of its environment.

    Only an absolute path of an existing file counts; anything else gives ``None`` and C1 keeps
    the system roots (D-CU-06-12).

    Args:
        environ: The runtime's environment.

    Returns:
        The path or ``None``.
    """
    value = environ.get("SSL_CERT_FILE", "")
    if not value or not Path(value).is_absolute() or not Path(value).is_file():
        return None
    return value


def new_nonce() -> str:
    """Return a fresh nonce of a run (27 10.1): 32 random bytes as URL-safe text."""
    return secrets.token_urlsafe(32)


def server_env(  # noqa: PLR0913 - the five values of 10.1 and the optional CA file
    request_dir: Path,
    nonce: str,
    timeout: float,
    pin_file: Path,
    server_url: str,
    *,
    ca_file: str | None = None,
) -> dict[str, str]:
    """Return C1's environment of 27 10.1: exactly `ENV_NAMES` and `CA_FILE_ENV` when given.

    Args:
        request_dir: The run's request folder (absolute).
        nonce: The run's nonce.
        timeout: The longest wait of C1 for an answer, in seconds.
        pin_file: The pin file of 27 10.4 (absolute).
        server_url: The API base the runtime talks to, the origin ``attach_path`` is relative to.
        ca_file: `ca_file_of` or ``None``.

    Returns:
        The variables.

    Examples:
        >>> sorted(server_env(Path("/r"), "n", 30, Path("/p"), "https://x")) == sorted(ENV_NAMES)
        True
    """
    env = {
        "BOTHY_COMPUTER_DIR": str(request_dir),
        "BOTHY_COMPUTER_NONCE": nonce,
        "BOTHY_COMPUTER_TIMEOUT_MS": str(round(timeout * 1000)),
        "BOTHY_COMPUTER_PINS": str(pin_file),
        "BOTHY_COMPUTER_SERVER": server_url,
    }
    if ca_file:
        env[CA_FILE_ENV] = ca_file
    return env


def _read_request(path: Path) -> bytes:
    """Read at most 64 KiB of the request file at path without following a link (27 10.2).

    Raises:
        OSError: the file is gone, a link or unreadable.
    """
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as file:
        return file.read(64 * 1024)


def _write_private(path: Path, text: str, *, atomic: bool = False) -> None:
    """Write a file of mode ``0600`` (created that way); ``atomic`` renames a temporary file."""
    raw = text.encode("utf-8")
    if atomic:
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(raw)
                file.flush()
                os.fsync(file.fileno())
            Path(tmp).replace(path)
        except BaseException:
            with contextlib.suppress(OSError):
                Path(tmp).unlink()
            raise
        return
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(raw)


@dataclass(frozen=True)
class ComputerRequest:
    """One checked request of C1 (27 10.2 item 2).

    Attributes:
        request_id: The ``<uuid>`` of its file name.
        op: ``list`` or ``open``.
        host_id: The host of an ``open``.
        client_ephemeral_key_hash: The hash of C1's ephemeral key of an ``open``.
        pin_changed: The mark of a replaced pin of an ``open`` (27 10.4).
    """

    request_id: str
    op: str
    host_id: str | None = None
    client_ephemeral_key_hash: str | None = None
    pin_changed: bool = False


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate member")
        out[key] = value
    return out


def parse_request(  # noqa: PLR0911 - one refusal per check of 27 10.2
    request_id: str, raw: bytes, nonce: str
) -> ComputerRequest | None:
    """Check one request file against 27 10.2 item 2 and the run's nonce.

    Args:
        request_id: The ``<uuid>`` of the file name.
        raw: The file's bytes.
        nonce: The run's nonce.

    Returns:
        The request, or ``None`` for a refused one: no JSON object, a duplicate or unknown
        member, ``v`` other than 1, another nonce, an unknown op or a member of the wrong type.
    """
    try:
        body = json.loads(raw, object_pairs_hook=_no_duplicates)
    except (ValueError, UnicodeDecodeError, RecursionError):
        return None
    if not isinstance(body, dict) or body.get("v") != 1 or type(body.get("v")) is not int:
        return None
    given = body.get("nonce")
    if not isinstance(given, str):
        return None
    try:
        same = secrets.compare_digest(given.encode(), nonce.encode())
    except UnicodeEncodeError:  # a lone surrogate JSON allows: never the run's nonce
        return None
    if not same:
        return None
    op = body.get("op")
    if op == "list" and set(body) == {"v", "nonce", "op"}:
        return ComputerRequest(request_id, "list")
    members = {"v", "nonce", "op", "host_id", "client_ephemeral_key_hash", "pin_changed"}
    if op != "open" or set(body) != members:
        return None
    host_id, key_hash, changed = (
        body["host_id"],
        body["client_ephemeral_key_hash"],
        body["pin_changed"],
    )
    if not (isinstance(host_id, str) and isinstance(key_hash, str) and isinstance(changed, bool)):
        return None
    return ComputerRequest(request_id, "open", host_id, key_hash, changed)


def project_result(op: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """Keep exactly the members of 27 12.2 of an answer body, which C1 decodes strictly.

    A member the server adds later must not break C1, so the runtime passes only what the
    contract names.

    Args:
        op: ``list`` or ``open``.
        body: The JSON body of the server's answer.

    Returns:
        ``{"items": [...]}`` for ``list``, the grant for ``open``.

    Raises:
        ValueError: A member of the contract is missing.
    """
    try:
        if op == "list":
            items = body["items"]
            if not isinstance(items, list):
                raise ValueError("items is not a list")
            return {"items": [{k: item[k] for k in _DESKTOP_MEMBERS} for item in items]}
        return {k: body[k] for k in _GRANT_MEMBERS}
    except (KeyError, TypeError):
        raise ValueError("the answer lacks a member of 27 12.2") from None


def answer_of_problem(status: int, code: str, reason: str | None) -> dict[str, Any]:
    """Return the answer of a refusal of the server (27 10.2 item 3).

    Args:
        status: The HTTP status.
        code: The problem code.
        reason: The problem's reason, if any.

    Returns:
        ``{"v": 1, "ok": false, "status", "code", "reason"}``.
    """
    return {"v": 1, "ok": False, "status": status, "code": code, "reason": reason}


Call = Callable[[ComputerRequest], Awaitable[dict[str, Any]]]
"""Calls the server for one request and returns the answer document."""


def server_call(client: Any, bound: Callable[[], contextlib.AbstractContextManager[bool]]) -> Call:
    """Return the call of the two operations through the run's SDK client (27 10.2 item 3).

    The client carries the agent token and signs every request with the DPoP key; inside
    ``bound`` it sends the run's newest invocation token (07 SR9). None of them leaves it.

    Args:
        client: The run's `bothy_sdk.client.Client`.
        bound: The run's binding (`bothy_sdk.runs.RunHandle.bound`).

    Returns:
        The function `RequestFolder` calls.
    """
    from bothy_sdk.errors import ProblemError  # noqa: PLC0415 - keeps the import of this module light
    from bothy_sdk.generated.api.agent_runtime import (  # noqa: PLC0415
        list_computer_desktops,
        open_computer_session,
    )
    from bothy_sdk.generated.models import ComputerSessionOpen  # noqa: PLC0415

    async def call(request: ComputerRequest) -> dict[str, Any]:
        body: ComputerSessionOpen | None = None
        if request.op != "list":
            try:
                body = ComputerSessionOpen(
                    host_id=UUID(str(request.host_id)),
                    client_ephemeral_key_hash=str(request.client_ephemeral_key_hash),
                    pin_changed=request.pin_changed,
                )
            except ValueError:  # a host id that is no UUID: never sent
                return dict(REFUSED_ANSWER)
        try:
            with bound():
                if body is None:
                    response = await client.call_detailed(list_computer_desktops.asyncio_detailed)
                else:
                    response = await client.call_detailed(
                        open_computer_session.asyncio_detailed, body=body
                    )
        except ProblemError as err:
            return answer_of_problem(err.status, err.code, err.reason)
        result = project_result(request.op, json.loads(response.content))
        return {"v": 1, "ok": True, "result": result}

    return call


def _request_id(name: str) -> str | None:
    """The ``<uuid>`` of a request file name, or ``None`` for any other name."""
    if not name.endswith(REQUEST_SUFFIX):
        return None
    stem = name.removesuffix(REQUEST_SUFFIX)
    try:
        canonical = str(UUID(stem))
    except ValueError:
        return None
    return stem if canonical == stem.lower() else None


class RequestFolder:
    """The runtime's side of the request folder of one run (27 10.2).

    `serve` looks for request files every ``poll`` seconds, answers each once in a task of its
    own (so a slow ``open`` does not hold a ``list``), and writes the answer atomically through
    ``<uuid>.answer.json.tmp``. A request whose answer file stands is not taken again: C1 deletes
    the request before the answer (D-CU-05-6). A successful ``open`` leaves the mark
    `OPENED_MARK` in the folder (`opened`), so a runtime that adopts the run knows it too.

    Args:
        folder: The run's request folder (mode ``0700``, created by the runtime).
        nonce: The run's nonce.
        call: Calls the server for a checked request (`server_call`).
        poll: Seconds between two looks into the folder.
        ids: IDs for log lines.
        mark: Returns the content of the mark of an open; ``None`` writes an empty mark.
    """

    def __init__(  # noqa: PLR0913 - the parts of one served folder
        self,
        folder: Path,
        nonce: str,
        call: Call,
        *,
        poll: float,
        ids: Mapping[str, object] | None = None,
        mark: Callable[[], Mapping[str, str]] | None = None,
    ) -> None:
        """Create the service; nothing runs before `serve`."""
        self.folder = folder
        self.mark = mark
        self.nonce = nonce
        self.call = call
        self.poll = poll
        self.ids = dict(ids or {})
        self._taken: set[str] = set()
        self._tasks: set[asyncio.Task[None]] = set()

    @property
    def opened(self) -> bool:
        """Whether a request of this run opened a computer session."""
        return (self.folder / OPENED_MARK).is_file()

    async def serve(self) -> None:
        """Answer requests until cancelled; the tasks of open requests end with it."""
        try:
            while True:
                self.scan()
                await asyncio.sleep(self.poll)
        finally:
            for task in list(self._tasks):
                task.cancel()

    def scan(self) -> None:
        """Start the answer of every new request file of the folder."""
        folder = self.folder
        try:
            names = sorted(entry.name for entry in os.scandir(folder) if entry.is_file())
        except OSError:
            return
        for name in names:
            request_id = _request_id(name)
            if request_id is None or request_id in self._taken:
                continue
            if (folder / f"{request_id}{ANSWER_SUFFIX}").exists():
                continue
            self._taken.add(request_id)
            task = asyncio.ensure_future(self._answer(request_id))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def _answer(self, request_id: str) -> None:
        folder = self.folder
        try:
            raw = await asyncio.to_thread(_read_request, folder / f"{request_id}{REQUEST_SUFFIX}")
        except OSError:
            return  # taken back by C1 meanwhile
        request = parse_request(request_id, raw, self.nonce)
        if request is None:
            _warn("computer_request_refused", **self.ids)
            answer: dict[str, Any] = dict(REFUSED_ANSWER)
        else:
            try:
                answer = await self.call(request)
            except (ValueError, TypeError):
                _warn("computer_answer_malformed", op=request.op, **self.ids)
                answer = dict(FAILED_ANSWER)
            except Exception as err:
                _warn(
                    "computer_request_failed", op=request.op, error=type(err).__name__, **self.ids
                )
                answer = dict(FAILED_ANSWER)
            if request.op == "open" and answer.get("ok") is True:
                content = dict(self.mark()) if self.mark is not None else {}
                try:
                    _write_private(folder / OPENED_MARK, json.dumps(content), atomic=True)
                except OSError:
                    _warn("computer_mark_failed", **self.ids)
            _log(
                "computer_request_answered",
                op=request.op,
                ok=bool(answer.get("ok")),
                status=answer.get("status", 200),
                **self.ids,
            )
        tmp = folder / f"{request_id}{ANSWER_SUFFIX}{TMP_SUFFIX}"
        try:
            _write_private(tmp, json.dumps(answer))
            tmp.replace(folder / f"{request_id}{ANSWER_SUFFIX}")
        except OSError:
            with contextlib.suppress(OSError):
                tmp.unlink()


def _log(event: str, **ids: object) -> None:
    _LOG.info(json.dumps({"event": event, **{k: str(v) for k, v in ids.items()}}))


def _warn(event: str, **ids: object) -> None:
    _LOG.warning(json.dumps({"event": event, **{k: str(v) for k, v in ids.items()}}))
