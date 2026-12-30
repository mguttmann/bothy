# SPDX-License-Identifier: Apache-2.0
"""The work repository: what a cloud session gets and what comes back (28-cloud-agents.md 18).

Interface for the service around it, all of it repeatable after a crash:

- `prepare(order, base, files)` builds the launch folder and returns a `Prepared`: the folder to
  start the client in, its one commit, and the branches to push. The same order gives the same
  answer again; the same ID with other content is a `WorkRepoError`.
- `publish(prepared)` pushes those branches.
- `find_result(entries, order)` finds what the session handed over, `find_saved(entries, order)`
  what it saved without finishing, both in the entries of that session's own transcript. Only a
  commit found there may be imported, or be named to a session that has to restore it.
- `import_result(order, commit, tree)` returns an `Imported` (a checked commit in the local bare
  repository, never checked out) or a `Refused` with a named reason.
- `unverified(order)` lists saved commits when no transcript names one. Every session can write
  them, so they are for the owner's eyes only.
- `set_stop(order, stopped=...)` sets or lifts the stop branch.
- `renew(order)` pushes the branches again that the first `cleanup` took.
- `read_file(commit, path, max_bytes)` reads a file of an imported commit.
- `cleanup(order, work=...)` deletes the branches and folders of an order.

Orders are named by their ID. A `WorkRepoError` says that nothing is decided (git failed, the
work repository cannot be reached): try again later.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import threading
import time
from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from bothy_cloud_service.gitrun import Git, GitError
from bothy_cloud_service.handover import Finished, find_newest, find_result, find_saved
from bothy_cloud_service.launchtree import is_guarded, launch_files
from bothy_cloud_service.process import OUTPUT_MAX
from bothy_cloud_service.resultcheck import Limits, Refusal, RefusedError, check, scan_tip
from bothy_cloud_service.secretscan import Finding, secrets_in
from bothy_cloud_service.store import private_folder, write_private
from bothy_cloud_service.treecount import MalformedError, TooManyError, TreeLimits

__all__ = [
    "Branch",
    "Finding",
    "Finished",
    "Imported",
    "Other",
    "Prepared",
    "Refusal",
    "Refused",
    "SecretFoundError",
    "UnusableBaseError",
    "WorkOrder",
    "WorkRepoError",
    "WorkRepoSettings",
    "WorkRepository",
    "find_newest",
    "find_result",
    "find_saved",
]

_ORDER = re.compile(r"[0-9a-z][0-9a-z-]{6,62}[0-9a-z]")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_PART = r"[0-9A-Za-z_][0-9A-Za-z._ -]{0,120}"
_FILE = re.compile(rf"{_PART}(?:/{_PART})*")
_NAME = re.compile(r"[0-9a-z][0-9a-z._-]{0,62}")
_IMPORT = ".import-"
_SCANS_KEPT = 100
# One fixed author and time: the same order then always gives the same commits.
_AUTHOR = {
    f"GIT_{role}_{name}": value
    for role in ("AUTHOR", "COMMITTER")
    for name, value in (
        ("NAME", "Cloud service"),
        ("EMAIL", "cloud-service@example.com"),
        ("DATE", "2026-01-01T00:00:00Z"),
    )
}


class WorkRepoError(Exception):
    """A step could not be done; nothing is decided by it."""


class SecretFoundError(ValueError):
    """An order holds a secret, so it is not prepared. The text names place and kind only."""


class UnusableBaseError(ValueError):
    """The base has more or longer paths than any result may have, or is not as git writes it."""


@dataclass(frozen=True)
class WorkRepoSettings:
    """Where the work repository is and what may pass through it.

    Attributes:
        host_url: its address for this host, which may write every branch.
        session_url: its https address for the sessions, whose token may write below `work/`.
        repository: local bare repository that keeps bases and checked results.
        folder: private folder for the launch folders and the records of the orders.
        rules_file: working rules of the operator, put into every launch tree.
        ssh_key: key of the host for `host_url`, None when the address needs none.
        git: absolute path of git.
        file_max_bytes: `cloud.file_max_bytes`.
        result_max_bytes: `cloud.result_max_bytes`, all new files of one result.
        result_max_commits: `cloud.result_max_commits`.
        result_max_entries: `cloud.result_max_entries`, files and folders of one commit.
        result_max_changes: `cloud.result_max_changes`, changed paths of all commits together.
        result_max_trees: `cloud.result_max_trees`, different folders that are read.
        result_max_tree_bytes: `cloud.result_max_tree_bytes`, their size together.
        result_max_path_bytes: `cloud.result_max_path_bytes`, length of all paths of one commit,
            and of all changed paths of all commits.
        result_check_timeout: `cloud.result_check_timeout` in seconds, for the whole check of a
            fetched result or a base.
        git_timeout: `cloud.git_timeout` in seconds, for one git call.
        stop_check_interval: `cloud.stop_check_interval` in seconds.
    """

    host_url: str
    session_url: str
    repository: Path
    folder: Path
    rules_file: Path
    ssh_key: Path | None = None
    git: Path = Path("/usr/bin/git")
    file_max_bytes: int = 99614720
    result_max_bytes: int = 536870912
    result_max_commits: int = 500
    result_max_entries: int = 1000000
    result_max_changes: int = 200000
    result_max_trees: int = 100000
    result_max_tree_bytes: int = 33554432
    result_max_path_bytes: int = 33554432
    result_check_timeout: float = 600.0
    git_timeout: float = 600.0
    stop_check_interval: float = 60.0


@dataclass(frozen=True)
class Other:
    """A further repository of an order: its name, where it is, and the commit to lay out."""

    name: str
    source: str
    commit: str


@dataclass(frozen=True)
class WorkOrder:
    """What one session shall do.

    Attributes:
        id: 8 to 64 lower case letters, digits and dashes, unique for ever.
        text: the order, as long as needed.
        source: path or address of the target repository that holds the base commit.
        others: further repositories. What a session changes there comes back as patch files.
    """

    id: str
    text: str
    source: str
    others: tuple[Other, ...] = ()


@dataclass(frozen=True)
class Branch:
    """A branch of the work repository and the commit it shall have."""

    name: str
    commit: str


@dataclass(frozen=True)
class Prepared:
    """An order that is ready to be pushed and launched.

    Attributes:
        order: its ID.
        base: the commit the work starts from.
        folder: where the client is started: a repository that holds only `launch_commit`.
        launch_commit: the one commit of that repository.
        branches: what must be in the work repository before the launch.
        secrets: where the base commit itself holds something that looks like a secret; the
            sessions will read it. The history before the base is pushed too and is not scanned.
    """

    order: str
    base: str
    folder: Path
    launch_commit: str
    branches: tuple[Branch, ...]
    secrets: tuple[Finding, ...]


@dataclass(frozen=True)
class Imported:
    """A checked commit in the local bare repository.

    Attributes:
        order: the order it belongs to.
        commit: its ID.
        tree: its tree.
        ref: the reference that keeps it in `WorkRepoSettings.repository`.
        paths: what differs from the base.
        review: changed paths of any of its commits that steer agents, hooks or automation; the
            owner must see them.
        known_secrets: secrets that changed files already held in the base at the same path.
        session_links: its commits whose text links a cloud session; they are taken as they are.
        session_files: its changed files that do so.
    """

    order: str
    commit: str
    tree: str
    ref: str
    paths: tuple[str, ...]
    review: tuple[str, ...]
    known_secrets: tuple[Finding, ...]
    session_links: tuple[str, ...] = ()
    session_files: tuple[str, ...] = ()

    @property
    def workflows(self) -> tuple[str, ...]:
        """Changed files of the automation.

        Such a branch goes to a repository with Actions on only after the owner's explicit word.
        """
        folders = (".github/workflows/", ".github/actions/")
        return tuple(path for path in self.review if path.casefold().startswith(folders))


@dataclass(frozen=True)
class Refused:
    """A commit that was not taken, with the reason and a sentence without any secret."""

    order: str
    commit: str
    reason: Refusal
    detail: str


class WorkRepository:
    """The work repository as the host sees it."""

    def __init__(self, settings: WorkRepoSettings) -> None:
        """Create the local folders; nothing is sent.

        Only one instance may work in `settings.folder` at a time.
        """
        self._settings = settings
        most = max(OUTPUT_MAX, 2 * settings.file_max_bytes)
        self._git = Git(settings.git, settings.ssh_key, settings.git_timeout, 10.0, most)
        self._limits = Limits(
            settings.file_max_bytes,
            settings.result_max_bytes,
            settings.result_max_commits,
            TreeLimits(
                settings.result_max_entries,
                settings.result_max_changes,
                settings.result_max_trees,
                settings.result_max_tree_bytes,
                settings.result_max_path_bytes,
            ),
        )
        self._scans: OrderedDict[str, tuple[Finding, ...]] = OrderedDict()
        self._scanning = threading.Lock()
        self._folder = private_folder(settings.folder)
        for left in self._folder.glob(f"{_IMPORT}*"):  # a crash cut off an import
            shutil.rmtree(left)
        self._bare = self.repository = settings.repository
        if not (self._bare / "HEAD").exists():
            private_folder(self._bare)
            self._call(self._bare, "init", "--quiet", "--bare", "--template=", ".")

    def prepare(self, order: WorkOrder, base: str, files: Mapping[str, Path]) -> Prepared:
        """Build the launch folder of `order` and fetch its base commit.

        Args:
            order: the order.
            base: full commit ID in `order.source`.
            files: file name to local file, for the input of the session.

        Raises:
            SecretFoundError: the order text, the rules or a file holds a secret.
            UnusableBaseError: the base has too many or too long paths, or a folder is not as git
                writes it.
            ValueError: an ID, a file name or the order text is not usable.
            WorkRepoError: git failed, a file is too large, or the ID belongs to other content.
        """
        folder = self._place(order.id)
        commits = [base, *(other.commit for other in order.others)]
        if not all(_COMMIT.fullmatch(commit) for commit in commits):
            raise ValueError("the base is not a full commit ID")
        if not order.text.strip():
            raise ValueError("the order has no text")
        folders = [other.name for other in order.others]
        if len(set(folders)) != len(folders) or not all(map(_NAME.fullmatch, folders)):
            raise ValueError("a further repository has no usable name or stands twice")
        names = [name.casefold() for name in files]
        if len(set(names)) != len(names) or not all(_FILE.fullmatch(name) for name in files):
            raise ValueError("a file name of the order is not usable or stands twice")
        for name, path in files.items():
            if path.stat().st_size > self._settings.file_max_bytes:
                raise WorkRepoError(f"{name} is larger than an order may hold")
        rules = self._settings.rules_file.read_text(encoding="utf-8")
        _refuse_secrets(order.text, rules, files)
        digest = _digest(order, base, files)
        record = folder / "prepared.json"
        if record.exists():
            if json.loads(record.read_text(encoding="utf-8"))["digest"] != digest:
                raise WorkRepoError(f"the order {order.id} exists with other content")
            if is_guarded(folder / "launch"):
                return self._prepared(order.id)
        if folder.exists():  # a crash cut off the last try, or another version made it
            shutil.rmtree(folder)
        private_folder(folder)
        own = f"refs/bothy/orders/{order.id}"
        self._call(self._bare, "fetch", "--quiet", "--no-tags", order.source, f"+{base}:{own}/base")
        found = self._scan(base)
        branches = [Branch(f"base/{order.id}", base)]
        described_input: dict[str, object] | None = None
        if files:
            contents = {name: path.read_bytes() for name, path in files.items()}
            commit = self._commit(folder / "input", contents, f"input of {order.id}")
            self._call(
                self._bare, "fetch", "--quiet", str(folder / "input"), f"+{commit}:{own}/input"
            )
            shutil.rmtree(folder / "input")
            branches.append(Branch(f"input/{order.id}", commit))
            described_input = {"commit": commit, "names": sorted(files)}
        for other in order.others:
            place = f"+{other.commit}:{own}/other/{other.name}"
            self._call(self._bare, "fetch", "--quiet", "--no-tags", other.source, place)
            found += tuple(
                replace(finding, path=f"others/{other.name}/{finding.path}")
                for finding in self._scan(other.commit)
            )
            branches.append(Branch(f"other/{order.id}/{other.name}", other.commit))
        described = {
            "order": order.id,
            "work_url": self._settings.session_url,
            "base": base,
            "input": described_input,
            "others": [{"name": other.name, "base": other.commit} for other in order.others],
            "stop_check_interval": self._settings.stop_check_interval,
            "file_max_bytes": self._settings.file_max_bytes,
        }
        tree = launch_files(described, order.text, rules)
        launch = self._commit(folder / "launch", tree, f"launch of {order.id}")
        write_private(
            record,
            {
                "digest": digest,
                "base": base,
                "launch_commit": launch,
                "branches": [asdict(branch) for branch in branches],
                "secrets": [asdict(finding) for finding in found],
            },
        )
        return self._prepared(order.id)

    def publish(self, prepared: Prepared) -> None:
        """Push the branches of `prepared`; a repeat changes nothing.

        Raises:
            WorkRepoError: they are not all there.
        """
        wanted = [f"{branch.commit}:refs/heads/{branch.name}" for branch in prepared.branches]
        self._call(self._bare, "push", "--quiet", "--atomic", self._settings.host_url, *wanted)

    def renew(self, order: str) -> None:
        """Push the branches of `order` again, for a machine that is rebuilt after `cleanup`.

        Raises:
            ValueError: the order was not prepared here.
            WorkRepoError: they are not all there.
        """
        self.publish(self._prepared(order))

    def import_result(self, order: str, commit: str, tree: str | None = None) -> Imported | Refused:
        """Fetch `commit` from the branches of `order`, check it, and keep it if it is allowed.

        It is fetched into a repository that is thrown away, so a refused commit never lies in
        the local bare repository.

        Args:
            order: ID of the order.
            commit: what the transcript of its session names.
            tree: the tree named beside it, compared when given.

        Raises:
            ValueError: the order was not prepared here.
            WorkRepoError: the work repository cannot be read; nothing is decided.
        """
        prepared = self._prepared(order)
        if not _COMMIT.fullmatch(commit):
            return Refused(order, commit[:64], Refusal.BAD_ID, "it is not a full commit ID")
        work = f"refs/heads/work/{order}"
        there = self._listed(f"{work}/result/{commit}", f"{work}/wip/{commit}")
        branch = next((name for name, found in there.items() if found == commit), None)
        if branch is None:
            detail = "no branch of this order holds it"
            return Refused(order, commit, Refusal.FOREIGN_COMMIT, detail)
        kept = f"refs/bothy/results/{order}/{commit}"
        with tempfile.TemporaryDirectory(dir=self._folder, prefix=_IMPORT) as name:
            scratch = self._scratch(Path(name))
            try:
                self._fetch_checked(scratch, f"{branch}:refs/heads/result", order, commit)
                named = self._git.line(scratch, "rev-parse", f"{commit}^{{tree}}")
                if tree not in (None, named):
                    raise RefusedError(Refusal.WRONG_TREE, "the transcript names another tree")
                changes = check(self._timed(), scratch, prepared.base, commit, self._limits)
            except RefusedError as refused:
                return Refused(order, commit, refused.reason, refused.detail)
            except GitError as error:
                raise WorkRepoError(str(error)) from error
            self._call(
                self._bare, "fetch", "--quiet", "--no-tags", str(scratch), f"+{commit}:{kept}"
            )
        return Imported(
            *(order, commit, named, kept),
            *(changes.paths, changes.review, changes.known_secrets),
            *(changes.session_links, changes.session_files),
        )

    def read_file(self, commit: str, path: str, max_bytes: int) -> bytes | None:
        """Read one file of an imported commit, None when there is no regular file at `path`.

        Raises:
            ValueError: it is larger than `max_bytes`.
            WorkRepoError: git failed.
        """
        listed = self._call(self._bare, "ls-tree", "--full-tree", commit, "--", path)
        meta, _, name = listed.partition("\t")
        if name != path or not meta.startswith("100"):
            return None
        blob = meta.split(" ")[2]
        try:
            if self._git.sizes(self._bare, [blob])[blob] > max_bytes:
                raise ValueError(f"{path} is larger than {max_bytes} bytes")
            return self._git.bytes(self._bare, "cat-file", "blob", blob)
        except GitError as error:
            raise WorkRepoError(str(error)) from error

    def unverified(self, order: str) -> tuple[str, ...]:
        """List the commits that some session saved below `order`; nothing is fetched.

        Raises:
            WorkRepoError: the work repository cannot be read.
        """
        self._place(order)
        place = f"refs/heads/work/{order}/wip/"
        found = self._listed(place).items()
        return tuple(sorted(commit for name, commit in found if name == place + commit))

    def set_stop(self, order: str, *, stopped: bool) -> None:
        """Set or lift the stop branch, which the session looks at while it works.

        Raises:
            WorkRepoError: the work repository did not take it.
        """
        self._place(order)
        ref = f"refs/heads/stop/{order}"
        if not stopped:
            self._delete(self._listed(ref))
            return
        tree = self._call(self._bare, "hash-object", "-t", "tree", "-w", "/dev/null")
        commit = self._call(self._bare, "commit-tree", "-m", "stop", tree, author=True)
        self._call(self._bare, "push", "--quiet", self._settings.host_url, f"{commit}:{ref}")

    def cleanup(self, order: str, *, work: bool = False) -> None:
        """Delete what the order no longer needs; a repeat changes nothing.

        Args:
            order: ID of the order.
            work: False once the order has ended: what the host pushed for it but the stop branch,
                and the launch folder.
                True once its results are no longer needed: also its work branches, its stop
                branch, the checked results and its record.

        Raises:
            WorkRepoError: the work repository did not delete them.
        """
        folder = self._place(order)
        heads, own = "refs/heads", f"refs/bothy/orders/{order}"
        pushed = (f"{heads}/base/{order}", f"{heads}/input/{order}", f"{heads}/other/{order}/")
        self._delete(self._listed(*pushed))
        self._forget(f"{own}/input")
        if (folder / "launch").exists():
            shutil.rmtree(folder / "launch")
        if work:
            self._delete(self._listed(f"{heads}/work/{order}/", f"{heads}/stop/{order}"))
            self._forget(own, f"refs/bothy/results/{order}")
            if folder.exists():
                shutil.rmtree(folder)

    # below the interface

    def _place(self, order: str) -> Path:
        """The folder of an order; its ID is a part of paths and branches."""
        if not _ORDER.fullmatch(order):
            raise ValueError("the order ID is not usable")
        return self._folder / order

    def _prepared(self, order: str) -> Prepared:
        folder = self._place(order)
        try:
            data = json.loads((folder / "prepared.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise ValueError(f"the order {order} is not prepared") from None
        branches = tuple(Branch(**branch) for branch in data["branches"])
        secrets = tuple(Finding(**finding) for finding in data["secrets"])
        launch = data["launch_commit"]
        return Prepared(order, data["base"], folder / "launch", launch, branches, secrets)

    def _scan(self, base: str) -> tuple[Finding, ...]:
        """The secrets in the base, read once per commit and one base at a time.

        The ID of a commit names its whole content, and rules and limits stay the same while this
        process runs. So the answer is kept in memory only: a new version of the scan asks anew.
        """
        with self._scanning:
            found = self._scans.get(base)
            if found is None:
                try:
                    found = scan_tip(self._timed(), self._bare, base, self._limits)
                except TooManyError as error:
                    text = f"the size of the base is not usable: {error}"
                    raise UnusableBaseError(text) from error
                except MalformedError as error:
                    raise UnusableBaseError(f"the base is not usable: {error}") from error
                except GitError as error:
                    raise WorkRepoError(str(error)) from error
                self._scans[base] = found
                if len(self._scans) > _SCANS_KEPT:
                    self._scans.popitem(last=False)
            return found

    def _timed(self) -> Git:
        """Git with one deadline for a whole check that starts now."""
        return replace(self._git, until=time.monotonic() + self._settings.result_check_timeout)

    def _call(self, folder: Path, *arguments: str, author: bool = False) -> str:
        try:
            return self._git.line(folder, *arguments, extra=_AUTHOR if author else None)
        except GitError as error:
            raise WorkRepoError(str(error)) from error

    def _commit(self, folder: Path, files: Mapping[str, bytes], text: str) -> str:
        """Make a repository in `folder` that holds one commit with `files` and nothing else."""
        private_folder(folder)
        for name, content in files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self._call(folder, "init", "--quiet", "--initial-branch=main", "--template=", ".")
        self._call(folder, "add", "--all", "--force", ".")
        self._call(folder, "commit", "--quiet", "-m", text, author=True)
        return self._call(folder, "rev-parse", "HEAD")

    def _scratch(self, folder: Path) -> Path:
        """An empty bare repository that sees the objects of the local one and adds none to it."""
        self._call(folder, "init", "--quiet", "--bare", "--template=", ".")
        info = folder / "objects" / "info"
        info.mkdir(parents=True, exist_ok=True)
        objects = (self._bare / "objects").resolve()
        (info / "alternates").write_text(f"{objects}\n", encoding="utf-8")
        return folder

    def _fetch_checked(self, scratch: Path, refs: str, order: str, commit: str) -> None:
        """Fetch with git's own check of every object, which refuses names like `.git`."""
        ended = self._git.ended(
            scratch,
            [
                *("-c", "fetch.fsckObjects=true"),
                *("fetch", "--quiet", "--no-tags", self._settings.host_url, refs),
            ],
        )
        if "fsck error" in ended.errors:
            raise RefusedError(Refusal.MALFORMED, ended.errors.strip().splitlines()[0][:300])
        if ended.code != 0:
            what = f"{commit} of {order} cannot be fetched"
            raise WorkRepoError(f"{what}: {ended.errors.strip()[-300:]}")

    def _listed(self, *starts: str) -> dict[str, str]:
        """Branches of the work repository: exact names, or all below a name ending in a slash."""
        patterns = [f"{start}*" if start.endswith("/") else start for start in starts]
        lines = self._call(self._bare, "ls-remote", self._settings.host_url, *patterns)
        found = {}
        for line in lines.splitlines():
            commit, _, name = line.partition("\t")
            if any(
                name == start or (start[-1] == "/" and name.startswith(start)) for start in starts
            ):
                found[name] = commit
        return found

    def _delete(self, branches: Mapping[str, str]) -> None:
        if branches:
            gone = [f":{name}" for name in branches]
            self._call(self._bare, "push", "--quiet", self._settings.host_url, *gone)

    def _forget(self, *starts: str) -> None:
        """Delete local references at or below the given names."""
        names = self._call(self._bare, "for-each-ref", "--format=%(refname)", *starts)
        for name in names.splitlines():
            self._call(self._bare, "update-ref", "-d", name)


def _refuse_secrets(text: str, rules: str, files: Mapping[str, Path]) -> None:
    """Refuse to publish a secret, before anything of the order is written."""
    parts = {"the order text": text.encode(), "the working rules": rules.encode()}
    for place, data in parts.items():
        _refuse_secret(place, data)
    for name, path in files.items():
        _refuse_secret("a file name", name.encode())
        _refuse_secret(f"the file {name}", path.read_bytes())


def _refuse_secret(place: str, data: bytes) -> None:
    for kind in secrets_in(data).values():
        raise SecretFoundError(f"{kind} in {place}")


def _digest(order: WorkOrder, base: str, files: Mapping[str, Path]) -> str:
    """What makes two orders the same: their text, their base and the content of their files."""
    parts = [order.id, order.text, base]
    parts += [part for other in order.others for part in ("other", other.name, other.commit)]
    for name in sorted(files):
        with files[name].open("rb") as data:
            parts += [name, hashlib.file_digest(data, "sha256").hexdigest()]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()
