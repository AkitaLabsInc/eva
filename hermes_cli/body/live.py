"""Half-second NetBSD observations with one writer and local, read-only subscribers."""
from __future__ import annotations

import json
import logging
import socket
import stat
import threading
import time
from collections import deque
from contextlib import contextmanager
from pathlib import Path

from agent.memory_provider import spawn_context_thread
from hermes_cli.body import alerts, store
from hermes_platform.host import vitals
from hermes_platform.host.netbsd import appliance, sensors
from utils.files import atomic_json_write

_PERIOD = 0.5
_THRESHOLDS = {"cpu": (95, 80), "memory": (92, 88)}
_MARKER = Path("/var/run/eva_body.enabled")
logger = logging.getLogger(__name__)


class Tracker:
    """Require continuous evidence on a monotonic clock, including for recovery."""

    def __init__(self, boot: int, previous: dict | None = None):
        self.boot = boot
        saved = previous if previous and previous.get("boot") == boot else {}
        self.active = {key for key in saved.get("active", []) if key in _THRESHOLDS}
        self.events = deque(saved.get("events", []), maxlen=48)
        self.since: dict[str, float] = {}
        self.window: deque[tuple[float, float | None, float | None]] = deque(maxlen=241)
        self.gaps = 0

    def _crossed(self, key: str, value: float | None, now: float) -> bool:
        high, low = _THRESHOLDS[key]
        active = key in self.active
        if value is None or (value >= low if active else value < high):
            self.since.pop(key, None)
            return False
        if now - self.since.setdefault(key, now) < (10 if active else 5):
            return False
        del self.since[key]
        if active:
            self.active.remove(key)
        else:
            self.active.add(key)
        return True

    def observe(self, now: float, at_ms: int, cpu: float | None, memory: float | None) -> dict:
        if self.window and not 0 < now - self.window[-1][0] <= 1.5:
            self.since.clear()
            self.gaps += 1
        self.window.append((now, cpu, memory))
        while self.window[0][0] < now - 120:
            self.window.popleft()
        changes = []
        for key, value in (("cpu", cpu), ("memory", memory)):
            if self._crossed(key, value, now):
                changes.append(key)
                self.events.append({"at_ms": at_ms, "metric": key, "value": value, "high": key in self.active})
        return {"boot": self.boot, "at_ms": at_ms, "cpu_pct": cpu, "memory_pct": memory,
                "peak_cpu_pct": max((r[1] for r in self.window if r[1] is not None), default=None),
                "peak_memory_pct": max((r[2] for r in self.window if r[2] is not None), default=None),
                "window_samples": len(self.window), "gaps": self.gaps, "active": sorted(self.active),
                "crossings": changes, "events": list(self.events)}


def _message(event: dict) -> str:
    label = "Live alert" if event["high"] else "Live recovery"
    return f"{label} {event['metric']} at {event['value']:g}% on {store.timestamp(event['at_ms'] // 1000)}."


def notices(state: dict, reading: dict) -> list[str]:
    """Hand off fast events to the sampler's existing Inbox budget, including short incidents."""
    cutoff = state.get("live_event_ms", 0)
    changes = []
    for event in reading.get("events", []):
        if (not isinstance(event, dict) or event.get("metric") not in ("cpu", "memory")
                or type(event.get("value")) not in (float, int) or not 0 <= event["value"] <= 100
                or type(event.get("high")) is not bool or type(event.get("at_ms")) is not int
                or not cutoff < event["at_ms"] <= reading["at_ms"]):
            continue
        changes.append(_message(event))
        state["live_event_ms"] = max(state.get("live_event_ms", 0), event["at_ms"])
    return changes


def read(folder: Path, boot: int | None, now: int) -> dict:
    try:
        path = folder / "watch.json"
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 16384:
            return {"status": "unavailable"}
        row = json.loads(path.read_bytes())
    except (OSError, ValueError, RecursionError):
        return {"status": "unavailable"}
    if not isinstance(row, dict) or type(row.get("at_ms")) is not int:
        return {"status": "unavailable"}
    age = now - row["at_ms"] // 1000
    if boot is None or row.get("boot") != boot or not 0 <= age <= 75:
        return {"status": "stale"}
    return {**row, "age_seconds": age, "status": "fresh"}


def handoff(folder: Path, row: dict) -> None:
    """Claim the same delivery cursor as cron. A busy sampler picks up the saved events."""
    if not appliance.inbox_enabled():
        return
    try:
        with store.exclusive(folder):
            state = store.load(folder)
            if state.get("last", {}).get("boot") != row["boot"]:
                return
            changes = notices(state, row)
            if changes:
                at = row["at_ms"] // 1000
                events = alerts.notify(state, at, changes)
                store.save(folder, state)
                store.journal(folder, at, events)
    except BlockingIOError:
        return
    except (ValueError, OSError) as exc:
        logger.warning("Live notification deferred to sampler (%s)", type(exc).__name__)


def _send(server: socket.socket, clients: set[socket.socket], row: dict) -> None:
    # A slow or disconnected subscriber can lose its stream, never stall the watchdog.
    for _ in range(8):
        try:
            client, _ = server.accept()
        except BlockingIOError:
            break
        if len(clients) >= 8:
            client.close()
            continue
        client.setblocking(False)
        clients.add(client)
    if not clients:
        return
    frame = (json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n").encode()
    for client in clients.copy():
        try:
            client.sendall(frame)
        except OSError:
            clients.remove(client)
            client.close()


@contextmanager
def channel(folder: Path):
    path = folder / "watch.sock"
    with store.writer_lock(folder, ".watch.lock"), socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        # Only the lock owner can retire a leftover socket after a crash.
        if path.is_socket() and not path.is_symlink():
            path.unlink()
        server.bind(str(path))
        clients: set[socket.socket] = set()
        try:
            path.chmod(0o600)
            server.setblocking(False)
            server.listen(8)
            yield lambda row: _send(server, clients, row)
        finally:
            for client in clients:
                client.close()
            path.unlink(missing_ok=True)


def follow(folder: Path, limit: int, as_json: bool) -> None:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(4)
        try:
            client.connect(str(folder / "watch.sock"))
        except OSError as exc:
            raise ValueError("Live stream unavailable. Check /etc/rc.d/eva_body status and eva host setup.") from exc
        with client.makefile("rb") as incoming:
            for _ in range(limit):
                raw = incoming.readline(16384)
                if not raw.endswith(b"\n"):
                    raise ValueError("The live stream closed before the requested readings arrived.")
                row = json.loads(raw)
                print(raw.decode().strip() if as_json else _line(row), flush=True)


def _line(row: dict) -> str:
    values = []
    for key in _THRESHOLDS:
        value = row[key + "_pct"]
        values.append(f"{key} {value:g}%" if value is not None else f"{key} unavailable")
    stamp = store.timestamp(row["at_ms"] // 1000)[:19] + f".{row['at_ms'] % 1000:03}Z"
    return f"{stamp}  " + "  ".join(values) + "  " + ", ".join(row["active"])


class _Recorder:
    """Keep one pending heartbeat and the most recent crossings during slow disk I/O."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.ready = threading.Condition()
        self.pending: dict | None = None
        self.events: deque[dict] = deque(maxlen=48)
        self.stopping = False
        self.worker = spawn_context_thread(self._write, name="eva-watch-recorder")

    def __enter__(self):
        self.worker.start()
        return self

    def __exit__(self, *exc):
        with self.ready:
            self.stopping = True
            self.ready.notify()
        # Do not release the publisher lock while a previous writer can still replace watch.json.
        self.worker.join()

    def submit(self, row: dict) -> None:
        if not self.worker.is_alive():
            raise OSError("Live monitor recorder stopped")
        with self.ready:
            if count := len(row["crossings"]):
                self.events.extend(row["events"][-count:])
            self.pending = row
            self.ready.notify()

    def _write(self) -> None:
        backlog: deque[dict] = deque(maxlen=48)
        while True:
            with self.ready:
                self.ready.wait_for(lambda: self.pending is not None or self.stopping)
                if self.pending is None:
                    return
                row, self.pending = self.pending, None
                backlog.extend(self.events)
                self.events.clear()
            try:
                atomic_json_write(self.folder / "watch.json", row, mode=0o600, indent=None, allow_nan=False)
                if backlog:
                    store.journal(self.folder, row["at_ms"] // 1000, [_message(event) for event in backlog])
                    backlog.clear()
            except OSError as exc:
                logger.warning("Live recording deferred until next heartbeat (%s)", type(exc).__name__)


def _run(folder: Path, boot: int, marker: Path) -> None:
    with channel(folder) as publish, _Recorder(folder) as recorder:
        tracker = Tracker(boot, read(folder, boot, int(time.time())))
        vitals.cpu_percent(0)  # prime the delta before the first interval
        next_write = 0.0
        delivery = None
        due = time.monotonic() + _PERIOD
        while marker.is_file():
            time.sleep(max(0, due - time.monotonic()))
            now = time.monotonic()
            due = max(due + _PERIOD, now + _PERIOD / 2)
            cpu = vitals.cpu_percent(0)
            memory = vitals.memory().percent_used
            row = tracker.observe(now, time.time_ns() // 1_000_000, cpu, memory)
            publish(row)
            if now >= next_write or row["crossings"]:
                recorder.submit(row)
                next_write = now + 30
            if row["crossings"] and (delivery is None or not delivery.is_alive()):
                delivery = spawn_context_thread(handoff, name="eva-watch-inbox", args=(folder, row))
                delivery.start()


def supervise(folder: Path) -> None:
    if folder != Path("/srv/eva-home/body") or not _MARKER.is_file():
        raise ValueError("The EvaOS service starts the watchdog. Use eva host watch to follow it.")
    boot = sensors.boot_identity(sensors.boot_reading(), store.load(folder).get("last", {}))["boot"]
    if boot is None:
        raise ValueError("No kernel boot timestamp for live readings.")
    _run(folder, boot, _MARKER)
