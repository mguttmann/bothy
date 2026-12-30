# SPDX-License-Identifier: Apache-2.0
"""The files and folders an order takes along (docs/spec/28-cloud-agents.md 20.3).

They are copied when the order is taken, because the originals may change before the launch. A
login or a key never goes along, whatever the caller names: a file named by its path is refused
then, and in a folder it is left out like links, hidden files and packed files. What was left out
stands in `LEFT_OUT`, which the session reads beside the files. The content is looked at for secrets
by the desk, and once more before anything is published (`workrepo`).
"""

from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

__all__ = ["LEFT_OUT", "InputError", "InputLimits", "copy_inputs", "why_not"]

LEFT_OUT = "left-out.txt"
"""The list of what a folder holds and the session does not get; only there when it is not empty."""

_NAME = re.compile(r"[0-9A-Za-z_][0-9A-Za-z._ -]{0,120}")
_PATH_BYTES = 1000
_DEPTH = 20
_SEEN = 20000
_NAMED = 200

_PACKED = (".7z", ".bundle", ".bz2", ".gz", ".jar", ".rar", ".tgz", ".xz", ".zip", ".zst")
_COPY = re.compile(
    r"(~|[. _-](bak|backup|copy|old|orig|save|saved)([ ._-]?[0-9][0-9 ._-]*)?|\.[0-9]+)$"
)
"""What a second copy of a file adds to its name; the name before it says what the file is."""
_MATERIAL = re.compile(
    r"\.(adoc|bash|bat|c|cc|cjs|cpp|cs|css|dart|diff|ex|exs|fish|gif|go|graphql|h|hpp|html|java"
    r"|jpe?g|js|jsx|kt|kts|lua|m|md|mdx|mjs|mm|patch|pdf|php|pl|png|proto|ps1|py|pyi|r|rb|rs|rst"
    r"|scala|scss|sh|sql|svelte|svg|swift|tex|tf|ts|tsx|vue|webp|zsh)$"
)
"""Source code, documents and pictures: a word in their names says only what they are about."""
_LOGIN = re.compile(
    r"\.(env|jks|kdbx|key|keystore|keytab|ovpn|p12|p8|pem|pfx|ppk|tfstate|tfvars)(\.|$)"
    r"|(^|[^a-z0-9])(auth|oauth2?|cookies?|creds?|dotenv|env|envrc|login|pwd)([^a-z]|$)"
    r"|(^|[^a-z0-9])(rclone|wg[0-9]*|wireguard)([^a-z].*)?\.conf(\.|$)"
    r"|credential|secret(?!ar)|token(?!i)|passw|passphrase|api[ ._-]?key|kube[ ._-]?config"
    r"|netrc|npmrc|pypirc|pgpass|id_(rsa|dsa|ecdsa|ed25519)"
)
"""Endings of keys, also in front of another ending, and words that mean a login.

State and values of Terraform and the settings of rclone and WireGuard hold keys as plain text."""
_PRIVATE = {".aws", ".azure", ".docker", ".gnupg", ".kube", ".ssh", "keychains"}
_AGENT = ".hermes"
"""Home of a local agent: its settings, stores and logs hold logins, so only texts may go."""
_AGENT_TEXTS = (".diff", ".md", ".patch", ".py", ".sh", ".txt")


class InputError(ValueError):
    """The files cannot go along; `code` names the reason, the text is one sentence."""

    def __init__(self, code: str, text: str) -> None:
        """Keep the code and the sentence."""
        super().__init__(text)
        self.code = code


@dataclass(frozen=True)
class InputLimits:
    """Most files, bytes of one file and bytes of all."""

    files: int
    file_bytes: int
    total_bytes: int


def why_not(path: Path) -> str:
    """Say why the file `path` never goes along, empty when it may.

    Judged by its name and by where it lies, also behind links in the folders above it. The kind
    of the file goes first: `auth.py` is code, `auth.json` is a login.
    """
    name = _without_copy(path.name.casefold())
    # `clientAuth` holds a word only when divided, `PassWord` only when not.
    divided = _without_copy(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", path.name).casefold())
    login = any(_LOGIN.search(each) for each in (name, divided))
    folders = {part.casefold() for part in (*path.parts[:-1], *path.resolve().parts[:-1])}
    if folders & _PRIVATE or (login and not _MATERIAL.search(name)):
        return "a login or a key"
    if _AGENT in folders and not name.endswith(_AGENT_TEXTS):
        return "from the home of a local agent, of which only texts go"
    if name.endswith(_PACKED):
        return "packed, so nobody can look for secrets in it"
    return ""


def _without_copy(name: str) -> str:
    while (shorter := _COPY.sub("", name)) != name and shorter:
        name = shorter
    return name


def copy_inputs(paths: list[str], folder: Path, limits: InputLimits) -> tuple[str, ...]:
    """Copy files and whole folders into the new folder `folder`.

    Args:
        paths: absolute paths; a folder comes with its own name in front.
        folder: where they go; it must not exist.
        limits: the bounds.

    Returns:
        The names of the copies below `folder`, sorted within each folder.

    Raises:
        InputError: one of them cannot go along; what was copied stays for the caller to remove.
    """
    tops = [Path(path).name.casefold() for path in paths]
    if len(set(tops)) != len(tops) or LEFT_OUT in tops:
        raise InputError("bad_file", "Two files or folders have the same name.")
    folder.mkdir(mode=0o700)
    copy = _Copy(folder, limits)
    for path in paths:
        given = Path(path)
        if not _NAME.fullmatch(given.name) or not given.is_absolute():
            raise InputError("bad_file", "A file name or path is not usable.")
        try:
            is_folder = stat.S_ISDIR(given.lstat().st_mode)
        except (OSError, ValueError):
            raise InputError("bad_file", "A file cannot be read.") from None
        if is_folder:
            copy.tree(given)
        elif reason := why_not(given):
            raise InputError("bad_file", f"{given.name} may not go to the cloud: it is {reason}.")
        else:
            copy.file(given, given.name)
    return copy.done()


class _Copy:
    """One copy with its count."""

    def __init__(self, folder: Path, limits: InputLimits) -> None:
        self._folder, self._limits = folder, limits
        self._names: list[str] = []
        self._left: list[str] = []
        self._bytes = self._seen = 0

    def done(self) -> tuple[str, ...]:
        if self._left:
            lines = self._left[:_NAMED]
            if len(self._left) > _NAMED:
                lines.append(f"and {len(self._left) - _NAMED} more")
            text = "These files are on the host and were not sent:\n" + "\n".join(lines) + "\n"
            (self._folder / LEFT_OUT).write_text(text, encoding="utf-8")
            self._names.append(LEFT_OUT)
        return tuple(self._names)

    def tree(self, top: Path) -> None:
        folders = {part.casefold() for part in top.resolve().parts}
        if folders & _PRIVATE:
            raise InputError("bad_file", f"{top.name} may not go to the cloud: it holds logins.")
        before = len(self._names)
        self._walk(top, top.name, 0)
        if len(self._names) == before:
            raise InputError("bad_file", f"The folder {top.name} has no file that may go along.")

    def _walk(self, folder: Path, name: str, depth: int) -> None:
        try:
            with os.scandir(folder) as found:
                entries = sorted(found, key=lambda entry: entry.name)
        except OSError:
            raise InputError("bad_file", f"The folder {name!a} cannot be read.") from None
        for entry in entries:
            self._seen += 1
            if self._seen > _SEEN:
                raise InputError("file_limit", "A folder has too many entries. Name its parts.")
            inner = f"{name}/{entry.name}"
            if entry.name == ".git":
                continue
            if entry.is_symlink():
                self._leave(inner, "a link")
            elif not _NAME.fullmatch(entry.name) or len(inner) > _PATH_BYTES or depth > _DEPTH:
                self._leave(inner, "hidden, or a name that cannot go along")
            elif entry.is_dir(follow_symlinks=False):
                self._walk(Path(entry.path), inner, depth + 1)
            elif reason := why_not(Path(entry.path)):
                self._leave(inner, reason)
            elif not entry.is_file(follow_symlinks=False):
                self._leave(inner, "no regular file")
            else:
                self.file(Path(entry.path), inner)

    def _leave(self, name: str, reason: str) -> None:
        self._left.append(f"{ascii(name)[1:-1][:300]} ({reason})")

    def file(self, path: Path, name: str) -> None:
        limits = self._limits
        if len(self._names) >= limits.files:
            raise InputError("file_limit", f"An order has at most {limits.files} files.")
        to = self._folder / name
        to.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            # Without waiting: a pipe with nobody at its other end would block the open.
            source = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb")
        except (OSError, ValueError):
            raise InputError("bad_file", "A file cannot be read.") from None
        with (
            source,
            os.fdopen(os.open(to, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out,
        ):
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise InputError("bad_file", "A path is not a regular file.")
            size = 0
            while data := source.read(1 << 20):
                size += len(data)
                if size > limits.file_bytes:
                    most = limits.file_bytes
                    raise InputError("file_limit", f"A file has at most {most} bytes.")
                self._bytes += len(data)
                if self._bytes > limits.total_bytes:
                    most = limits.total_bytes
                    raise InputError("file_limit", f"All files have at most {most} bytes.")
                out.write(data)
        self._names.append(name)
