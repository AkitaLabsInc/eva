"""Swarm planner, shared blackboard and resumable DAG execution (Phase 2 of the swarm layer).

Three tools on the ``a2a`` toolset:

- ``swarm_plan``  — validate a task DAG (ids, dependencies, cycles), store it in the ledger and
                    show which capability each task will reach on the current swarm
- ``swarm_run``   — execute (or resume) a plan in dependency waves: each task is dispatched to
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

import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from hermes_constants import get_hermes_home, mkdir_under_hermes_home

from . import swarm

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_-]+)\s*\}\}")
_TASK_FIELDS = ("task_id", "capability", "message", "depends_on", "mode", "quorum")


def _str(description: str) -> dict:
    return {"type": "string", "description": description}


# ── ledger (shared blackboard) ────────────────────────────────────────────────


def _plans_dir() -> Path:
    return get_hermes_home() / "a2a_swarm" / "plans"


def _plan_path(plan_id: str) -> Path:
    return _plans_dir() / f"{plan_id}.json"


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


def _task_mode(item: dict) -> str:
    mode = str(item.get("mode") or "first").strip().lower()
    return mode if mode in ("first", "all", "best") else "first"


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
    task = {
        "task_id": task_id,
        "capability": str(item.get("capability") or "*").strip() or "*",
        "message": message,
        "depends_on": deps,
        "mode": _task_mode(item),
        "quorum": swarm._int_arg(item.get("quorum"), 0, 0, 100),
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


def _topo_order(tasks: dict[str, dict]) -> tuple[list[str], str]:
    for task_id, task in tasks.items():
        for dep in task["depends_on"]:
            if dep == task_id:
                return [], f"Error: task '{task_id}' cannot depend on itself."
            if dep not in tasks:
                return [], f"Error: task '{task_id}' depends on unknown task '{dep}'."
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
            {key: tasks[task_id].get(key) for key in _TASK_FIELDS}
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


def _plan_doc(plan_id: str, goal: str, tasks: dict[str, dict], order: list[str]) -> dict:
    now = time.time()
    for task_id in order:
        tasks[task_id].update(
            {
                "status": "pending",
                "result": "",
                "error": "",
                "peer": "",
                "attempts": 0,
                "peers_tried": [],
                "context_id": task_context_id(plan_id, task_id),
                "started_at": None,
                "finished_at": None,
            }
        )
    return {
        "plan_id": plan_id,
        "goal": goal,
        "status": "planned",
        "created_at": now,
        "updated_at": now,
        "order": order,
        "tasks": tasks,
    }


def _reset_plan(plan: dict) -> None:
    for task in plan["tasks"].values():
        task.update(
            {
                "status": "pending",
                "result": "",
                "error": "",
                "peer": "",
                "attempts": 0,
                "peers_tried": [],
                "started_at": None,
                "finished_at": None,
            }
        )
    plan["status"] = "planned"


# ── execution ─────────────────────────────────────────────────────────────────


def _combine_all(successes: list[tuple[str, str]]) -> tuple[str, str]:
    if len(successes) == 1:
        name, reply = successes[0]
        return reply, name
    peer = ", ".join(name for name, _ in successes)
    return "\n".join(f"--- {name} ---\n{reply}" for name, reply in successes), peer


def _dispatch_once(
    targets: list[tuple[str, dict]], message: str, context_id: str, mode: str, quorum: int
) -> tuple[bool, str, str, list[str], str]:
    """One dispatch attempt -> (ok, result, error, peers_tried, peer_label)."""
    effective = "all" if quorum > 1 else mode
    results = swarm._run_dispatch(targets, message, context_id, effective)
    tried = [name for name, _ in results]
    successes = [(name, reply) for name, reply in results if not reply.startswith("Error:")]
    if not successes:
        errors = "; ".join(f"{name}: {reply}" for name, reply in results)
        return False, "", f"all peers failed — {errors}", tried, ""
    if quorum and len(successes) < quorum:
        shortfall = f"quorum not reached: {len(successes)}/{quorum} successful reply(ies)"
        return False, "", shortfall, tried, ""
    if mode == "all":
        result, peer = _combine_all(successes)
    elif mode == "best" or quorum > 1:
        peer, result = max(successes, key=lambda item: len(item[1]))
    else:
        peer, result = successes[0]
    return True, result, "", tried, peer


def _build_task_message(task: dict, tasks: dict[str, dict]) -> str:
    """Task message with ``{{task_id}}`` placeholders filled; un-referenced dependency
    results are appended so a dependent task never needs the orchestrator to paste them."""
    used: set[str] = set()

    def replace(match: re.Match[str]) -> str:
        dep_id = match.group(1)
        dep = tasks.get(dep_id)
        if dep is not None and dep.get("status") == "done":
            used.add(dep_id)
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
    """Run one task -> state fields to merge (peer failures become a failed task, not an error)."""
    capability = str(task.get("capability") or "*")
    targets, matched = swarm._targets(capability, 0)
    if not targets:
        return {
            "status": "failed",
            "error": swarm._no_targets_error(capability, matched),
            "attempts": 0,
            "peers_tried": [],
        }
    message = _build_task_message(task, tasks)
    mode = str(task.get("mode") or "first")
    quorum = swarm._int_arg(task.get("quorum"), 0, 0, 100)
    tried: list[str] = []
    last_error = ""
    for attempt in range(1, retries + 1):
        ok, result, error, peers, peer = _dispatch_once(
            targets, message, str(task.get("context_id") or ""), mode, quorum
        )
        tried.extend(peers)
        if ok:
            return {
                "status": "done",
                "result": result,
                "error": "",
                "peer": peer,
                "attempts": attempt,
                "peers_tried": tried,
            }
        last_error = error
    return {
        "status": "failed",
        "error": last_error,
        "attempts": retries,
        "peers_tried": tried,
    }


def _mark_blocked(tasks: dict[str, dict], order: list[str]) -> None:
    for task_id in order:
        task = tasks[task_id]
        if task["status"] in ("done", "blocked"):
            continue
        failed = [
            dep for dep in task["depends_on"] if tasks[dep]["status"] in ("failed", "blocked")
        ]
        if failed:
            task["status"] = "blocked"
            task["error"] = "blocked by failed task(s): " + ", ".join(failed)


def _ready_tasks(tasks: dict[str, dict], order: list[str], attempted: set[str]) -> list[str]:
    ready = []
    for task_id in order:
        task = tasks[task_id]
        if task_id in attempted or task["status"] in ("done", "blocked"):
            continue
        if all(tasks[dep]["status"] == "done" for dep in task["depends_on"]):
            ready.append(task_id)
    return ready


def _plan_status(tasks: dict[str, dict]) -> str:
    statuses = [task["status"] for task in tasks.values()]
    if all(status == "done" for status in statuses):
        return "done"
    return "partial" if any(status == "done" for status in statuses) else "failed"


def _run_plan(plan: dict, retries: int) -> str:
    tasks = plan["tasks"]
    order = plan["order"]
    attempted: set[str] = set()
    plan["status"] = "running"
    while True:
        _mark_blocked(tasks, order)
        wave = _ready_tasks(tasks, order, attempted)
        if not wave:
            break
        for task_id in wave:
            tasks[task_id]["status"] = "running"
            tasks[task_id]["started_at"] = time.time()
        _save_plan(plan)
        attempted.update(wave)
        with ThreadPoolExecutor(max_workers=min(len(wave), swarm._MAX_WORKERS)) as pool:
            futures = {
                pool.submit(_execute_task, dict(tasks[task_id]), dict(tasks), retries): task_id
                for task_id in wave
            }
            for future in as_completed(futures):
                task_id = futures[future]
                tasks[task_id].update(future.result())
                tasks[task_id]["finished_at"] = time.time()
                _save_plan(plan)
    plan["status"] = _plan_status(tasks)
    _save_plan(plan)
    return _render_run(plan)


# ── rendering ─────────────────────────────────────────────────────────────────


def _capability_note(capability: str) -> str:
    targets, matched = swarm._targets(capability, 0)
    if targets:
        return f"{len(targets)} peer(s): {', '.join(name for name, _ in targets)}"
    if matched:
        detail = "; ".join(f"{name}: {node.get('error') or 'unavailable'}" for name, node in matched)
        return f"no callable peer ({detail})"
    return "NO PEER MATCHES — add a peer with this capability"


def _snippet(text: str, limit: int = 120) -> str:
    lines = text.strip().splitlines()
    first = lines[0] if lines else ""
    return first if len(first) <= limit else first[: limit - 1] + "…"


def _render_plan(plan: dict) -> str:
    lines = [f"Plan {plan['plan_id']} — {plan['goal']}", f"Status: {plan['status']}"]
    notes: dict[str, str] = {}
    for index, task_id in enumerate(plan["order"], 1):
        task = plan["tasks"][task_id]
        capability = task["capability"]
        if capability not in notes:
            notes[capability] = _capability_note(capability)
        deps = ", ".join(task["depends_on"]) or "-"
        opts = f"mode={task['mode']}" + (f", quorum={task['quorum']}" if task.get("quorum") else "")
        lines.append(
            f"  {index}. {task_id} [capability={capability} → {notes[capability]}; "
            f"depends on: {deps}; {opts}]"
        )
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
    existing = _load_plan(plan_id)
    if existing is not None and not bool(args.get("replace")):
        if _signature(goal, tasks) == _signature(str(existing.get("goal") or ""), existing["tasks"]):
            return (
                f"Plan {plan_id} already exists (status: {existing['status']}).\n"
                f"{_render_plan(existing)}\nUse swarm_run(plan_id={plan_id!r}) to run it."
            )
        return (
            f"Error: plan '{plan_id}' already exists with different tasks; "
            "pass replace=true to overwrite it."
        )
    plan = _plan_doc(plan_id, goal, tasks, order)
    try:
        _save_plan(plan)
    except OSError as exc:
        return f"Error: could not save the swarm plan — {exc}."
    return f"{_render_plan(plan)}\nRun it with swarm_run(plan_id={plan_id!r})."


def swarm_run(args: dict, **_: Any) -> str:
    """Execute or resume a stored plan across the swarm in dependency waves."""
    plan_id = str(args.get("plan_id") or "").strip()
    if not plan_id:
        return "Error: 'plan_id' is required (call swarm_board to list plans)."
    plan = _load_plan(plan_id)
    if plan is None:
        return f"Error: no swarm plan '{plan_id}'. Create one with swarm_plan."
    retries = swarm._int_arg(args.get("retries"), 2, 1, 10)
    if bool(args.get("force")):
        _reset_plan(plan)
    try:
        return _run_plan(plan, retries)
    except OSError as exc:
        return f"Error: could not update the swarm plan — {exc}."


def swarm_board(args: dict | None = None, **_: Any) -> str:
    """Read the swarm blackboard: plans list, plan status, or one task's full output."""
    args = args or {}
    plan_id = str(args.get("plan_id") or "").strip()
    task_id = str(args.get("task_id") or "").strip()
    if not plan_id:
        plans = _list_plans()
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
        return _render_task_detail(plan, task)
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
        "Reference another task's output in a message with {{task_id}} (un-referenced dependency "
        "results are appended automatically). Omit 'tasks' for a single-step plan on the goal. "
        "Shows which peers each capability reaches; run with swarm_run; read with swarm_board.",
        {
            "goal": _str("What the plan is for (shown on the plan and board)."),
            "tasks": {
                "type": "array",
                "items": {"type": "object"},
                "description": "Task objects: {id, message, capability?, depends_on?: [id], "
                "mode?: 'first'|'all'|'best' (default 'first'), quorum?}. Omit for a one-task plan.",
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
        "Execute (or resume) a swarm plan: runs ready tasks in dependency waves, dispatching each "
        "to its capability-matched peers (online-first, then latency) with retries/failover. "
        "Completed tasks are skipped on re-run (idempotent); failed tasks are retried; dependents "
        "of a failed task become blocked. Returns task statuses and the final task(s)' results.",
        {
            "plan_id": _str("Plan id from swarm_plan."),
            "retries": {
                "type": "integer",
                "description": "Attempts per task when replies fail (default 2, max 10).",
            },
            "force": {
                "type": "boolean",
                "description": "Reset and re-run tasks already marked done.",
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
            "full": {
                "type": "boolean",
                "description": "Include full results/errors for every task (default: snippets).",
            },
        },
        [],
    ),
}
