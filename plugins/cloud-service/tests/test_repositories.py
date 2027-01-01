# SPDX-License-Identifier: Apache-2.0
"""Repositories that an order names and the configuration does not (28-cloud-agents.md 20.3)."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fakes import Service
from test_desk import refused
from test_workrepo import FAKE

from bothy_cloud_service import journal
from bothy_cloud_service.config import ConfigError, load_config
from bothy_cloud_service.desk import RequestRefusedError
from bothy_cloud_service.repositories import Repositories

COMMAND = """#!{python} -I
import json, os, pathlib, sys, time
folder = pathlib.Path({folder!r})
with open(folder / "calls", "a") as calls:
    print(json.dumps([sys.argv[1:], dict(os.environ), sys.stdin.read()]), file=calls)
plan = json.loads((folder / "plan").read_text())
while plan.get("wait") and not (folder / "go").exists():
    time.sleep(0.01)
print(plan["out"], end="")
sys.exit(plan.get("code", 0))
"""


class Finder:
    """The command of the operator: a plan that the test writes and a record of its calls."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder / "finder"
        self.folder.mkdir()
        self.command = self.folder / "find"
        self.command.write_text(COMMAND.format(python=sys.executable, folder=str(self.folder)))
        self.command.chmod(0o755)

    def plan(self, out: object, code: int = 0, *, wait: bool = False) -> None:
        text = out if isinstance(out, str) else json.dumps(out)
        (self.folder / "plan").write_text(json.dumps({"out": text, "code": code, "wait": wait}))

    def finds(self, name: str, path: Path, *, wait: bool = False) -> None:
        self.plan({"name": name, "path": str(path)}, wait=wait)

    def go(self) -> None:
        (self.folder / "go").touch()

    def calls(self) -> list[Any]:
        path = self.folder / "calls"
        return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []

    def asked(self) -> list[str]:
        return [arguments[0] for arguments, _, _ in self.calls()]


@pytest.fixture
def finder(tmp_path: Path) -> Iterator[Finder]:
    found = Finder(tmp_path)
    yield found
    found.go()  # a search that still waits ends with the test


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, finder: Finder) -> Service:
    made = Service(tmp_path, monkeypatch)
    made.config = replace(made.config, repository_command=str(finder.command))
    made.restart()
    return made


def clone(service: Service, name: str) -> Path:
    path = service.folder / name
    subprocess.run(["/bin/cp", "-R", str(service.folder / "source"), str(path)], check=True)
    return path


def patience(service: Service, wait: float, limit: float = 60.0) -> None:
    """Other times than those of the product, for one process of the service."""
    service.restart(Repositories(service.config, wait=wait, limit=limit))


def words(service: Service, **more: Any) -> tuple[str, str]:
    with pytest.raises(RequestRefusedError) as caught:
        service.start(**more)
    return caught.value.code, str(caught.value)


def until(reached: Any) -> None:
    end = time.monotonic() + 20
    while not reached():
        assert time.monotonic() < end
        time.sleep(0.01)


# CA-T168
def test_an_unknown_repository_is_taken_and_ordered_in_one_call(
    service: Service, finder: Finder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FOREIGN", "x")
    path = clone(service, "website")
    finder.finds("website", path)
    order = service.start(repository="Alex-Website")
    assert service.order(order).repository == "website"
    [(arguments, environment, given)] = finder.calls()
    assert (arguments, given) == (["Alex-Website"], "")
    assert "FOREIGN" not in environment
    assert {"PATH", "HOME"} <= set(environment)
    service.finish(order)
    [(prepared, _, _)] = service.work.prepared
    assert prepared.source == str(path)


# CA-T168
def test_every_name_of_a_known_repository_is_searched_once(
    service: Service, finder: Finder, tmp_path: Path
) -> None:
    path = clone(service, "website")
    finder.finds("website", path)
    (tmp_path / "link").symlink_to(path)
    service.start(repository="alex-website")
    known = ("alex-website", "Alex-Website", "website", "WEBSITE", str(path), f"{path}/")
    for asked in (*known, str(tmp_path / "link")):
        assert service.order(service.start(repository=asked)).repository == "website"
    for asked in ("example", "Example", str(tmp_path / "source")):
        assert service.order(service.start(repository=asked)).repository == "example"
    assert finder.asked() == ["alex-website"]


def taken(service: Service, asked: Path | str) -> str:
    """The repository of an order that names `asked`."""
    return service.order(service.start(repository=str(asked))).repository


def replaced(service: Service, path: Path) -> None:
    """Another clone at the same path; both are there for a moment, so no inode is used again."""
    new = clone(service, "new")
    path.rename(service.folder / "old")
    new.rename(path)


# CA-T172
def test_a_link_that_leads_elsewhere_names_the_other_clone(
    service: Service, finder: Finder, tmp_path: Path
) -> None:
    first, second, link = clone(service, "a"), clone(service, "b"), tmp_path / "work"
    link.symlink_to(first)
    finder.finds("a", first)
    assert taken(service, link) == "a"
    link.unlink()
    link.symlink_to(second)
    finder.finds("b", second)
    assert taken(service, link) == "b"
    service.restart()
    assert taken(service, link) == "b"
    assert finder.asked() == [str(first), str(second)]


# CA-T172
def test_a_clone_in_place_of_a_worktree_is_another_repository(
    service: Service, finder: Finder
) -> None:
    patience(service, wait=20.0)
    first, tree = clone(service, "a"), service.folder / "tree"
    git = ["/usr/bin/git", "-C", str(first), "worktree"]
    subprocess.run([*git, "add", "-q", "--detach", str(tree)], check=True)
    finder.finds("a", first)
    assert taken(service, tree) == "a"
    # Once more, and the caller leaves before the search is over: its outcome is kept.
    patience(service, wait=0.2)
    finder.finds("a", first, wait=True)
    assert words(service, repository=str(tree))[0] == "repository_checking"
    finder.go()
    until(lambda: all(search.done.is_set() for search in service.repositories._searches.values()))
    service.repositories.wait = 20.0
    tree.rename(service.folder / "gone")
    clone(service, "tree")
    finder.finds("b", tree)
    assert taken(service, tree) == "b"


# CA-T172
def test_a_path_that_changes_during_its_search_is_searched_again(
    service: Service, finder: Finder
) -> None:
    path = clone(service, "a")
    finder.finds("a", path, wait=True)
    with ThreadPoolExecutor(1) as pool:
        asking = pool.submit(words, service, repository=str(path))
        until(finder.calls)
        replaced(service, path)
        finder.go()
        assert asking.result(20)[0] == "repository_check_failed"
    assert service.orders.all() == []


# CA-T172
def test_links_are_followed_before_a_step_up(
    service: Service, finder: Finder, tmp_path: Path
) -> None:
    near = clone(service, "a")
    (tmp_path / "far" / "deep").mkdir(parents=True)
    far = clone(service, "b").rename(tmp_path / "far" / "a")
    (tmp_path / "lnk").symlink_to(tmp_path / "far" / "deep")
    finder.finds("a", near)
    assert taken(service, near) == "a"
    finder.finds("b", far)
    assert taken(service, f"{tmp_path}/lnk/../a") == "b"


# CA-T172
def test_a_clone_that_was_replaced_is_searched_again(service: Service, finder: Finder) -> None:
    path = clone(service, "website")
    finder.finds("website", path)
    assert taken(service, "alex-website") == "website"
    replaced(service, path)
    finder.plan({"refused": "It may hold a credential."}, 3)
    for asked in ("alex-website", "website", str(path)):
        assert words(service, repository=asked)[0] == "unknown_repository"
    finder.finds("other", path)
    assert taken(service, path) == "other"
    finder.plan({"refused": "No clone was found."}, 3)
    assert words(service, repository="alex-website")[0] == "unknown_repository"


# CA-T172
def test_a_bare_clone_has_a_mark_too(service: Service, finder: Finder) -> None:
    path, new = service.folder / "x.git", service.folder / "y.git"
    for bare in (path, new):
        git = ["/usr/bin/git", "clone", "-q", "--bare", str(service.folder / "source"), str(bare)]
        subprocess.run(git, check=True)
    finder.finds("website", path)
    assert [taken(service, "website") for _ in range(2)] == ["website"] * 2
    assert len(finder.calls()) == 1
    path.rename(service.folder / "old.git")
    new.rename(path)
    taken(service, "website")
    assert len(finder.calls()) == 2


# CA-T172
def test_a_clone_with_the_inode_of_a_removed_one_is_searched_again(
    service: Service, finder: Finder
) -> None:
    path = clone(service, "website")
    written = path / ".git" / "description"
    written.write_text("one")
    finder.finds("website", path)
    assert [taken(service, "website") for _ in range(2)] == ["website"] * 2
    assert len(finder.calls()) == 1
    os.utime(written, (1, 1))  # the same folder, as for a file system that uses inodes again
    taken(service, "website")
    assert len(finder.calls()) == 2


# CA-T168
def test_paths_that_are_searched_one_after_the_other_come_to_an_end(
    service: Service, finder: Finder
) -> None:
    first = clone(service, "a")
    trees = [service.folder / f"tree-{count}" for count in range(3)]
    for tree in trees:
        git = ["/usr/bin/git", "-C", str(first), "worktree", "add", "-q", "--detach", str(tree)]
        subprocess.run(git, check=True)
    finder.finds("a", first)
    for _ in range(2):
        assert [taken(service, tree) for tree in trees] == ["a"] * 3
    assert finder.asked() == [str(tree) for tree in trees]


# CA-T172
def test_an_order_that_waits_never_gets_the_clone_that_came_instead(
    service: Service, finder: Finder
) -> None:
    path = clone(service, "website")
    finder.finds("website", path)
    order = service.start(repository="website")
    replaced(service, path)
    service.finish(order)
    assert service.state(order) == "not_prepared"
    assert service.work.prepared == []


# CA-T172
def test_a_store_without_marks_is_searched_again(service: Service, finder: Finder) -> None:
    path = clone(service, "website")
    old = {"taken": {"website": str(path)}, "aliases": {"/work": str(path), "x": str(path)}}
    (service.config.state_dir / "repositories.json").write_text(json.dumps(old))
    service.restart()
    finder.finds("website", path)
    for asked in ("website", "x", "/work"):
        assert taken(service, asked) == "website"
    assert finder.asked() == ["website", "x", "/work"]


# CA-T168
def test_another_name_of_a_configured_repository_gives_the_configured_name(
    service: Service, finder: Finder
) -> None:
    finder.finds("source", service.folder / "source")
    for _ in range(2):
        order = service.start(repository="alex-example")
        assert service.order(order).repository == "example"
    service.restart()
    service.start(repository="alex-example")
    assert finder.asked() == ["alex-example"]
    assert set(service.repositories.known()) == {"example"}


# CA-T168
def test_a_restart_keeps_what_was_taken(service: Service, finder: Finder) -> None:
    finder.finds("website", clone(service, "website"))
    order = service.start(repository="alex-website")
    service.restart()
    service.start(repository="alex-website")
    service.start(repository="website")
    assert len(finder.calls()) == 1
    service.finish(order)
    file = service.config.state_dir / "repositories.json"
    assert file.stat().st_mode & 0o777 == 0o600
    for count, broken in enumerate(('{"taken": 3}', "[" * 100000), start=2):
        file.write_text(broken)
        service.restart()  # a broken file costs a new search, never the start
        service.start(repository="website")
        assert len(finder.calls()) == count


# CA-T168
def test_a_clone_that_moved_is_searched_again(service: Service, finder: Finder) -> None:
    path = clone(service, "website")
    finder.finds("website", path)
    service.start(repository="website")
    moved = path.rename(service.folder / "moved")
    finder.finds("website", moved)
    service.start(repository="website")
    assert service.repositories.known()["website"] == moved


# CA-T169
def test_a_slow_search_goes_on_and_holds_up_nobody(service: Service, finder: Finder) -> None:
    patience(service, wait=0.3)
    finder.finds("website", clone(service, "website"), wait=True)
    code, text = words(service, repository="website", key="k")
    assert code == "repository_checking"
    for part in ("no permission", "same call again in about a minute", "not do the work on this"):
        assert part in text
    assert len(text) <= 300  # what an older caller shows of it
    assert service.orders.all() == []
    assert service.desk.health()["starts"] == {"blocked": None, "runs": {}}
    patience_over = threading.Event()

    def ask_again() -> str:
        try:
            return words(service, repository="website", key="k")[0]
        finally:
            patience_over.set()

    with ThreadPoolExecutor(1) as pool:
        waiting = pool.submit(ask_again)
        other = service.start()
        assert service.desk.status(order=other)["order"] == other
        assert not patience_over.is_set()  # answered while the other request waited
        assert waiting.result(20) == "repository_checking"
    finder.go()
    until(lambda: "website" in service.repositories.known())
    order = service.start(repository="website", key="k")
    assert service.order(order).repository == "website"
    assert len(finder.calls()) == 1


# CA-T169
def test_two_calls_at_once_give_one_search(service: Service, finder: Finder) -> None:
    finder.finds("website", clone(service, "website"), wait=True)
    with ThreadPoolExecutor(2) as pool:
        orders = [pool.submit(service.start, repository=x) for x in ("website", "Website")]
        until(finder.calls)
        time.sleep(0.2)
        finder.go()
        names = {order.result(20) for order in orders}
    assert len(names) == 2
    assert len(finder.calls()) == 1


# CA-T170
def test_the_command_refuses(service: Service, finder: Finder) -> None:
    finder.plan({"refused": "No clone of this name was found."}, 3)
    code, text = words(service, repository="missing")
    assert code == "unknown_repository"
    assert text == "No clone of this name was found. Known are: example."
    assert refused(service, service.start, repository="missing") == code
    assert len(finder.calls()) == 2  # a refusal is not kept
    # No way around the cloud: the hook of the runner lets no local agent pass for it.
    assert service.desk.health()["starts"] == {"blocked": None, "runs": {}}
    finder.plan({"refused": f"The history holds {FAKE}."}, 3)
    code, text = words(service, repository="missing")
    assert code == "unknown_repository"
    assert FAKE not in text
    finder.plan({"refused": f"{FAKE[:12]}\0{FAKE[12:]}"}, 3)  # whole only without the NUL
    assert FAKE not in words(service, repository="missing")[1]
    finder.plan({"refused": "x\n" * 5000}, 3)
    assert len(words(service, repository="missing")[1]) < 400


# CA-T170
def test_a_refusal_after_the_caller_left_is_told_to_the_next_call(
    service: Service, finder: Finder
) -> None:
    patience(service, wait=0.2)
    finder.plan({"refused": "It may hold a credential."}, 3, wait=True)
    assert words(service, repository="website")[0] == "repository_checking"
    finder.go()
    until(lambda: all(search.done.is_set() for search in service.repositories._searches.values()))
    assert words(service, repository="website")[0] == "unknown_repository"
    assert len(finder.calls()) == 1


# CA-T170
def test_a_clone_that_went_before_the_next_call_is_searched_again(
    service: Service, finder: Finder
) -> None:
    patience(service, wait=0.2)
    path = clone(service, "website")
    finder.finds("website", path, wait=True)
    assert words(service, repository="alex-website")[0] == "repository_checking"
    finder.go()
    until(lambda: all(search.done.is_set() for search in service.repositories._searches.values()))
    service.repositories.wait = 20.0
    moved = path.rename(service.folder / "moved")
    finder.finds("website", moved)
    assert taken(service, "alex-website") == "website"
    assert service.repositories.known()["website"] == moved


# CA-T170
@pytest.mark.parametrize(
    ("out", "code"),
    [
        ("", 0),
        ("no JSON", 0),
        ("[]", 0),
        ('{"name": "website"}', 0),
        ('{"name": "../website", "path": "/"}', 0),
        ('{"name": "Website", "path": "/"}', 0),
        ('{"name": "website", "path": "relative"}', 0),
        ('{"name": "website", "path": "/nonexistent"}', 0),
        ('{"name": "website", "path": "/a\\u0000b"}', 0),
        ("[" * 100000, 0),
        ("x" * 100000, 0),
        ('{"name": "website", "path": "/"}', 1),
        ('{"refused": ""}', 3),
        ('{"refused": "\\u0000"}', 3),
        ('{"refused": 5}', 3),
        ("", 3),
    ],
)
def test_a_command_that_fails_is_tried_again(
    service: Service, finder: Finder, out: str, code: int
) -> None:
    finder.plan(out, code)
    found, text = words(service, repository="website")
    assert found == "repository_check_failed"
    assert "same call again" in text
    finder.finds("website", clone(service, "website"))
    service.start(repository="website")


# CA-T170
def test_a_command_that_hangs_or_is_missing(service: Service, finder: Finder) -> None:
    log = service.folder / "log"
    handler = journal.log_to(log)
    try:
        finder.finds("website", clone(service, "website"), wait=True)
        patience(service, wait=20.0, limit=1.0)
        assert refused(service, service.start, repository="website") == "repository_check_failed"
        service.config = replace(service.config, repository_command="/nonexistent/find")
        service.restart()
        assert refused(service, service.start, repository="website") == "repository_check_failed"
    finally:
        logging.getLogger("bothy_cloud_service").removeHandler(handler)
        handler.close()
    lines = [json.loads(line) for line in log.read_text().splitlines()]
    assert [(line["event"], line["code"]) for line in lines] == [
        ("repository_check_failed", "timeout"),
        ("repository_check_failed", "not_started"),
    ]
    assert "website" not in log.read_text()


# CA-T168
def test_further_repositories_are_taken_too(service: Service, finder: Finder) -> None:
    path = clone(service, "website")
    finder.finds("website", path)
    others = [{"repository": "alex-website", "base": "main"}]
    order = service.start(others=others)
    [(name, _)] = service.order(order).others
    assert name == "website"
    service.finish(order)
    [(prepared, _, _)] = service.work.prepared
    assert [(other.name, other.source) for other in prepared.others] == [("website", str(path))]
    twice = {"repository": "website", "others": others}
    assert refused(service, service.start, **twice) == "bad_other"


# CA-T168
def test_the_configuration_wins(service: Service, finder: Finder) -> None:
    path, newer = clone(service, "website"), clone(service, "newer")
    finder.finds("website", path)
    service.start(repository="website")
    service.config = replace(
        service.config, repositories={**service.config.repositories, "website": newer}
    )
    service.restart()
    service.start(repository="website")
    assert service.repositories.known()["website"] == newer
    assert len(finder.calls()) == 1
    # The other clone is asked for by its path: it never becomes an order on the configured one.
    code, text = words(service, repository=str(path))
    assert code == "unknown_repository"
    assert "another repository" in text


# CA-T170
@pytest.mark.parametrize("asked", ["", "-x", "a\nb", "a/b", "../x", "x" * 2000, "/" + "x" * 2000])
def test_what_is_no_name_never_reaches_the_command(
    service: Service, finder: Finder, asked: str
) -> None:
    assert refused(service, service.start, repository=asked) == "unknown_repository"
    assert finder.calls() == []


# CA-T168
def test_without_the_command_everything_is_as_before(service: Service, finder: Finder) -> None:
    finder.finds("website", clone(service, "website"))
    service.start(repository="website")
    service.config = replace(service.config, repositories={})
    service.restart()
    assert service.desk.health()["starts"]["blocked"] is None
    service.config = replace(service.config, repository_command="")
    service.restart()
    text = "This repository is not configured. Configured are: none."
    assert words(service, repository="website") == ("unknown_repository", text)
    assert service.desk.health()["starts"]["blocked"] == "no_repository"


def test_the_command_is_an_absolute_path(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    text = '[cloud]\nclient = "/c"\nstate_dir = "/s"\nmodel = "m"\nrepository_command = "{}"\n'
    path.write_text(text.format("/opt/find"))
    path.chmod(0o600)
    assert load_config(path).repository_command == "/opt/find"
    path.write_text(text.format("find"))
    with pytest.raises(ConfigError, match="repository_command"):
        load_config(path)
