"""Budget guard for Runpod. Every Pod of this project is started, watched and ended through this file.

    python -m infra.runpod.guard init                 once: opens the ledger and takes the first balance reading
    python -m infra.runpod.guard watch                one round of the watchdog (cron runs it every minute)
    python -m infra.runpod.guard status               money spent and open Pods, from the ledger only
    python -m infra.runpod.guard kill                 terminate every pakka-* Pod now

What holds if the rest fails, in this order:
1. a timer inside the Pod ends the container, and Runpod then terminates the Pod (restart policy NEVER, terminateOnExit);
2. the watchdog on pakka-vm terminates it a minute later;
3. Runpod's own `stopAt`, set when the Pod is created, stops it. There is no volume, so a stopped Pod costs nothing.
Times are Runpod's (the Date of its answers), so a wrong clock on this machine does not move a limit.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import secrets
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .api import Api, ApiError

PREFIX = "pakka-"
CAP = 9.0             # dollars for the whole project; the user's own limit is 10
MAX_HOURS = 3.0       # longest Pod
WATCH_AFTER = 60      # seconds past the limit until the watchdog acts
STOP_AFTER = 120      # seconds past the limit until Runpod stops the Pod itself
SPARE = 600           # seconds past the limit that the worst case pays for
UNSEEN = 900          # a Pod that never showed up is written off after this long
DISK = 0.10 / (28 * 24)  # dollars per GB and hour (0.10 a month; shortest month)
MAX_DISK = 100


class Refused(Exception):
    """Nothing was started."""


class NotEnded(Exception):
    """The Pod may still run. The watchdog keeps trying."""


@dataclass
class Pod:
    name: str
    price: float          # dollars per hour, the highest seen
    hours: float
    disk: int
    start: float          # when the request was about to be sent
    id: str | None = None
    end: float | None = None
    cost: float = 0.0     # GPU part once closed
    disk_cost: float = 0.0
    why: list[str] = field(default_factory=list)

    @property
    def deadline(self) -> float:
        return self.start + self.hours * 3600

    def cost_until(self, t: float) -> tuple[float, float]:
        h = max(0.0, t - self.start) / 3600
        return self.price * h, self.disk * DISK * h

    @property
    def worst(self) -> float:
        return sum(self.cost_until(self.deadline + SPARE))


class Ledger:
    """One JSON line per event, only ever appended, written to disk before the event it announces happens."""

    def __init__(self, home: str | Path = "~/.pakka_runpod"):
        self.home = Path(home).expanduser()
        self.path = self.home / "ledger.jsonl"

    @contextlib.contextmanager
    def lock(self, name: str, wait: bool = True):
        self.home.mkdir(parents=True, exist_ok=True)
        with open(self.home / f"{name}.lock", "w") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            except BlockingIOError:
                raise Refused(f"another {name} is running") from None
            yield

    def add(self, event: str, **data) -> None:
        line = json.dumps({"event": event, "written": time.time(), **data}, sort_keys=True).encode() + b"\n"
        with self.lock("ledger"):
            torn = self.path.exists() and self.path.stat().st_size and not self.path.read_bytes().endswith(b"\n")
            with open(self.path, "ab") as f:
                f.write(b"\n" * bool(torn) + line)
                f.flush()
                os.fsync(f.fileno())
            folder = os.open(self.home, os.O_RDONLY)
            os.fsync(folder)
            os.close(folder)

    def read(self) -> "State":
        s = State()
        if not self.path.exists():
            s.damage = "there is no ledger"
            return s
        for i, line in enumerate(self.path.read_text(errors="replace").splitlines(), 1):
            if not line.strip():
                continue
            try:
                s.apply(json.loads(line))
            except (ValueError, KeyError, TypeError, AttributeError):
                s.damage = f"line {i} of the ledger cannot be read"
        if not s.balances:
            s.damage = s.damage or "the ledger has no first balance"
        return s


class State:
    def __init__(self):
        self.pods: dict[str, Pod] = {}
        self.balances: list[float] = []
        self.damage: str | None = None

    def apply(self, e: dict) -> None:
        kind = e["event"]
        if kind == "balance":
            self.balances.append(float(e["amount"]))
        elif kind == "intent":
            self.pods[e["name"]] = Pod(e["name"], float(e["price"]), float(e["hours"]), int(e["disk"]), float(e["start"]))
        elif kind == "created":
            self.pods[e["name"]].id = str(e["id"])
        elif kind == "price":
            p = self.pods[e["name"]]
            p.price = max(p.price, float(e["price"]))
        elif kind == "ending":
            self.pods[e["name"]].why.append(e["why"])
        elif kind == "closed":
            p = self.pods[e["name"]]
            p.end, p.cost, p.disk_cost = float(e["end"]), float(e["cost"]), float(e["disk_cost"])

    @property
    def open(self) -> list[Pod]:
        return [p for p in self.pods.values() if p.end is None]

    @property
    def drop(self) -> float:
        """How much the balance has fallen in total. Money added in between does not hide spending."""
        return sum(max(0.0, a - b) for a, b in zip(self.balances, self.balances[1:]))

    def spent(self, now: float) -> float:
        """The larger of what the ledger adds up to and what left the account."""
        return max(sum(p.cost + p.disk_cost if p.end is not None else sum(p.cost_until(now)) for p in self.pods.values()),
                   self.drop)

    def committed(self) -> float:
        """Spent, with every open Pod at its worst case."""
        closed = sum(p.cost + p.disk_cost for p in self.pods.values() if p.end is not None)
        return max(closed, self.drop) + sum(p.worst for p in self.open)


def stamp(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def seconds(s: str | None) -> float | None:
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def ours(pod: dict) -> bool:
    return str(pod.get("name", "")).startswith(PREFIX) and not pod.get("cluster")


class Guard:
    def __init__(self, api: Api | None = None, ledger: Ledger | None = None, sleep=time.sleep):
        self.api, self.ledger, self.sleep = api or Api(), ledger or Ledger(), sleep

    # -- money -------------------------------------------------------------------------------------------------------
    def read_balance(self, state: State | None = None) -> tuple[float, str]:
        amount, mode = self.api.balance()
        known = (state or self.ledger.read()).balances
        if not known or known[-1] != amount:
            self.ledger.add("balance", amount=amount)
        return amount, mode

    def init(self) -> None:
        if self.ledger.path.exists():
            raise Refused("the ledger exists already; it is never started again")
        if any(ours(p) for p in self.api.pods()):
            raise Refused("there are pakka-* Pods but no ledger")
        self.read_balance()

    # -- start -------------------------------------------------------------------------------------------------------
    def start(self, gpu: str, hours: float, disk: int, body: dict, max_price: float) -> dict:
        """Create one Pod, or raise. `body` holds image, entrypoint, cmd, env, ports and extra `gpu` filters."""
        with self.ledger.lock("start", wait=False):
            return self._start(gpu, hours, disk, body, max_price)

    def _start(self, gpu: str, hours: float, disk: int, body: dict, max_price: float) -> dict:
        extra = set(body) - {"image", "entrypoint", "cmd", "env", "ports", "gpu"}
        if extra:
            raise Refused(f"not allowed in a Pod request: {sorted(extra)}")
        if not 0 < hours <= MAX_HOURS or not 0 < disk <= MAX_DISK:
            raise Refused(f"at most {MAX_HOURS} hours and {MAX_DISK} GB")
        if not (self.ledger.home / "GO").exists():
            raise Refused("no Pod may start yet: the GO file is missing")
        state = self.ledger.read()
        if state.damage:
            raise Refused(state.damage)
        try:
            _, mode = self.read_balance(state)
            listed = self.api.pods()
            price = next((float(g["price"]["secure"] or 0) for g in self.api.gpus() if g["id"] == gpu), 0.0)
            now = self.api.now()
        except (ApiError, KeyError, TypeError, ValueError) as e:
            raise Refused(f"could not check the account first: {e}") from None
        if mode != "PREPAID":
            raise Refused("the account is invoiced later, so its balance cannot act as a limit")
        beat = self.heartbeat()
        if beat is None or not -5 <= time.time() - beat <= 180:
            raise Refused("the watchdog has not run in the last 3 minutes")
        state = self.ledger.read()
        if state.open or any(ours(p) for p in listed):
            raise Refused("one Pod at a time: " + ", ".join([p.name for p in state.open] + [p["name"] for p in listed if ours(p)]))
        if not 0 < price <= max_price:
            raise Refused(f"the price of {gpu} is {price}, the most allowed is {max_price}")
        name = f"{PREFIX}{datetime.fromtimestamp(now, timezone.utc):%m%d-%H%M%S}-{secrets.token_hex(3)}"
        plan = Pod(name, price, hours, disk, now)
        if state.committed() + plan.worst > CAP:
            raise Refused(f"spent {state.committed():.2f} + worst case {plan.worst:.2f} would pass {CAP:.2f} dollars")
        if state.balances[-1] < plan.worst:
            raise Refused("the balance does not cover the worst case")

        request = {**{k: v for k, v in body.items() if k != "gpu"}, "name": name, "cloud": "SECURE", "disk": disk,
                   "gpu": {**body.get("gpu", {}), "id": gpu, "count": 1},
                   "env": {**body.get("env", {}), "PAKKA_DEADLINE": str(int(plan.deadline)), "PAKKA_LIMIT": str(int(hours * 3600))},
                   "stopAt": stamp(plan.deadline + STOP_AFTER), "restarts": {"policy": "NEVER", "terminateOnExit": True}}
        self.ledger.add("intent", name=name, price=price, hours=hours, disk=disk, start=now, gpu=gpu, worst=round(plan.worst, 4))
        pod = None
        try:
            pod = self.api.create(request, key=name)
            self.ledger.add("created", name=name, id=pod["id"], price=pod.get("cost"))
            wrong = self.differences(pod, request, price)
            if wrong:
                raise Refused("the Pod is not what was asked for: " + "; ".join(wrong))
            return pod
        except ApiError as e:
            if e.refused:  # nothing exists and nothing will
                self.close(plan, now, "Runpod refused the request")
                raise Refused(str(e)) from None
            self.end_by_name(name, "the answer to the request was lost")
            raise
        except BaseException:
            if pod and pod.get("id"):
                self.end(pod["id"], name, "start was not completed")
            else:
                self.end_by_name(name, "start was not completed")
            raise

    @staticmethod
    def differences(pod: dict, asked: dict, price: float) -> list[str]:
        out, stop = [], seconds(pod.get("stopAt"))
        cost = pod.get("cost")
        if pod.get("name") != asked["name"]:
            out.append("other name")
        if not isinstance(cost, (int, float)) or cost > price * 1.001:
            out.append(f"price {cost} instead of {price}")
        if stop is None or stop > seconds(asked["stopAt"]) + 5:
            out.append(f"stop time {pod.get('stopAt')}")
        rule = pod.get("restarts") or {}
        if rule.get("policy") != "NEVER" or rule.get("terminateOnExit") is not True:
            out.append("restart policy")
        if any((pod.get("mounts") or {}).values()):
            out.append("it has a volume")
        if pod.get("locked") or pod.get("cloud") != "SECURE":
            out.append("locked or not on the secure cloud")
        return out

    # -- end ---------------------------------------------------------------------------------------------------------
    def close(self, pod: Pod, end: float, why: str) -> None:
        cost, disk = pod.cost_until(end)
        self.ledger.add("closed", name=pod.name, end=end, cost=round(cost, 5), disk_cost=round(disk, 5), why=why)

    def end(self, pod_id: str, name: str, why: str, tries: int = 5) -> None:
        """Terminate, and believe it only when Runpod no longer knows the Pod."""
        if not name.startswith(PREFIX):
            raise PermissionError("not a Pod of this project")
        pod = self.ledger.read().pods.get(name)
        if pod and why not in pod.why:
            self.ledger.add("ending", name=name, why=why)
        for i in range(tries):
            if i:
                self.sleep(min(2 ** i, 10))
            with contextlib.suppress(ApiError):
                self.api.delete(pod_id)
            with contextlib.suppress(ApiError):
                if self.api.pod(pod_id) is None:
                    if pod and pod.end is None:
                        self.close(pod, self.api.now(), why)
                    return
            if i >= 1:  # a stopped Pod without a volume costs nothing
                with contextlib.suppress(ApiError):
                    self.api.stop(pod_id)
        raise NotEnded(f"{name} ({pod_id}) could not be terminated")

    def end_by_name(self, name: str, why: str) -> None:
        """For a request whose answer was lost. If the Pod does not show up, its worst case stays on the ledger."""
        for i in range(3):
            self.sleep(3 * i)
            with contextlib.suppress(ApiError):
                found = [p for p in self.api.pods() if p.get("name") == name]
                for p in found:
                    self.end(p["id"], name, why)
                if found:
                    return

    # -- watchdog ----------------------------------------------------------------------------------------------------
    def heartbeat(self) -> float | None:
        try:
            return float((self.ledger.home / "heartbeat").read_text())
        except (OSError, ValueError):
            return None

    def watch(self) -> list[str]:
        """One round. Returns what it did; raises NotEnded if a Pod that should be gone is still there."""
        with self.ledger.lock("watch", wait=False):
            return self._watch()

    def _watch(self) -> list[str]:
        did, failed = [], []
        live = [p for p in self.api.pods() if ours(p) and p.get("status") != "TERMINATED"]
        now = self.api.now()
        state = self.ledger.read()
        try:
            if not state.damage:
                self.read_balance(state)
        except (ApiError, KeyError, TypeError, ValueError) as e:
            did.append(f"no balance: {e}")
        for p in live:  # what Runpod knows and the ledger does not yet
            mine = state.pods.get(p["name"])
            if mine and mine.end is None and not state.damage:
                if mine.id is None:
                    self.ledger.add("created", name=mine.name, id=p["id"], price=p.get("cost"))
                if isinstance(p.get("cost"), (int, float)) and p["cost"] > mine.price * 1.001:
                    self.ledger.add("price", name=mine.name, price=p["cost"])
        state = self.ledger.read()
        everything = state.damage
        if state.drop >= CAP:
            everything = f"the balance has fallen by {state.drop:.2f} dollars"
        elif state.committed() > CAP:
            everything = f"the worst case is now {state.committed():.2f} dollars"
        for p in live:
            why = everything or self.reason(p, state.pods.get(p["name"]), now)
            if why:
                try:
                    self.end(p["id"], p["name"], why, tries=3)
                    did.append(f"terminated {p['name']}: {why}")
                except (NotEnded, ApiError) as e:
                    failed.append(str(e))
        seen = {p["name"] for p in live}
        for mine in state.open:
            if mine.name in seen or state.damage:
                continue
            if mine.id is None:
                if now - mine.start > UNSEEN:
                    self.close(mine, mine.start + UNSEEN, "never seen; paid as if it had run until now")
                    did.append(f"wrote off {mine.name}")
            elif self.api.pod(mine.id) is None:
                self.close(mine, min(now, mine.deadline + SPARE) if now > mine.start else now, "gone")
                did.append(f"closed {mine.name}")
        if failed:
            raise NotEnded("; ".join(failed + did))
        (self.ledger.home / "heartbeat").write_text(str(time.time()))
        return did

    @staticmethod
    def reason(p: dict, mine: Pod | None, now: float) -> str | None:
        if mine is None:
            return "not in the ledger"
        if mine.end is not None:
            return "closed in the ledger"
        if mine.why:
            return mine.why[0]
        born = seconds(p.get("createdAt"))
        if now >= mine.deadline + WATCH_AFTER or (born and now >= born + mine.hours * 3600 + WATCH_AFTER):
            return "past its limit"
        if p.get("status") in ("EXITED", "ERROR"):
            return "it no longer runs"
        stop = seconds(p.get("stopAt"))
        if stop is None or stop > mine.deadline + STOP_AFTER + 5:
            return "its stop time is missing or was moved"
        return None

    def kill(self) -> None:
        for p in self.api.pods():
            if ours(p):
                self.end(p["id"], p["name"], "kill")

    def status(self) -> dict:
        s, now = self.ledger.read(), time.time()
        beat = self.heartbeat()
        return {"cap": CAP, "spent": round(s.spent(now), 3), "with worst cases": round(s.committed(), 3),
                "balance fell by": round(s.drop, 3), "balance": s.balances[-1] if s.balances else None, "problem": s.damage,
                "watchdog ran, seconds ago": None if beat is None else round(now - beat),
                "pods": [{"name": p.name, "id": p.id, "price": p.price, "start": stamp(p.start),
                          "stop": p.end and stamp(p.end), "limit": stamp(p.deadline), "cost": round(p.cost, 4),
                          "disk cost": round(p.disk_cost, 4)} for p in s.pods.values()]}


def main(argv: list[str]) -> int:
    guard = Guard()
    if argv == ["init"]:
        guard.init()
    elif argv == ["watch"]:
        try:
            did = guard.watch()
        except (NotEnded, ApiError, Refused) as e:
            print(stamp(time.time()), type(e).__name__, e, flush=True)
            return 1
        if did:
            print(stamp(time.time()), *did, sep="\n  ", flush=True)
        return 0
    elif argv == ["kill"]:
        guard.kill()
    elif argv != ["status"]:
        print(__doc__)
        return 2
    print(json.dumps(guard.status(), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
