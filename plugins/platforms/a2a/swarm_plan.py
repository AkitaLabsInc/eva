"""Swarm planner, shared blackboard and resumable DAG execution (Phase 2 of the swarm layer).

Three tools on the ``a2a`` toolset:

- ``swarm_plan``  — validate a task DAG (ids, dependencies, cycles), store it in the ledger and
                    show which capability each task will reach on the current swarm
- ``swarm_run``   — execute (or resume) a plan as prerequisites finish. Each task goes to
                    its capability-matched peers ranked online-first then by latency, with
                    retries/failover; completed tasks are skipped on re-run (idempotent), failed
                    tasks are retried, dependents of failures become blocked
- ``swarm_board`` — read the blackboard: saved plans, a plan's task statuses, or one task's
                    full output

The ledger lives under Eva's home (``a2a_swarm/plans/<plan_id>.json``), so plans survive
restarts and context compaction. Execution never invents peer transport details: dispatch and
card trust are ``swarm``/``tools``/``security``.
"""

from __future__ import annotations

import errno
import hashlib
import json
import re
import sys
import time
from collections.abc import Iterator
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from contextvars import copy_context
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

from hermes_constants import get_hermes_home, mkdir_under_hermes_home

from . import swarm
from .dispatch import POLICY_PROPERTIES, DispatchPolicy, bounded_int

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_-]+)(?:\.([A-Za-z0-9_-]+))?\s*\}\}")
_TASK_FIELDS = ("task_id", "capability", "message", "depends_on", *POLICY_PROPERTIES)


def _str(description: str) -> dict:
    return {"type": "string", "description": description}


# ── ledger (shared blackboard) ────────────────────────────────────────────────


def _plans_dir() -> Path:
    return get_hermes_home() / "a2a_swarm" / "plans"


def _plan_path(plan_id: str) -> Path:
    return _plans_dir() / f"{plan_id}.json"


@contextmanager
def _plan_lock(plan_id: str) -> Iterator[None]:
    """Hold a stable sibling inode while the JSON ledger is atomically replaced.

    Closing the handle (including on process exit) releases the OS lock. Never
    delete this file, as another writer may already have opened it.
    """
    mkdir_under_hermes_home(_plans_dir())
    with _plan_path(plan_id).with_suffix(".lock").open("a+b") as handle:
        try:
            if sys.platform == "win32":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EAGAIN, errno.EACCES):
                raise
            raise BlockingIOError(f"plan '{plan_id}' is busy") from exc
        yield


def _read_plan_file(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("tasks"), dict)
        or not isinstance(data.get("order"), list)
    ):
        return None
    return data


def _load_plan(plan_id: str) -> dict | None:
    if not _ID_RE.match(plan_id):
        return None
    return _read_plan_file(_plan_path(plan_id))


def _save_plan(plan: dict) -> None:
    path = _plan_path(plan["plan_id"])
    mkdir_under_hermes_home(path.parent)
    plan["updated_at"] = time.time()
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _list_plans() -> list[dict]:
    directory = _plans_dir()
    if not directory.is_dir():
        return []
    plans = []
    for path in sorted(directory.glob("*.json")):
        plan = _read_plan_file(path)
        if plan is not None:
            plans.append(plan)
    return plans


# ── plan validation ───────────────────────────────────────────────────────────


def task_context_id(plan_id: str, task_id: str) -> str:
    """Deterministic A2A context id per (plan, task): re-runs reopen the same conversation."""
    return f"swarm-{plan_id}-{task_id}"


def _deps_arg(raw: Any) -> list[str] | None:
    if raw in (None, ""):
        return []
    if isinstance(raw, str):
        raw = [part.strip() for part in raw.split(",") if part.strip()]
    if not isinstance(raw, list):
        return None
    return [str(dep).strip() for dep in raw if str(dep).strip()]


def _normalize_task(item: Any, index: int) -> tuple[dict | None, str]:
    if not isinstance(item, dict):
        return None, f"Error: task #{index} must be an object."
    task_id = str(item.get("id") or item.get("task_id") or "").strip()
    if not _ID_RE.match(task_id):
        return None, f"Error: task #{index} needs an id matching [A-Za-z0-9_-]{{1,64}}."
    message = str(item.get("message") or item.get("task") or "").strip()
    if not message:
        return None, f"Error: task '{task_id}' needs a message."
    deps = _deps_arg(item.get("depends_on"))
    if deps is None:
        return None, f"Error: task '{task_id}' depends_on must be a list of task ids."
    if len(deps) != len(set(deps)):
        return None, f"Error: task '{task_id}' lists a dependency twice."
    try:
        policy = DispatchPolicy.parse(item, default_mode="first")
    except ValueError as exc:
        return None, f"Error: task '{task_id}' — {exc}."
    task = {
        "task_id": task_id,
        "capability": str(item.get("capability") or "*").strip() or "*",
        "message": message,
        "depends_on": deps,
        **policy.task_fields(),
    }
    return task, ""


def _normalize_tasks(raw: Any) -> tuple[dict[str, dict], str]:
    if not isinstance(raw, list) or not raw:
        return {}, "Error: 'tasks' must be a non-empty list of task objects."
    tasks: dict[str, dict] = {}
    for index, item in enumerate(raw, start=1):
        task, error = _normalize_task(item, index)
        if task is None:
            return {}, error
        if task["task_id"] in tasks:
            return {}, f"Error: duplicate task id '{task['task_id']}'."
        tasks[task["task_id"]] = task
    return tasks, ""


def _field_error(task: dict, tasks: dict[str, dict]) -> str:
    for dep, key in _PLACEHOLDER_RE.findall(task["message"]):
        if not key:
            continue
        prefix = f"Error: task '{task['task_id']}' references '{dep}.{key}'"
        if dep not in task["depends_on"]:
            return f"{prefix} without listing '{dep}' in depends_on."
        source = tasks[dep]
        if key not in source.get("json_keys", ()):
            return f"{prefix} but '{dep}' must declare '{key}' in json_keys."
        if source["mode"] == "all":
            return f"{prefix} but mode 'all' can return multiple JSON objects."
    return ""


def _topo_order(tasks: dict[str, dict]) -> tuple[list[str], str]:
    for task_id, task in tasks.items():
        for dep in task["depends_on"]:
            if dep == task_id:
                return [], f"Error: task '{task_id}' cannot depend on itself."
            if dep not in tasks:
                return [], f"Error: task '{task_id}' depends on unknown task '{dep}'."
        if error := _field_error(task, tasks):
            return [], error
    order: list[str] = []
    pending = set(tasks)
    while pending:
        ready = [
            task_id
            for task_id in tasks
            if task_id in pending and not pending.intersection(tasks[task_id]["depends_on"])
        ]
        if not ready:
            return [], "Error: dependency cycle among tasks: " + ", ".join(sorted(pending)) + "."
        order.extend(ready)
        pending.difference_update(ready)
    return order, ""


def _signature(goal: str, tasks: dict[str, dict]) -> str:
    body = {
        "goal": goal,
        "tasks": [
            {key: tasks[task_id][key] for key in _TASK_FIELDS if key in tasks[task_id]}
            for task_id in sorted(tasks)
        ],
    }
    return json.dumps(body, sort_keys=True, ensure_ascii=False)


def _derived_plan_id(goal: str, tasks: dict[str, dict]) -> str:
    digest = hashlib.sha256(_signature(goal, tasks).encode("utf-8")).hexdigest()
    return "plan-" + digest[:12]


def _raw_tasks(args: dict) -> Any:
    """Task list from args (a JSON string is accepted); omitted means one task = the goal."""
    raw = args.get("tasks")
    if raw in (None, "", []):
        goal = str(args.get("goal") or "").strip()
        capability = str(args.get("capability") or "*").strip() or "*"
        return [{"id": "main", "message": goal, "capability": capability}]
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return "Error: 'tasks' must be a JSON array of task objects."
    return raw


def _reset_task(task: dict) -> None:
    task.update(
        status="pending", result="", error="", peer="", attempts=0, peers_tried=[],
        evidence=[], started_at=None, finished_at=None,
    )


def _plan_doc(plan_id: str, goal: str, tasks: dict[str, dict], order: list[str]) -> dict:
    now = time.time()
    for task_id in order:
        _reset_task(tasks[task_id])
        tasks[task_id]["context_id"] = task_context_id(plan_id, task_id)
    return {
        "plan_id": plan_id,
        "goal": goal,
        "status": "planned",
        "created_at": now,
        "updated_at": now,
        "order": order,
        "tasks": tasks,
    }


# ── execution ─────────────────────────────────────────────────────────────────


def _input_names(task: dict) -> list[str]:
    """Show whole-result handoffs too, including automatically appended prerequisites."""
    fields: dict[str, list[str]] = {}
    for name, key in _PLACEHOLDER_RE.findall(task["message"]):
        fields.setdefault(name, []).append(key)
    names = []
    for dep in task["depends_on"]:
        keys = fields.get(dep)
        if not keys or "" in keys:
            names.append(dep)
        else:
            names.extend(f"{dep}.{key}" for key in dict.fromkeys(keys))
    return names


def _build_task_message(task: dict, tasks: dict[str, dict]) -> str:
    """Task message with ``{{task_id}}`` placeholders filled; un-referenced dependency
    results are appended so a dependent task never needs the orchestrator to paste them."""
    used: set[str] = set()

    def replace(match: re.Match[str]) -> str:
        dep_id, key = match.groups()
        dep = tasks.get(dep_id)
        if dep is not None and dep.get("status") == "done":
            used.add(dep_id)
            if key:
                value = json.loads(dep["result"])[key]
                return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
            return str(dep.get("result") or "")
        return match.group(0)

    message = _PLACEHOLDER_RE.sub(replace, str(task.get("message") or ""))
    extra = []
    for dep_id in task.get("depends_on") or []:
        dep = tasks.get(dep_id) or {}
        if dep_id in used or dep.get("status") != "done":
            continue
        extra.append(f"[{dep_id}]\n{dep.get('result') or ''}")
    if extra:
        message = message.rstrip() + "\n\nResults from prerequisite tasks:\n" + "\n\n".join(extra)
    return message


def _execute_task(task: dict, tasks: dict[str, dict], retries: int) -> dict:
    """Collect evidence across attempts. Never combine votes from different attempts."""
    policy = DispatchPolicy.parse(task, default_mode="first")
    capability = task["capability"]
    targets, matched = swarm._targets(capability, policy=policy)
    state = {"status": "failed", "attempts": 0, "peers_tried": [], "evidence": []}
    if not targets:
        return {**state, "error": swarm._no_targets_error(capability, matched, policy)}
    message = _build_task_message(task, tasks)
    for attempt in range(1, retries + 1):
        decision = swarm._dispatch_result(targets, message, task["context_id"], policy)
        if not decision.replies:
            return {**state, "error": decision.error}
        state["attempts"] = attempt
        state["peers_tried"].extend(reply.peer for reply in decision.replies)
        state["evidence"].extend(decision.evidence(attempt))
        state["error"] = decision.error
        if not decision.error:
            state.update(status="done", peer=", ".join(decision.selected), result=decision.result)
            break
    return state


def _mark_blocked(tasks: dict[str, dict], order: list[str]) -> None:
    for task_id in order:
        task = tasks[task_id]
        if task["status"] in ("done", "running", "failed"):
            continue
        failed = [
            dep for dep in task["depends_on"] if tasks[dep]["status"] in ("failed", "blocked")
        ]
        if failed:
            task["status"] = "blocked"
            task["error"] = "blocked by failed task(s): " + ", ".join(failed)
        elif task["status"] == "blocked":
            _reset_task(task)


def _prerequisites(plan: dict, selected: set[str]) -> set[str]:
    needed = selected.copy()
    for task_id in reversed(plan["order"]):
        if task_id in needed:
            needed.update(plan["tasks"][task_id]["depends_on"])
    return needed


def _consumers(plan: dict, source: str) -> set[str]:
    affected = {source}
    for task_id in plan["order"]:
        if affected.intersection(plan["tasks"][task_id]["depends_on"]):
            affected.add(task_id)
    return affected


@dataclass(frozen=True)
class RunOptions:
    order: tuple[str, ...]
    reset: frozenset[str]
    retries: int
    parallel: int

    @classmethod
    def parse(cls, plan: dict, args: dict) -> RunOptions:
        until = str(args.get("until") or "").strip()
        rerun = str(args.get("rerun") or "").strip()
        force = swarm._flag_arg(args.get("force"))
        for name in (until, rerun):
            if name and name not in plan["tasks"]:
                raise ValueError(f"plan '{plan['plan_id']}' has no task '{name}'")
        if force and (until or rerun):
            raise ValueError("use force alone to reset the entire plan")
        selected = set(plan["order"])
        reset = selected if force else set()
        if rerun:
            reset = _consumers(plan, rerun)
            selected = _prerequisites(plan, reset)
        if until:
            selected = _prerequisites(plan, {until})
            if rerun and rerun not in selected:
                raise ValueError(f"'{until}' does not depend on '{rerun}'")
        return cls(
            tuple(name for name in plan["order"] if name in selected),
            frozenset(reset),
            bounded_int(args.get("retries", 2), "retries", 1, 10),
            bounded_int(args.get("parallel", swarm._MAX_WORKERS), "parallel", 1, swarm._MAX_WORKERS),
        )


def _ready_tasks(tasks: dict[str, dict], order: tuple[str, ...]) -> list[str]:
    return [
        name for name in order
        if tasks[name]["status"] == "pending"
        and all(tasks[dep]["status"] == "done" for dep in tasks[name]["depends_on"])
    ]


def _plan_status(tasks: dict[str, dict]) -> str:
    statuses = {task["status"] for task in tasks.values()}
    if statuses == {"done"}:
        return "done"
    if statuses <= {"done", "pending"}:
        return "paused"
    return "partial" if "done" in statuses else "failed"


def _run_plan(plan: dict, options: RunOptions) -> None:
    tasks = plan["tasks"]
    # Invalidate downstream results even if a checkpoint stops this run early.
    for name in options.reset:
        _reset_task(tasks[name])
    for name in options.order:
        if tasks[name]["status"] != "done":
            _reset_task(tasks[name])
    if plan["status"] == "done" and not options.reset:
        return
    plan["status"] = "running"
    with ThreadPoolExecutor(max_workers=options.parallel) as pool:
        active = {}
        while True:
            _mark_blocked(tasks, plan["order"])
            ready = _ready_tasks(tasks, options.order)[:options.parallel - len(active)]
            if not ready and not active:
                break
            for name in ready:
                tasks[name].update(status="running", started_at=time.time())
            _save_plan(plan)
            # The scheduler alone updates the board. Each worker can only see
            # declared inputs, regardless of when unrelated branches finish.
            for name in ready:
                task = tasks[name]
                inputs = {dep: dict(tasks[dep]) for dep in task["depends_on"]}
                future = pool.submit(copy_context().run, _execute_task, dict(task), inputs, options.retries)
                active[future] = name
            completed, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in completed:
                name = active.pop(future)
                tasks[name].update(future.result(), finished_at=time.time())
    plan["status"] = _plan_status(tasks)
    _save_plan(plan)


# ── rendering ─────────────────────────────────────────────────────────────────


def _capability_note(capability: str, policy: DispatchPolicy) -> str:
    targets, matched = swarm._targets(capability, policy=policy)
    if targets:
        return swarm._route_note(targets, policy)
    if matched:
        detail = "; ".join(f"{name}: {node.get('error') or 'unavailable'}" for name, node in matched)
        return f"no callable peer ({detail})"
    return "NO PEER MATCHES — check the capability and peer filters"


def _snippet(text: str, limit: int = 120) -> str:
    lines = text.strip().splitlines()
    first = lines[0] if lines else ""
    return first if len(first) <= limit else first[: limit - 1] + "…"


def _render_plan(plan: dict) -> str:
    lines = [f"Plan {plan['plan_id']} — {plan['goal']}", f"Status: {plan['status']}"]
    notes: dict[tuple[str, DispatchPolicy], str] = {}
    for index, task_id in enumerate(plan["order"], 1):
        task = plan["tasks"][task_id]
        capability = task["capability"]
        policy = DispatchPolicy.parse(task, default_mode="first")
        key = (capability, policy)
        if key not in notes:
            notes[key] = _capability_note(capability, policy)
        deps = ", ".join(task["depends_on"]) or "-"
        opts = f"mode={task['mode']}" + (f", quorum={task['quorum']}" if task.get("quorum") else "")
        lines.append(
            f"  {index}. {task_id} [capability={capability} → {notes[key]}; "
            f"depends on: {deps}; {opts}]"
        )
    return "\n".join(lines)


def _preview_run(plan: dict, options: RunOptions, as_json: bool) -> str:
    rows = []
    max_calls = 0
    lines = [f"Dry run for {plan['plan_id']} — up to {options.parallel} tasks at a time"]
    for name in plan["order"]:
        task = plan["tasks"][name]
        if name not in options.order:
            action = "invalidate" if name in options.reset else "skip"
        elif name not in options.reset and task["status"] == "done":
            action = "reuse"
        else:
            action = "run"
        row = {"task_id": name, "action": action}
        detail = ""
        if action == "run":
            policy = DispatchPolicy.parse(task, default_mode="first")
            targets, matched = swarm._targets(task["capability"], policy=policy)
            note = (
                swarm._route_note(targets, policy) if targets
                else swarm._no_targets_error(task["capability"], matched, policy)
            )
            inputs = _input_names(task)
            required = policy.required(len(targets))
            if len(targets) >= required:
                max_calls += len(targets) * options.retries
            row.update(mode=policy.mode, peers=[peer for peer, _ in targets],
                       required=required, inputs=inputs, note=note)
            detail = f" {policy.mode} → {note}"
            if inputs:
                detail += f" · inputs: {', '.join(inputs)}"
        rows.append(row)
        lines.append(f"  {name} [{action}]{detail}")
    if as_json:
        return json.dumps({"plan_id": plan["plan_id"], "dry_run": True, "tasks": rows,
                           "parallel": options.parallel, "retries": options.retries, "max_calls": max_calls})
    lines.append(f"Up to {max_calls} task requests with current peers and {options.retries} attempt(s) per task.")
    return "\n".join(lines)


def _leaf_tasks(tasks: dict[str, dict], order: list[str]) -> list[str]:
    depended = {dep for task in tasks.values() for dep in task["depends_on"]}
    return [task_id for task_id in order if task_id not in depended]


def _plan_lines(plan: dict) -> list[str]:
    tasks = plan["tasks"]
    done = sum(1 for task in tasks.values() if task["status"] == "done")
    lines = [
        f"Plan {plan['plan_id']} — {plan['status']} ({done}/{len(tasks)} task(s) done) — {plan['goal']}"
    ]
    for task_id in plan["order"]:
        task = tasks[task_id]
        details = [task["status"]]
        if task.get("peer"):
            details.append(f"peer={task['peer']}")
        elif task["status"] in ("failed", "blocked"):
            details.append(f"capability={task['capability']}")
        if task.get("attempts"):
            details.append(f"attempts={task['attempts']}")
        if task["depends_on"]:
            details.append("depends on: " + ", ".join(task["depends_on"]))
        text = task.get("result") if task["status"] == "done" else task.get("error")
        suffix = f" — {_snippet(str(text))}" if text else ""
        lines.append(f"  - {task_id} [{', '.join(details)}]{suffix}")
    return lines


def _result_blocks(plan: dict, only_leaves: bool = False) -> list[str]:
    tasks = plan["tasks"]
    order = _leaf_tasks(tasks, plan["order"]) if only_leaves else plan["order"]
    blocks = []
    for task_id in order:
        task = tasks[task_id]
        if task.get("result"):
            blocks.append(f"\n--- result: {task_id} ---\n{task['result']}")
        elif task.get("error"):
            blocks.append(f"\n--- {task_id} {task['status']} ---\n{task['error']}")
    return blocks


def _render_run(plan: dict) -> str:
    return "\n".join(_plan_lines(plan) + _result_blocks(plan, only_leaves=True))


def _render_task_detail(plan: dict, task: dict) -> str:
    lines = [
        f"Task {task['task_id']} in plan {plan['plan_id']} ({plan['goal']})",
        f"Status: {task['status']}  Capability: {task['capability']}  "
        f"Peer: {task.get('peer') or '-'}  Attempts: {task.get('attempts', 0)}",
        f"Depends on: {', '.join(task['depends_on']) or '-'}  "
        f"Context: {task.get('context_id', '')}",
        f"Message: {task['message']}",
    ]
    for item in task.get("evidence", ()):
        note = f" — {_snippet(item['detail'], 240)}" if item.get("detail") else ""
        lines.append(f"  Attempt {item['attempt']} · {item['peer']} · {item['status']}{note}")
    if task.get("result"):
        lines += ["", "Result:", task["result"]]
    if task.get("error"):
        lines += ["", "Error:", task["error"]]
    return "\n".join(lines)


# ── tools ─────────────────────────────────────────────────────────────────────


def swarm_plan(args: dict, **_: Any) -> str:
    """Create (or return the existing) stored task DAG for a goal."""
    goal = str(args.get("goal") or "").strip()
    if not goal:
        return "Error: 'goal' is required."
    raw = _raw_tasks(args)
    if isinstance(raw, str):
        return raw
    tasks, error = _normalize_tasks(raw)
    if error:
        return error
    order, error = _topo_order(tasks)
    if error:
        return error
    plan_id = str(args.get("plan_id") or "").strip()
    if plan_id and not _ID_RE.match(plan_id):
        return "Error: 'plan_id' must match [A-Za-z0-9_-]{1,64}."
    plan_id = plan_id or _derived_plan_id(goal, tasks)
    plan = _plan_doc(plan_id, goal, tasks, order)
    try:
        with _plan_lock(plan_id):
            existing = None if swarm._flag_arg(args.get("replace")) else _load_plan(plan_id)
            if existing is None:
                _save_plan(plan)
    except OSError as exc:
        return f"Error: could not save the swarm plan — {exc}."
    if existing is not None:
        if _signature(goal, tasks) == _signature(str(existing.get("goal") or ""), existing["tasks"]):
            return (
                f"Plan {plan_id} already exists (status: {existing['status']}).\n"
                f"{_render_plan(existing)}\nUse swarm_run(plan_id={plan_id!r}) to run it."
            )
        return (
            f"Error: plan '{plan_id}' already exists with different tasks; "
            "pass replace=true to overwrite it."
        )
    return f"{_render_plan(plan)}\nRun it with swarm_run(plan_id={plan_id!r})."


def swarm_run(args: dict, **_: Any) -> str:
    """Execute, resume or preview a stored plan across the swarm."""
    plan_id = str(args.get("plan_id") or "").strip()
    if not plan_id:
        return "Error: 'plan_id' is required (call swarm_board to list plans)."
    if not _ID_RE.fullmatch(plan_id):
        return "Error: 'plan_id' must match [A-Za-z0-9_-]{1,64}."
    as_json = swarm._flag_arg(args.get("json"))
    try:
        with _plan_lock(plan_id):
            plan = _load_plan(plan_id)
            if plan is None:
                return f"Error: no swarm plan '{plan_id}'. Create one with swarm_plan."
            options = RunOptions.parse(plan, args)
            if swarm._flag_arg(args.get("dry_run")):
                return _preview_run(plan, options, as_json)
            _run_plan(plan, options)
            return json.dumps(plan) if as_json else _render_run(plan)
    except ValueError as exc:
        return f"Error: {exc}."
    except OSError as exc:
        return f"Error: could not update the swarm plan — {exc}."


def swarm_board(args: dict | None = None, **_: Any) -> str:
    """Read the swarm blackboard: plans list, plan status, or one task's full output."""
    args = args or {}
    plan_id = str(args.get("plan_id") or "").strip()
    task_id = str(args.get("task_id") or "").strip()
    as_json = swarm._flag_arg(args.get("json"))
    if not plan_id:
        plans = _list_plans()
        if as_json:
            return json.dumps([{k: p[k] for k in ("plan_id", "goal", "status", "updated_at")}
                               for p in plans])
        if not plans:
            return "No swarm plans saved yet. Create one with swarm_plan(goal=..., tasks=[...])."
        lines = [f"Swarm plans ({len(plans)}):"]
        for plan in plans:
            done = sum(1 for task in plan["tasks"].values() if task["status"] == "done")
            lines.append(
                f"  - {plan['plan_id']} [{plan['status']}, {done}/{len(plan['tasks'])} done] "
                f"— {plan['goal']}"
            )
        return "\n".join(lines)
    plan = _load_plan(plan_id)
    if plan is None:
        return f"Error: no swarm plan '{plan_id}'. Create one with swarm_plan."
    if task_id:
        task = plan["tasks"].get(task_id)
        if task is None:
            return (
                f"Error: plan '{plan_id}' has no task '{task_id}' "
                f"(tasks: {', '.join(plan['order'])})."
            )
        return json.dumps(task) if as_json else _render_task_detail(plan, task)
    if as_json:
        return json.dumps(plan)
    lines = _plan_lines(plan)
    if bool(args.get("full")):
        lines += _result_blocks(plan)
    return "\n".join(lines)


# name -> (handler, description, properties, required)
PLAN_TOOLS: dict[str, tuple[Any, str, dict, list[str]]] = {
    "swarm_plan": (
        swarm_plan,
        "Create a stored swarm plan: a task DAG where each task names a capability (config "
        "capabilities or Agent Card skills) and a message, optionally depends_on other tasks. "
        "Use {{task_id}} for a prerequisite's output or {{task_id.key}} for a field declared "
        "in json_keys (single-result modes). Unreferenced dependencies are appended in full. "
        "Omit 'tasks' for a single-step plan on the goal. "
        "Shows which peers each capability reaches; run with swarm_run; read with swarm_board.",
        {
            "goal": _str("What the plan is for (shown on the plan and board)."),
            "tasks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": _str("Unique task name using letters, digits, underscores or hyphens."),
                        "message": _str("Task to send, optionally using dependency placeholders."),
                        "capability": _str("Capability to match (default '*')."),
                        "depends_on": {"type": "array", "items": {"type": "string"}},
                        **POLICY_PROPERTIES,
                    },
                    "required": ["id", "message"],
                },
                "description": "Tasks default to mode 'first'. Omit for a one-task plan.",
            },
            "capability": _str("Capability for the implicit single task when tasks is omitted (default '*')."),
            "plan_id": _str("Optional explicit plan id [A-Za-z0-9_-]{1,64}; default derived from goal+tasks."),
            "replace": {
                "type": "boolean",
                "description": "Overwrite an existing plan with the same id (resets progress).",
            },
        },
        ["goal"],
    ),
    "swarm_run": (
        swarm_run,
        "Execute or resume a plan as prerequisites finish. Resume skips completed tasks and "
        "retries failures. A recovered prerequisite releases its dependents. Returns task "
        "statuses and final results. Preview with dry_run before repeating external actions.",
        {
            "plan_id": _str("Plan id from swarm_plan."),
            "until": _str("Stop after this task and its prerequisites."),
            "rerun": _str("Refresh this task and invalidate all downstream results."),
            "parallel": {"type": "integer", "minimum": 1, "maximum": swarm._MAX_WORKERS,
                         "description": "Maximum concurrent tasks, separate from each task's peer limit."},
            "dry_run": {"type": "boolean", "description": "Preview recipients and changes without sending tasks."},
            "json": {"type": "boolean", "description": "Return the full plan or preview as JSON."},
            "retries": {
                "type": "integer",
                "minimum": 1,
                "maximum": 10,
                "description": "Attempts per task when replies fail (default 2, max 10).",
            },
            "force": {
                "type": "boolean",
                "description": "Reset the entire plan. Cannot be combined with until or rerun.",
            },
        },
        ["plan_id"],
    ),
    "swarm_board": (
        swarm_board,
        "Read the swarm blackboard: omit plan_id to list saved plans, pass plan_id for task "
        "statuses (peers, attempts, snippets), or plan_id + task_id for one task's full output.",
        {
            "plan_id": _str("Optional: plan to show. Omit to list all plans."),
            "task_id": _str("Optional: show one task's full result/error within the plan."),
            "json": {"type": "boolean", "description": "Return summaries, a full plan or a task as JSON."},
            "full": {
                "type": "boolean",
                "description": "Include full results/errors for every task (default: snippets).",
            },
        },
        [],
    ),
}
