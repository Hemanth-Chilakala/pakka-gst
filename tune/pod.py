"""One Pod for the training, always through infra.runpod.guard. Runs on pakka-vm.

    python -m tune.pod test-timer          a cheap Pod that has to end by its own timer
    python -m tune.pod test-watchdog       a cheap Pod without a timer, which the watchdog has to end
    python -m tune.pod start --gpu "NVIDIA A40" --hours 1 --max-price 0.6 [--disk 60]
    python -m tune.pod ssh ID              prints how to reach it
    python -m tune.pod end ID              terminates it and closes it in the ledger
    python -m tune.pod run JOB.sh --data ROOT --gpu ... --hours ... --max-price ... --home FOLDER
                                           the whole way: start, copy code and data, run tune/JOB.sh there, bring /workspace/out home all the
                                           time, end the Pod. Ends it too when anything fails or this program is stopped.

The Pod runs an SSH server that lets in one key made for this purpose on the VM. The code and the data are copied to it from
the VM. The Hugging Face token travels only in the Pod's environment (a job reads it from there). The main process stops at the guard's deadline, and
with it the container and the Pod; it also stops as soon as /workspace/STOP exists.
"""
from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
import time
from pathlib import Path

from infra.runpod.guard import Guard, stamp

IMAGE = "ubuntu:24.04"          # small, so the Pod can be reached after 20 seconds; the job installs torch
KEY = Path("~/work/T/pod_key").expanduser()

SSHD = r"""set +x; mkdir -p /run/sshd /root/.ssh /workspace; chmod 700 /root/.ssh
export DEBIAN_FRONTEND=noninteractive
for i in 1 2 3 4 5 6; do
  command -v sshd >/dev/null && command -v rsync >/dev/null && command -v python3 >/dev/null && break
  timeout 60 apt-get -o Acquire::Retries=2 -o Acquire::http::Timeout=10 -o Acquire::ForceIPv4=true update -q && timeout 150 apt-get -o Acquire::ForceIPv4=true install -y -q --no-install-recommends openssh-server rsync python3-venv ca-certificates
  [ $i -ge 2 ] && sed -i 's|http://archive.ubuntu.com|http://azure.archive.ubuntu.com|; s|http://security.ubuntu.com|http://azure.archive.ubuntu.com|' /etc/apt/sources.list.d/*.sources
done
printf '%s\n' "$POD_KEY" > /root/.ssh/authorized_keys; chmod 600 /root/.ssh/authorized_keys
ssh-keygen -A >/dev/null; $(command -v sshd) -o PasswordAuthentication=no -o PermitRootLogin=prohibit-password
echo ready
"""
TIMER = r"""left=$((PAKKA_DEADLINE - $(date +%s))); [ "$left" -gt "$PAKKA_LIMIT" ] && left=$PAKKA_LIMIT; [ "$left" -lt 1 ] && exit 0
export left; end=$((SECONDS + left)); while [ $SECONDS -lt $end ] && [ ! -e /workspace/STOP ]; do sleep 2; done; exit 0
"""
FOREVER = "while true; do sleep 5; done\n"


def key() -> str:
    if not KEY.exists():
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "pod", "-f", str(KEY)], check=True)
    return KEY.with_suffix(".pub").read_text().strip()


def start(gpu: str, hours: float, max_price: float, disk: int, image: str, script: str, token: bool, extra: dict | None = None) -> dict:
    env = {"POD_KEY": key()}
    if token:
        env["HF_TOKEN"] = Path("~/.secrets/hf_token").expanduser().read_text().strip()
    body = {"image": image, "entrypoint": ["bash", "-c"], "cmd": [script], "env": env, "ports": ["22/tcp"], **(extra or {})}
    pod = Guard().start(gpu, hours, disk, body, max_price)
    print(json.dumps({k: v for k, v in pod.items() if k not in ("env", "cmd", "entrypoint")}), flush=True)
    return pod


def wait_gone(pod_id: str, limit: float) -> bool:
    api, t0 = Guard().api, time.time()
    while time.time() - t0 < limit:
        try:
            p = api.pod(pod_id)
        except Exception as e:  # the next round asks again
            print(type(e).__name__, flush=True)
            p = {}
        print(f"{time.time() - t0:5.0f} s", "gone" if p is None else p.get("status"), flush=True)
        if p is None:
            return True
        time.sleep(15)
    return False


def ssh(host: str, port: int) -> list[str]:
    return ["ssh", "-i", str(KEY), "-p", str(port), "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR",
            "-o", "ConnectTimeout=10", "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=4", f"root@{host}"]


def copy(way: list[str], source: list[str], target: str, *more: str) -> int:
    return subprocess.run(["rsync", "-a", "--partial", *more, "-e", " ".join(way[:-1]), *source, target], stdout=subprocess.DEVNULL).returncode


def run(a) -> int:
    for stop in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(stop, lambda *_: sys.exit(1))
    root, t0 = Path(__file__).resolve().parents[1], time.time()
    say = lambda *x: print(f"{(time.time() - t0) / 60:6.1f} min", *x, flush=True)
    ended = ""
    pod, ok = start(a.gpu, a.hours, a.max_price, a.disk, a.image, SSHD + TIMER, True, {"gpu": {"minCudaVersion": a.cuda}}), False
    try:
        api, way = Guard().api, None
        while way is None or subprocess.run([*way, "true"], capture_output=True).returncode:
            if time.time() - t0 > 240:
                raise TimeoutError("the Pod cannot be reached")
            time.sleep(5)
            try:
                direct = ((api.pod(pod["id"]) or {}).get("ssh") or {}).get("direct")
            except Exception as e:
                say(type(e).__name__)
                continue
            way = ssh(direct["host"], direct["port"]) if direct else None
        say("reached")
        there = way[-1] + ":/workspace/"
        if copy(way, [str(root / x) for x in ("pakka", "tune", "bench")], there + "code/", "--mkpath", "--exclude", "__pycache__", "--exclude", "manifests", "--exclude", "smoke"):
            raise RuntimeError("the code could not be copied")
        # Starts with the slow downloads, and goes on when this connection is lost.
        job = f"rm -f /workspace/exit; setsid nohup bash -c 'bash /workspace/code/tune/{a.id} > /workspace/job.log 2>&1; echo $? > /workspace/exit' > /dev/null 2>&1 < /dev/null &"
        if subprocess.run([*way, job]).returncode:
            raise RuntimeError("the job could not be started")
        say("job started")
        if copy(way, [str(Path(a.data).expanduser()) + "/"], there + "data/", "--mkpath", "--copy-links", "--exclude", "parts") or subprocess.run([*way, "touch /workspace/DATA"]).returncode:
            raise RuntimeError("the data could not be copied")
        say("data copied")
        home = Path(a.home).expanduser()
        home.mkdir(parents=True, exist_ok=True)
        lost, last = 0, False
        while True:
            last = subprocess.run([*way, "test -e /workspace/exit"], capture_output=True).returncode == 0       # asked before the copy, so nothing is missed
            code = copy(way, [there + "out", there + "job.log"], str(home) + "/", "--ignore-missing-args")
            lost = lost + 1 if code else 0
            if last and not lost or lost > 25:
                break
            time.sleep(20)
        ended = subprocess.run([*way, "cat /workspace/exit"], capture_output=True, text=True).stdout.strip()
        say("job ended with", ended or "?")
        ok = ended == "0"
    finally:
        for stop in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):       # nothing may interrupt the end of the Pod
            signal.signal(stop, signal.SIG_IGN)
        g = Guard()
        g.end(pod["id"], pod["name"], "work done" if ok else "job failed or was stopped", tries=8)
        say("Pod gone:", g.api.pod(pod["id"]) is None, "spent in all:", g.status()["spent"])
    return 0 if ok else 9 if ended == "9" else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["test-timer", "test-watchdog", "start", "ssh", "end", "run"])
    ap.add_argument("id", nargs="?")
    ap.add_argument("--gpu")
    ap.add_argument("--hours", type=float)
    ap.add_argument("--max-price", type=float, default=0.3)
    ap.add_argument("--disk", type=int, default=60)
    ap.add_argument("--image", default=IMAGE)
    ap.add_argument("--data")
    ap.add_argument("--home")
    ap.add_argument("--cuda", default="12.8", help="oldest CUDA version of the host's driver that will do")
    a = ap.parse_args()
    if a.what.startswith("test"):
        script = SSHD + TIMER if a.what == "test-timer" else SSHD + FOREVER
        pod = start(a.gpu, a.hours or 0.06, a.max_price, 10, IMAGE, script, False)
        print("started", stamp(time.time()), flush=True)
        ok = wait_gone(pod["id"], (a.hours or 0.06) * 3600 + 400)
        print("ended by itself or by the watchdog" if ok else "STILL THERE")
        return 0 if ok else 1
    if a.what == "start":
        start(a.gpu, a.hours, a.max_price, a.disk, a.image, SSHD + TIMER, True)
    elif a.what == "run":
        for _ in range(3):
            if (code := run(a)) != 9:                   # 9: the host's line is too slow; the next Pod may be elsewhere
                return code
        return 9
    elif a.what == "ssh":
        pod = Guard().api.pod(a.id)
        print(json.dumps({k: v for k, v in (pod or {}).items() if k not in ("env", "cmd", "entrypoint")}))
    elif a.what == "end":
        g = Guard()
        name = next(p.name for p in g.ledger.read().pods.values() if p.id == a.id)
        g.end(a.id, name, "work done")
        print("gone")
    return 0


if __name__ == "__main__":
    sys.exit(main())
