"""Run explicitly with pytest -s. Never classify loopback results as LAN results."""

import asyncio
import json
import math
import os
import platform
import socket
import ssl
import statistics
import subprocess
import sys
import time
from contextlib import AsyncExitStack, contextmanager
from pathlib import Path

import pytest
from websockets.asyncio.client import connect as open_socket

from server.database import connect
from server.identity import register, sign_in
from server.invitations import issue_invitation

MESSAGES = 100
STARTS = 20
PROBE = Path(__file__).with_name("qt_probe.py").resolve()


def summarize(values, goal):
    ordered = sorted(values)
    if not ordered or not all(math.isfinite(x) and x > 0 for x in ordered):
        raise ValueError("Missing or invalid measurements")
    p95 = ordered[math.ceil(95 * len(ordered) / 100) - 1]
    return {
        "n": len(ordered),
        "median": statistics.median(ordered),
        "p95": p95,
        "max": ordered[-1],
        "target_below": goal,
        "below": p95 < goal,
    }


def test_nearest_rank_and_strict_threshold():
    assert summarize(range(20, 0, -1), 19) == {
        "n": 20,
        "median": 10.5,
        "p95": 19,
        "max": 20,
        "target_below": 19,
        "below": False,
    }
    assert summarize([1] * 19 + [300], 200)["below"]
    assert summarize(range(1, 22), 200)["p95"] == 20
    for invalid in ([], [0], [-1], [float("nan")]):
        with pytest.raises(ValueError):
            summarize(invalid, 200)


def command(role, port=0, interval=0):
    return [
        sys.executable,
        "-I",
        str(PROBE),
        role,
        str(port),
        str(MESSAGES),
        str(interval),
    ]


def startup_samples(folder):
    samples = []
    for _ in range(STARTS):
        before = time.perf_counter_ns()
        result = subprocess.run(
            command("startup"), cwd=folder, capture_output=True, check=True, timeout=20
        )
        samples.append((int(result.stdout) - before) / 1e9)
    return samples


async def wait_for(folder, workers, files, timeout=30):
    deadline = time.monotonic() + timeout
    while not all((folder / file).exists() for file in files):
        for worker in workers:
            if worker.poll() is not None:
                raise RuntimeError(
                    f"{worker.args[3]} exited early ({worker.returncode})"
                )
        if time.monotonic() > deadline:
            raise TimeoutError(f"Waiting for {files}")
        await asyncio.sleep(0.02)


@contextmanager
def process(folder, role, port, interval=0):
    with subprocess.Popen(command(role, port, interval), cwd=folder) as proc:
        try:
            yield proc
        finally:
            (folder / f"{role}.stop").touch()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise
            if proc.returncode:
                raise RuntimeError(f"{role} exited {proc.returncode}")


async def run_chat(folder, ca, port, interval):
    peers = []
    context = ssl.create_default_context(cafile=str(ca))
    with connect(folder / "test.sqlite") as db:
        for name in ["alice", "bob"] + [f"peer{i}" for i in range(18)]:
            register(db, name, "test-only", issue_invitation(db))
            if name.startswith("peer"):
                peers.append(sign_in(db, name, "test-only", lifetime=300))
    async with AsyncExitStack() as stack:
        workers = [stack.enter_context(process(folder, "server", port))]
        await wait_for(folder, workers, ["server.ready"])
        sockets = []
        for i, session in enumerate(peers):
            ws = await stack.enter_async_context(
                open_socket(
                    f"wss://127.0.0.1:{port}/ws",
                    ssl=context,
                    proxy=None,
                    max_queue=32,
                    close_timeout=2,
                    additional_headers={"Authorization": "Bearer " + session.token},
                )
            )
            ready = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
            assert ready["type"] == "ready"
            assert ready["payload"]["login"] == f"peer{i}"
            sockets.append(ws)
        for role in ("bob", "alice"):
            workers.append(stack.enter_context(process(folder, role, port, interval)))
        await wait_for(folder, workers, ["bob.ready", "alice.ready"])
        (folder / "begin").touch()
        await wait_for(
            folder,
            workers,
            ["bob.times", "alice.times"],
            timeout=30 + MESSAGES * interval / 1000,
        )
        (folder / "end").touch()
        for ws in sockets:
            await ws.send(
                json.dumps({"version": 1, "id": "end", "type": "ping", "payload": {}})
            )
        for ws in sockets:
            while True:
                event = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
                if event["type"] == "pong":
                    assert event["payload"]["request_id"] == "end"
                    break
                assert event["type"] == "presence"
                assert event["payload"]["status"] == "online"
    with connect(folder / "test.sqlite") as db:
        assert db.execute("SELECT count(*) FROM messages").fetchone() == (MESSAGES,)
    sent, received = [
        json.loads((folder / f"{role}.times").read_text()) for role in ("alice", "bob")
    ]
    assert len(sent) == len(received) == MESSAGES
    return [(end - start) / 1e6 for start, end in zip(sent, received, strict=True)]


def report(folder, samples):
    limits = {"startup_s": 5, "delivery_ms": 200}
    print(platform.platform(), platform.processor(), os.cpu_count(), sys.version)
    for name, series in samples.items():
        print(name, json.dumps(summarize(series, limits.get(name, 150))))
    (folder / "samples.json").write_text(json.dumps(samples))
    print("Samples:", folder / "samples.json")


def test_windows_startup(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    report(tmp_path, {"startup_s": startup_samples(tmp_path)})


@pytest.mark.parametrize("interval", [500, 150])
def test_windows_loopback(tmp_path, tls_files, monkeypatch, interval):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    print("Message interval (ms):", interval)
    samples = {
        "delivery_ms": asyncio.run(run_chat(tmp_path, tls_files[0], port, interval))
    }
    for role in ("alice", "bob", "server"):
        memory = json.loads((tmp_path / f"{role}.ram").read_text())
        assert len(memory) >= 100
        samples[role + "_MB"] = [value / 1_000_000 for value in memory]
    report(tmp_path, samples)
