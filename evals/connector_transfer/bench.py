"""Measure Eva's connector pull on synthetic data. No network, account or real files required.

Run at repository root with the test interpreter: python evals/connector_transfer/bench.py
The timed workload injects a fixed delay per GET. Measure heap separately so allocation
tracing does not affect the timing. Counts include the shared transfer session and staging.
"""

from __future__ import annotations

import hashlib
import json
import statistics
import sys
import tempfile
import threading
import time
import tracemalloc
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.connectors.gateway.client import ConnectorClient
from tools.connectors.gateway.downloads import Destination, pull
from tools.connectors.gateway.file_paths import Location
from tools.connectors.gateway.wire import DeliveredFile


def measure(files: int, objects: int, size: int, delay: float, *, heap: bool = False) -> dict:
    payload = b"X" * size
    digest = hashlib.sha256(payload).hexdigest()
    entries = [
        DeliveredFile(
            name=f"{i}.bin", path=f"{i}.bin", size=size, mimetype="application/octet-stream",
            url=f"https://storage.example.test/{i % objects}", sha256=digest,
        )
        for i in range(files)
    ]
    calls = 0
    lock = threading.Lock()

    def storage(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        with lock:
            calls += 1
        if delay:
            time.sleep(delay)
        return httpx.Response(200, content=payload)

    client = ConnectorClient(storage_factory=lambda: httpx.Client(transport=httpx.MockTransport(storage)))
    times = []
    with tempfile.TemporaryDirectory() as tmp:
        for index in range(1 if heap else 5):
            target = Path(tmp) / f"download-{index}"
            dest = Destination(Location(str(target), target), "directory")
            calls = 0
            if heap:
                tracemalloc.start()
            start = time.perf_counter()
            receipt = pull(client, entries, dest)
            times.append(time.perf_counter() - start)
            if heap:
                peak = tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
            if receipt["bytes"] != files * size or any((target / item.name).read_bytes() != payload for item in entries):
                raise RuntimeError("Incorrect output")
    metric = {"peak_python_bytes": peak} if heap else {"median_ms": round(statistics.median(times) * 1000, 1)}
    return {"files": files, "objects": objects, "requests": calls, "body_bytes": calls * size, **metric}


if __name__ == "__main__":
    measure(2, 2, 1, 0)
    for count in (64, 8):
        print(json.dumps(measure(64, count, 256 * 1024, 0.01)), flush=True)
    print(json.dumps(measure(5000, 5000, 32, 0, heap=True)))
