"""The budget guard against a pretended Runpod. No network, no key. Linux only (the guard uses fcntl)."""
import json
import re
import time

import pytest

pytest.importorskip("fcntl")

from infra.runpod import guard as g
from infra.runpod.api import Api, ApiError

GPU = "NVIDIA Test"
BODY = {"image": "x", "cmd": ["true"], "env": {"A": "1"}}


class Runpod:
    """The server: Pods in a dict, a clock of its own, and faults on demand."""

    def __init__(self):
        self.pods, self.t, self.money, self.price, self.calls = {}, time.time() + 40, 20.0, 0.30, []
        self.lose_answer = self.lose_request = self.refuse = self.deaf = False
        self.change = {}

    def __call__(self, method, url, headers, body, timeout):
        path = re.sub(r"^https://[^/]+(/v\d+)?", "", url).split("?")[0]
        self.calls.append((method, path))
        date = {"Date": time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime(self.t))}
        status, out = self.answer(method, path, json.loads(body) if body else None)
        return status, date, json.dumps(out).encode()

    def answer(self, method, path, body):
        if path.endswith("/billing/balance"):
            return 200, {"balanceAmount": self.money, "billingMode": "PREPAID"}
        if path.endswith("/catalog/gpus"):
            return 200, {"gpus": [{"id": GPU, "price": {"secure": self.price}}]}
        if method == "POST" and path.endswith("/pods"):
            if self.refuse:
                return 400, {"error": "no"}
            if self.lose_request:
                raise TimeoutError
            pid = f"p{len(self.pods)}"
            self.pods[pid] = {"id": pid, "name": body["name"], "status": "RUNNING", "cost": self.price, "cloud": "SECURE",
                              "createdAt": g.stamp(self.t), "stopAt": body["stopAt"], "restarts": body["restarts"], **self.change}
            if self.lose_answer:
                raise TimeoutError
            return 200, self.pods[pid]
        if method == "GET" and path.endswith("/pods"):
            return 200, {"pods": list(self.pods.values()), "pagination": {}}
        pid = re.search(r"/pods/([\w-]+)", path)[1]
        if pid not in self.pods:
            return 404, {}
        if method == "DELETE" and not self.deaf:
            del self.pods[pid]
        return 200, self.pods.get(pid, {})


@pytest.fixture
def world(tmp_path):
    key = tmp_path / "key"
    key.write_text("k")
    server = Runpod()
    guard = g.Guard(Api(key, server), g.Ledger(tmp_path / "home"), sleep=lambda s: None)
    guard.init()
    (guard.ledger.home / "GO").touch()
    guard.watch()
    return server, guard


def start(guard, hours=1.0, price=1.0, **k):
    return guard.start(GPU, hours, 20, BODY, price, **k)


def test_a_pod_starts_and_is_on_the_ledger(world):
    server, guard = world
    pod = start(guard)
    mine = guard.ledger.read().pods[pod["name"]]
    assert mine.id == pod["id"] and mine.price == 0.30 and mine.end is None
    with pytest.raises(g.Refused, match="one Pod at a time"):
        start(guard)


def test_refused_without_go(world):
    server, guard = world
    (guard.ledger.home / "GO").unlink()
    with pytest.raises(g.Refused, match="GO"):
        start(guard)
    assert not server.pods and ("POST", "/pods") not in server.calls


@pytest.mark.parametrize("hours,price,match", [(3.01, 1, "at most"), (0, 1, "at most"), (1, 0.29, "the most allowed")])
def test_refused_over_hours_or_price(world, hours, price, match):
    with pytest.raises(g.Refused, match=match):
        start(world[1], hours, price)
    assert not world[0].pods


def test_refused_over_the_cap(world):
    server, guard = world
    server.price = 3.2                                   # three hours at worst cost more than the cap
    with pytest.raises(g.Refused, match="would pass"):
        start(guard, 3, 5)
    server.price, server.money = 0.30, 11.2              # 8.80 have left the account
    with pytest.raises(g.Refused, match="would pass"):
        start(guard)
    assert not server.pods


def test_refused_with_a_damaged_ledger_or_none(world):
    server, guard = world
    text = guard.ledger.path.read_text()
    guard.ledger.path.write_text(text + "{broken\n")
    with pytest.raises(g.Refused, match="cannot be read"):
        start(guard)
    guard.ledger.path.unlink()
    with pytest.raises(g.Refused, match="no ledger"):
        start(guard)
    assert not server.pods


def test_refused_without_a_fresh_watchdog(world):
    server, guard = world
    (guard.ledger.home / "heartbeat").write_text(str(time.time() - 400))
    with pytest.raises(g.Refused, match="watchdog"):
        start(guard)


def test_watchdog_ends_a_pod_past_its_limit(world):
    server, guard = world
    pod = start(guard)
    assert guard.watch() == [] and server.pods
    server.t += 3600 + g.WATCH_AFTER + 5
    guard.watch()
    mine = guard.ledger.read().pods[pod["name"]]
    assert not server.pods and mine.end is not None and mine.cost == pytest.approx(0.30, rel=0.05)


def test_watchdog_does_not_claim_an_end_that_did_not_happen(world):
    server, guard = world
    start(guard)
    server.t += 4000
    server.deaf = True
    with pytest.raises(g.NotEnded):
        guard.watch()
    assert guard.ledger.read().open
    server.deaf = False
    guard.watch()
    assert not server.pods and not guard.ledger.read().open


def test_watchdog_ends_everything_with_a_damaged_ledger(world):
    server, guard = world
    start(guard)
    with open(guard.ledger.path, "a") as f:
        f.write("{broken\n")
    guard.watch()
    assert not server.pods


def test_a_pod_that_ended_by_itself_is_closed(world):
    server, guard = world
    pod = start(guard)
    server.pods.clear()
    server.t += 600
    guard.watch()
    assert guard.ledger.read().pods[pod["name"]].cost == pytest.approx(0.05, rel=0.05)


def test_kill_ends_ours_and_no_others(world):
    server, guard = world
    start(guard)
    server.pods["a"] = {"id": "a", "name": "pakka-older", "status": "RUNNING"}
    server.pods["b"] = {"id": "b", "name": "someone-pakka-", "status": "RUNNING"}
    server.pods["c"] = {"id": "c", "name": "pakka-cluster", "cluster": "z", "status": "RUNNING"}
    guard.kill()
    assert set(server.pods) == {"b", "c"}


def test_watchdog_leaves_other_pods_alone(world):
    server, guard = world
    server.pods["b"] = {"id": "b", "name": "notebook", "status": "RUNNING"}
    server.t += 10**6
    guard.watch()
    assert "b" in server.pods


def test_an_unanswered_create_is_found_and_ended(world):
    server, guard = world
    server.lose_answer = True
    with pytest.raises(ApiError):
        start(guard)
    assert not server.pods and not guard.ledger.read().open


def test_an_unanswered_create_that_shows_nothing_stays_on_the_ledger(world):
    server, guard = world
    server.lose_request = True
    with pytest.raises(ApiError):
        start(guard)
    state = guard.ledger.read()
    assert len(state.open) == 1 and state.committed() > 0.3
    name = state.open[0].name                            # it turns up late
    server.pods["late"] = {"id": "late", "name": name, "status": "RUNNING", "cost": 0.3, "createdAt": g.stamp(server.t),
                           "stopAt": g.stamp(state.open[0].deadline + g.STOP_AFTER)}
    guard.watch()
    assert guard.ledger.read().pods[name].id == "late"
    server.t += 3600 + g.WATCH_AFTER + 5
    guard.watch()
    assert not server.pods and not guard.ledger.read().open


def test_a_pod_that_is_not_as_asked_is_ended(world):
    server, guard = world
    server.change = {"cost": 2.0}
    with pytest.raises(g.Refused, match="not what was asked"):
        start(guard)
    assert not server.pods


def test_a_plain_refusal_costs_nothing(world):
    server, guard = world
    server.refuse = True
    with pytest.raises(g.Refused):
        start(guard)
    state = guard.ledger.read()
    assert not state.open and state.committed() == 0


def test_only_listed_calls(world):
    api = world[1].api
    for method, path in (("PATCH", "/pods/x"), ("POST", "/volumes"), ("DELETE", "/billing/balance")):
        with pytest.raises(PermissionError):
            api.call(method, path)
    with pytest.raises(PermissionError):
        api.call("POST", "/pods/x/action", {"action": "start"})
