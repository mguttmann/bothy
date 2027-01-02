# SPDX-License-Identifier: Apache-2.0
"""What the service accepts: the owner's run, keys, the limits, and nothing else."""

from __future__ import annotations

import inspect
import json
import os
import subprocess
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from fakes import RUN, Service, finishes, works
from test_engine import own_texts
from test_workrepo import FAKE

from bothy_cloud_service.config import Limits
from bothy_cloud_service.desk import Desk, RequestRefusedError
from bothy_cloud_service.engine import STOP, WRAP_UP
from bothy_cloud_service.launch import LaunchProblem
from bothy_cloud_service.orders import Orders
from bothy_cloud_service.ports import NoRunCheck
from bothy_cloud_service.states import STATES
from bothy_cloud_service.store import StoreError


@pytest.fixture
def service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Service:
    return Service(tmp_path, monkeypatch)


def refused(service: Service, call: Any, *arguments: Any, **more: Any) -> str:
    """The code of the refusal; nothing may be left behind."""
    before = [order.id for order in service.orders.all()]
    with pytest.raises(RequestRefusedError) as caught:
        call(*arguments, **more)
    assert [order.id for order in service.orders.all()] == before
    root = service.config.state_dir / "orders"
    assert sorted(path.name for path in root.iterdir()) == sorted(before)
    return caught.value.code


# CA-T39
def test_only_a_run_that_the_server_confirms(service: Service) -> None:
    assert refused(service, service.start, run="run-of-somebody") == "not_owner_run"
    order = service.start()
    assert refused(service, service.send, order, "x", run="run-of-somebody") == "not_owner_run"
    service.runs.down = True
    assert refused(service, service.start) == "run_not_confirmed_now"
    service.desk._runs = NoRunCheck()
    assert refused(service, service.start) == "run_check_missing"


# CA-T40
def test_the_same_key_gives_the_same_order(service: Service, tmp_path: Path) -> None:
    file = tmp_path / "a.txt"
    file.write_text("a")
    first = service.start(key="one", files=[str(file)])
    file.unlink()
    service.runs.owner.clear()  # the run may have ended since
    assert service.start(key="one", files=[str(file)]) == first
    assert refused(service, service.start, key="one", text="Something else.") == "key_conflict"
    service.runs.owner = {RUN, "run-2"}
    assert service.start(key="one", run="run-2") != first
    service.restart()
    assert service.start(key="one", files=[str(file)]) == first
    assert len(service.orders.all()) == 2


def test_a_new_order_is_not_told_to_wait_before_a_place_was_looked_for(service: Service) -> None:
    """The answer comes before the engine: with free places it must not speak of a full cloud."""
    waits = STATES["waiting_place"].sentence
    service.limits(places_per_account=1)
    service.cloud.reply = finishes
    request = {"op": "start_agent", "run": RUN, "key": "one", "text": "Audit.", "title": "Audit"}
    request |= {"repository": "example", "base": "main", "want": "branch"}
    taken = service.desk.handle(request)
    assert taken["sentence"].startswith("Accepted.")
    first = str(taken["order"])
    service.finish(first)
    woken = service.send(first, "Go on.")
    assert (woken["ended"], woken["sentence"]) == (False, taken["sentence"])
    service.finish(first)
    service.cloud.reply = works
    service.start()
    second = service.start()
    service.until(lambda: len(service.cloud.sessions) == 2)
    for _ in range(5):
        service.once()
    assert service.desk.handle({"op": "status", "order": second})["sentence"] == waits
    assert service.send(second, "And this.")["sentence"] == waits  # it really waits


def test_a_new_order_while_starts_are_paused_says_so(service: Service) -> None:
    service.config = replace(service.config, starts_paused=True)
    service.restart()
    request = {"op": "start_agent", "run": RUN, "key": "one", "text": "Audit.", "title": "Audit"}
    request |= {"repository": "example", "base": "main", "want": "branch"}
    assert service.desk.handle(request)["sentence"] == STATES["starts_paused"].sentence


def test_the_same_key_gives_the_same_message(service: Service) -> None:
    order = service.start()
    service.send(order, "ja", key="m")
    service.send(order, "ja", key="m")
    service.send(order, "ja", key="n")
    assert [message.text for message in service.order(order).messages] == ["ja", "ja"]
    assert refused(service, service.send, order, "nein", key="m") == "key_conflict"


# CA-TEAM-RESULT
def test_an_order_names_the_runs_that_wrote_to_its_session(service: Service) -> None:
    service.runs.owner = {RUN, "run-2"}
    order = service.start()
    assert service.desk.status(order=order)["fed_by"] == [RUN]
    service.send(order, "More.")
    assert service.desk.status(order=order)["fed_by"] == [RUN]
    service.send(order, "And this.", run="run-2")
    service.restart()
    assert service.desk.status(order=order)["fed_by"] == sorted([RUN, "run-2"])
    file = service.orders.folder(order) / "order.json"
    kept = json.loads(file.read_text())
    for message in kept["messages"]:
        del message["run"]  # as an older service stored it
    file.write_text(json.dumps(kept))
    service.restart()
    assert service.desk.status(order=order)["fed_by"] == ["", RUN]


# CA-T41
def test_orders_per_run_and_per_day(service: Service) -> None:
    service.limits(orders_per_run=2, orders_per_day=3)
    service.start()
    service.start()
    assert refused(service, service.start) == "run_limit"
    service.start(run="run-2")
    assert refused(service, service.start, run="run-2") == "day_limit"
    service.restart()
    assert refused(service, service.start, run="run-2") == "day_limit"
    service.now += 86401
    service.start(run="run-2")
    assert refused(service, service.start, run=RUN) == "run_limit"


def test_a_loop_is_stopped_and_told_once(service: Service) -> None:
    service.limits(orders_per_run=2)
    service.orders.listen(lambda: None)
    first = service.start()
    service.start()
    for _ in range(3):
        with pytest.raises(RequestRefusedError, match=r"limit of 2 orders.*tell the owner"):
            service.start()
    codes = [entry[3] for order in service.orders.all() for entry in order.log]
    assert codes.count("run_limit_reached") == 1
    assert "run_limit_reached" in [entry[3] for entry in service.order(first).log]


def test_no_limit_per_day_by_default(service: Service) -> None:
    for _ in range(150):
        service.start()
    assert len(service.orders.all()) == 150


def test_an_ordered_session_cannot_order(service: Service) -> None:
    parent = service.start()
    request = {"run": RUN, "key": "k", "text": "x", "repository": "example", "base": "main"}
    request |= {"want": "report", "title": "x"}
    ask = service.desk.start_agent
    assert refused(service, ask, **request, _parent=parent) == "depth_limit"
    service.limits(order_max_depth=2)
    child = service.desk.start_agent(**request, _parent=parent)
    assert service.order(child["order"]).depth == 2


def test_sizes(service: Service, tmp_path: Path) -> None:
    most = Limits().order_text_max_bytes
    service.start(text="x" * most)
    assert refused(service, service.start, text="x" * (most + 1)) == "bad_text"
    order = service.orders.all()[0].id
    assert refused(service, service.send, order, "x" * (most + 1)) == "bad_text"
    service.limits(file_max_bytes=10)
    file = tmp_path / "a.bin"
    file.write_bytes(b"x" * 10)
    service.start(files=[str(file)])
    file.write_bytes(b"x" * 11)
    assert refused(service, service.start, files=[str(file)]) == "file_limit"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"text": " "}, "bad_text"),
        ({"text": "a\0b"}, "bad_text"),
        ({"text": "\ud800"}, "bad_text"),
        ({"title": "-p"}, "bad_title"),
        ({"title": "a\nb"}, "bad_title"),
        ({"want": "money"}, "bad_want"),
        ({"repository": "other"}, "unknown_repository"),
        ({"base": "--help"}, "bad_base"),
        ({"base": "missing"}, "unknown_base"),
        ({"key": ""}, "bad_key"),
        ({"files": "x"}, "bad_request"),
        ({"others": "x"}, "bad_request"),
        ({"others": [{"repository": "second"}]}, "bad_request"),
        ({"others": [{"repository": "missing", "base": "main"}]}, "unknown_repository"),
        ({"others": [{"repository": "example", "base": "main"}]}, "bad_other"),
        ({"others": [{"repository": "example", "base": "main"}] * 4}, "other_limit"),
        ({"files": ["relative.txt"]}, "bad_file"),
        ({"files": ["/nonexistent/a.txt"]}, "bad_file"),
        ({"text": 5}, "bad_request"),
        ({"model": "model-best"}, "bad_request"),
        ({"account": "main"}, "bad_request"),
        ({"effort": "max"}, "bad_request"),
        ({"environment": "env_x"}, "bad_request"),
        ({"_parent": "x"}, "bad_request"),
    ],
)
def test_requests_that_are_refused(service: Service, change: dict[str, Any], code: str) -> None:
    assert refused(service, service.start, **change) == code


# CA-T145


def refused_secret(service: Service, call: Any, *arguments: Any, **more: Any) -> str:
    """The words of the refusal of a secret; its value is nowhere, and nothing was sent."""
    sends = list(service.cloud.sends)
    with pytest.raises(RequestRefusedError) as caught:
        call(*arguments, **more)
    assert caught.value.code == "secret_in_request"
    for _ in range(50):
        service.once()
    assert service.cloud.sends == sends
    assert FAKE not in str(service.cloud.arguments) + str(service.cloud.launches)
    for path in service.config.state_dir.rglob("*"):
        assert FAKE not in path.name
        assert not path.is_file() or FAKE.encode() not in path.read_bytes()
    words = str(caught.value)
    assert "GitHub token" in words
    assert "Nothing was stored or sent" in words
    assert FAKE not in words
    return words


def test_a_secret_in_an_order_is_refused(service: Service, tmp_path: Path) -> None:
    for member in ("text", "title"):
        words = refused_secret(service, service.start, **{member: f"Use {FAKE} now"})
        assert f"'{member}'" in words
    (tmp_path / "a.txt").write_text("plain")
    (tmp_path / "b.txt").write_bytes(b"\xff\0key=" + FAKE.encode())
    files = [str(tmp_path / name) for name in ("a.txt", "b.txt")]
    assert "'b.txt'" in refused_secret(service, service.start, files=files)
    (tmp_path / FAKE).write_text("plain")
    assert "'files'" in refused_secret(service, service.start, files=[str(tmp_path / FAKE)])
    assert service.orders.all() == []
    assert list((service.config.state_dir / "orders").iterdir()) == []
    # Another request of the run avoids it, so it says nothing about the next one.
    assert service.desk.health() == {"starts": {"blocked": None, "runs": {}}}


def test_a_secret_in_a_folder_or_a_further_repository_is_refused(
    service: Service, tmp_path: Path
) -> None:
    folder = tmp_path / "part"
    (folder / "inner").mkdir(parents=True)
    (folder / "GUIDE.md").write_text("plain")
    (folder / "inner" / "code.py").write_text(f"KEY = '{FAKE}'\n")
    words = refused_secret(service, service.start, files=[str(folder)])
    assert "The file 'part/inner/code.py'" in words
    (folder / "inner" / "code.py").write_text("KEY = None\n")
    # Kept and left out names go along, the second in the list of what was left out.
    for name in (f"{FAKE}.md", f"{FAKE}.zip"):
        (folder / "inner" / name).write_text("plain")
        refused_secret(service, service.start, files=[str(folder)])
        (folder / "inner" / name).unlink()
    shut = folder / FAKE
    shut.mkdir(mode=0o000)
    try:
        refused_secret(service, service.start, files=[str(folder)])
    finally:
        shut.rmdir()
    for other in ({"repository": FAKE, "base": "main"}, {"repository": "example", "base": FAKE}):
        assert "'others'" in refused_secret(service, service.start, others=[other])
    assert service.order(service.start(files=[str(folder)])).files == (
        "part/GUIDE.md",
        "part/inner/code.py",
    )


def test_a_secret_in_a_follow_up_is_refused(service: Service) -> None:
    service.cloud.reply = works
    open_order = service.start()
    service.until(lambda: service.state(open_order) == "working")
    refused_secret(service, service.send, open_order, f"The key is {FAKE}.")
    assert service.order(open_order).messages == ()


def test_a_secret_in_a_follow_up_to_an_ended_order_is_refused(service: Service) -> None:
    order = service.start()
    service.finish(order)
    before = service.order(order)
    refused_secret(service, service.send, order, f"The key is {FAKE}.")
    assert service.order(order) == before
    service.send(order, "And the tests?")
    service.finish(order)
    assert own_texts(service, order) == ["And the tests?"]


def caller_members() -> Iterator[tuple[str, str]]:
    """Every member of every operation; a new one is in here by itself."""
    for name, operation in Desk.operations().items():
        for member in inspect.signature(operation).parameters:
            if member not in ("self", "_parent"):
                yield name, member


@pytest.mark.parametrize(("name", "member"), list(caller_members()))
@pytest.mark.parametrize("shape", ["text", "list", "nested"])
def test_no_member_takes_a_secret(service: Service, name: str, member: str, shape: str) -> None:
    value = {"text": FAKE, "list": ["a", FAKE], "nested": [{"a": {FAKE: 1}}]}[shape]
    needed = {
        other: "x"
        for other, given in inspect.signature(Desk.operations()[name]).parameters.items()
        if given.default is inspect.Parameter.empty and other != "self"
    }
    words = refused_secret(service, service.desk.handle, {"op": name} | needed | {member: value})
    assert f"'{member}'" in words


def test_what_the_service_sends_later_was_checked(service: Service) -> None:
    """A start on another account and the own messages of the service hold no unchecked text."""
    service.accounts.add("other", five_hour=50)
    service.cloud.launch_plan = [LaunchProblem.LIMIT]
    service.cloud.reply = works
    order = service.start(text="Look at it.", title="A look")
    service.send(order, "One more thing.")
    service.until(lambda: service.state(order) == "out_of_time")
    assert service.order(order).account == "other"
    assert len(service.cloud.launches) == 2
    assert {one.title for one in service.cloud.arguments} == {"A look"}
    kept = json.loads((service.orders.folder(order) / "order.json").read_text())
    assert (kept["text"], kept["title"]) == ("Look at it.", "A look")
    assert own_texts(service, order) == ["One more thing.", WRAP_UP, STOP]


def test_links_pipes_and_twins_are_no_files(service: Service, tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    (tmp_path / "link").symlink_to(tmp_path / "a.txt")
    os.mkfifo(tmp_path / "pipe")
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "A.txt").write_text("a")
    (tmp_path / "empty").mkdir()
    for names in (["link"], ["pipe"], ["empty"], ["a.txt", "b/A.txt"]):
        files = [str(tmp_path / name) for name in names]
        assert refused(service, service.start, files=files) == "bad_file"


def test_status_list_and_result(service: Service) -> None:
    service.cloud.reply = works
    first, second = service.start(), service.start(run="run-2")
    service.until(lambda: service.state(first) == "working")
    status = service.desk.handle({"op": "status", "order": first})
    assert status["sentence"] == "The cloud session works."
    assert status["text"] == "Still at it."
    assert status["session_url"].startswith("https://claude.ai/code/session_")
    assert "login" not in str(status)
    everything = service.desk.handle({"op": "list"})["orders"]
    assert [order["order"] for order in everything] == [second, first]
    mine = service.desk.handle({"op": "list", "run": RUN})["orders"]
    assert [order["order"] for order in mine] == [first]
    assert refused(service, service.desk.handle, {"op": "result", "order": first}) == "not_finished"
    assert refused(service, service.desk.handle, {"op": "status", "order": "x"}) == "unknown_order"
    assert refused(service, service.desk.handle, {"op": "status", "order": []}) == "unknown_order"
    assert refused(service, service.desk.handle, {"op": "format"}) == "unknown_operation"


def test_a_result_is_marked_as_fetched(service: Service) -> None:
    order = service.start()
    service.finish(order)
    assert service.desk.handle({"op": "status", "order": order})["fetched"] is False
    service.desk.handle({"op": "result", "order": order})
    assert service.desk.handle({"op": "status", "order": order})["fetched"] is True


def test_what_a_crash_left_of_an_order_never_taken(service: Service) -> None:
    order = service.start()
    left = service.orders.new_folder()
    (left / "files").mkdir()
    service.restart()
    assert not left.exists()
    assert service.orders.get(order) is not None


def test_a_broken_order_stops_the_start(service: Service) -> None:
    order = service.start()
    (service.orders.folder(order) / "order.json").write_text("{}")
    with pytest.raises(StoreError):
        Orders(service.config.state_dir / "orders", lambda: 0.0)


def test_the_health_file_says_when_no_order_can_start(service: Service) -> None:
    """The runner's hook refuses local agents only while the cloud can take their work (19.4)."""

    def starts() -> Any:
        return service.desk.health()["starts"]

    assert starts() == {"blocked": None, "runs": {}}
    service.runs.owner = {RUN, "run-2"}
    assert refused(service, service.start, title="") == "bad_title"
    assert starts() == {"blocked": None, "runs": {}}  # the next order may be a good one
    assert refused(service, service.start, repository="other") == "unknown_repository"
    assert starts() == {"blocked": None, "runs": {RUN: "unknown_repository"}}
    service.start(run="run-2")
    assert starts()["runs"] == {RUN: "unknown_repository"}
    service.start()
    assert starts() == {"blocked": None, "runs": {}}
    service.runs.down = True
    assert refused(service, service.start) == "run_not_confirmed_now"
    assert starts() == {"blocked": "run_not_confirmed_now", "runs": {}}
    service.now += 601.0
    assert starts()["blocked"] is None  # tried again after a while
    service.limits(orders_per_run=1)
    assert starts() == {"blocked": None, "runs": {RUN: "run_limit", "run-2": "run_limit"}}
    service.config = replace(service.config, repositories={})
    service.restart()
    assert starts()["blocked"] == "no_repository"
    service.config = replace(service.config, starts_paused=True)
    service.restart()
    assert starts()["blocked"] == "starts_paused"


def test_the_health_file_names_the_places_of_each_account(service: Service) -> None:
    service.limits(places_per_account=7)
    assert {a["places"] for a in service.engine.health()["accounts"]} == {7}


def test_a_foreign_repository_is_refused_with_the_names_that_are_allowed(service: Service) -> None:
    with pytest.raises(RequestRefusedError, match="Configured are: example"):
        service.start(repository="other")


# CA-T151
def test_a_folder_goes_along_without_logins(service: Service, tmp_path: Path) -> None:
    skill = tmp_path / "skill"
    for name in ("SKILL.md", "notes/a.md", ".env", "auth.json", "id_rsa", "x.pem", "old.tar.gz"):
        (skill / name).parent.mkdir(parents=True, exist_ok=True)
        (skill / name).write_text("text")
    (tmp_path / "outside.txt").write_text("outside")
    (skill / "link.txt").symlink_to(tmp_path / "outside.txt")
    (skill / "linked").symlink_to(tmp_path)
    order = service.order(service.start(files=[str(skill)]))
    assert order.files == ("skill/SKILL.md", "skill/notes/a.md", "left-out.txt")
    folder = service.orders.folder(order.id) / "files"
    left = (folder / "left-out.txt").read_text()
    for name in (".env", "auth.json", "id_rsa", "x.pem", "old.tar.gz", "link.txt", "linked"):
        assert f"skill/{name} (" in left
        assert not (folder / "skill" / name).exists()
    for name in ("auth.json", "id_rsa", "x.pem", "old.tar.gz"):
        assert refused(service, service.start, files=[str(skill / name)]) == "bad_file"


_LOGINS = """
secrets.production.yaml db_credentials.json client_secret.json api_token.txt env.production
settings.env.local kubeconfig server.pem.old auth.json.bak auth.json.bak-20261201
credentials.json.bak prod.env.json kubeconfig-prod.yaml clientSecret.json authToken.json
oauth2.json db-password.txt api_key.txt apikeys.json tokens id_ed25519-server my_id_rsa.old
server.key.production AuthKey.p8 credentials.csv terraform-creds.json npmrc.old auth.json~
secrets.zip.bak token.1
terraform.tfstate terraform.tfstate.backup prod.tfstate.1699000000.backup cookies.txt
site_cookies.json login.json pwd.txt dotenv dotenv.txt rclone.conf wg0.conf wg0.conf.bak
wg-home.conf wireguard.conf PassWord.txt myPassWord.json
terraform.tfvars prod.auto.tfvars terraform.tfvars.json prod.auto.tfvars.json x.tfvars.bak
terraform.tfvars.example prod.tfvars.sample
"""
LOGINS = _LOGINS.split()
_MATERIAL = """
token_test.go auth.py auth.py.bak secret_store.dart credentials.ts env.sh auth.md
token-rules.md.old auth-flow.png fix-auth.diff secrets.tf author.txt authority.json
environment.yaml tokenizer.json keyboard.json monkey.txt config.yaml secretary.txt envelope.json
report.pdf main.tf variables.tf versions.tf.json blogins.json login.py cookies.md nginx.conf
"""
MATERIAL = _MATERIAL.split()


# CA-T160
@pytest.mark.parametrize("above", ["", "auth"])
def test_the_name_and_the_kind_of_a_file_decide(
    service: Service, tmp_path: Path, above: str
) -> None:
    top = tmp_path / "part"
    folder = top / above
    folder.mkdir(parents=True)
    for name in (*LOGINS, *MATERIAL):
        (folder / name).write_text("text")
    order = service.order(service.start(files=[str(top)]))
    inner = f"part/{above}/" if above else "part/"
    assert set(order.files) == {*(inner + name for name in MATERIAL), "left-out.txt"}
    left = (service.orders.folder(order.id) / "files" / "left-out.txt").read_text()
    assert [name for name in LOGINS if f"{inner}{name} (" not in left] == []


# CA-T160
@pytest.mark.parametrize("name", LOGINS)
def test_a_login_that_is_named_refuses_the_order(
    service: Service, tmp_path: Path, name: str
) -> None:
    (tmp_path / name).write_text("text")
    assert refused(service, service.start, files=[str(tmp_path / name)]) == "bad_file"


# CA-T151
@pytest.mark.parametrize("home", [".hermes", ".ssh", ".aws"])
def test_the_home_of_an_agent_gives_texts_only(service: Service, tmp_path: Path, home: str) -> None:
    folder = tmp_path / home / "part"
    folder.mkdir(parents=True)
    for name in ("config.yaml", "state.db", "GUIDE.md"):
        (folder / name).write_text("text")
    (tmp_path / "other").symlink_to(folder)  # a folder above the file may be a link
    for name in ("config.yaml", "state.db"):
        for way in (folder, tmp_path / "other"):
            assert refused(service, service.start, files=[str(way / name)]) == "bad_file"
    if home == ".hermes":
        order = service.order(service.start(files=[str(folder)]))
        assert order.files == ("part/GUIDE.md", "left-out.txt")
    else:
        for path in (folder, folder / "GUIDE.md"):
            assert refused(service, service.start, files=[str(path)]) == "bad_file"


# CA-T151
def test_the_files_of_an_order_have_limits(service: Service, tmp_path: Path) -> None:
    folder = tmp_path / "many"
    folder.mkdir()
    for number in range(3):
        (folder / f"{number}.txt").write_text("x" * 10)
    service.limits(order_max_files=2)
    assert refused(service, service.start, files=[str(folder)]) == "file_limit"
    service.limits(order_max_files=3, order_files_max_bytes=29)
    assert refused(service, service.start, files=[str(folder)]) == "file_limit"
    service.limits(order_max_files=3, order_files_max_bytes=30)
    assert len(service.order(service.start(files=[str(folder)])).files) == 3


# CA-T150
def test_further_repositories_are_kept_at_their_commit(service: Service, tmp_path: Path) -> None:
    second = tmp_path / "second"
    subprocess.run(["/bin/cp", "-R", str(tmp_path / "source"), str(second)], check=True)
    configured = {**service.config.repositories, "second": second}
    service.config = replace(service.config, repositories=configured)
    service.restart()
    others = [{"repository": "second", "base": "main"}]
    name = service.start(key="k", others=others)
    [(repository, commit)] = service.order(name).others
    assert (repository, len(commit)) == ("second", 40)
    shown = [{"repository": "second", "base": commit}]
    assert service.desk.handle({"op": "status", "order": name})["others"] == shown
    assert refused(service, service.start, key="k") == "key_conflict"
    bad = [{"repository": "second", "base": 5}]
    assert refused(service, service.start, others=bad) == "bad_base"
    service.restart()
    assert service.start(key="k", others=others) == name
    service.until(lambda: any(order.id == name for order, _, _ in service.work.prepared))
    [ordered] = [order for order, _, _ in service.work.prepared if order.id == name]
    assert [(o.name, o.source, o.commit) for o in ordered.others] == [
        ("second", str(second), commit)
    ]
