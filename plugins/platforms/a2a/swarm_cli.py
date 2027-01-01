"""``eva a2a ...`` CLI: swarm membership, dispatch, voting, consensus, planning and the ledger.

The command is named ``a2a`` — the platform name — because a bundled platform plugin is deferred:
the CLI materialises the deferred platform whose name equals the invoked command, which is what
runs ``register_cli_command`` in a CLI process (``hermes_cli/main.py``).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import node_identity, swarm, swarm_health, swarm_plan, swarm_trust
from .dispatch import MODES


def _emit(text: str) -> int:
    print(text)
    return 1 if text.startswith("Error:") else 0


def _cmd_status(args: argparse.Namespace) -> int:
    print(swarm.swarm_nodes({}))
    print()
    print(swarm_plan.swarm_board({}))
    return 0


def _cmd_nodes(args: argparse.Namespace) -> int:
    return _emit(swarm.swarm_nodes({}))


def _cmd_discover(args: argparse.Namespace) -> int:
    payload = {
        "urls": args.urls,
        "timeout": args.timeout,
        "tailnet": args.tailnet,
        "port": args.port,
    }
    return _emit(
        swarm.swarm_discover({k: v for k, v in payload.items() if v not in (None, "", False)})
    )


def _cmd_health(args: argparse.Namespace) -> int:
    return _emit(swarm_health.swarm_health({}))


def _cmd_identity(args: argparse.Namespace) -> int:
    return _emit(node_identity.swarm_identity({"rotate": args.rotate}))


def _cmd_trust(args: argparse.Namespace) -> int:
    payload = {"action": args.action, "url": args.url, "node": args.node}
    if args.action == "pin" and not payload["url"] and args.target:
        payload["url"] = args.target
    if args.action == "unpin" and not payload["node"] and args.target:
        payload["node"] = args.target
    return _emit(swarm_trust.swarm_trust(payload))


def _cmd_dispatch(args: argparse.Namespace) -> int:
    payload = {
        "capability": args.capability,
        "message": " ".join(args.message),
        "mode": args.mode,
        "quorum": args.quorum,
        "limit": args.limit,
        "context_id": args.context_id,
        "requires": args.requires,
        "peers": args.peers,
        "json_keys": args.json_keys,
        "dry_run": args.dry_run or None,
        "json": args.json or None,
    }
    result = swarm.swarm_dispatch({k: v for k, v in payload.items() if v is not None})
    return _emit_result(result, args.json, check_status=True)


def _cmd_vote(args: argparse.Namespace) -> int:
    payload = {
        "question": " ".join(args.question),
        "options": args.options,
        "capability": args.capability,
        "quorum": args.quorum,
        "limit": args.limit,
        "context_id": args.context_id,
    }
    return _emit(swarm.swarm_vote({k: v for k, v in payload.items() if v not in (None, "")}))


def _cmd_consensus(args: argparse.Namespace) -> int:
    payload = {
        "action": " ".join(args.action),
        "evidence": args.evidence,
        "capability": args.capability,
        "quorum": args.quorum,
        "context_id": args.context_id,
    }
    return _emit(swarm.swarm_consensus({k: v for k, v in payload.items() if v not in (None, "")}))


def _cmd_plan(args: argparse.Namespace) -> int:
    tasks = args.tasks
    if args.tasks_file:
        try:
            tasks = Path(args.tasks_file).read_text(encoding="utf-8-sig")
        except OSError as exc:
            print(f"Error: could not read tasks file — {exc}", file=sys.stderr)
            return 1
    payload = {
        "goal": args.goal,
        "tasks": tasks,
        "capability": args.capability,
        "plan_id": args.plan_id,
        "replace": args.replace,
    }
    return _emit(
        swarm_plan.swarm_plan({k: v for k, v in payload.items() if v not in (None, "", False)})
    )


def _emit_result(text: str, as_json: bool, *, check_status: bool = False) -> int:
    if not as_json:
        return _emit(text)
    if text.startswith("Error:"):
        print(json.dumps({"error": text}))
        return 1
    print(text)
    if check_status and json.loads(text).get("status") in ("failed", "partial"):
        return 1
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    keys = ("plan_id", "retries", "parallel", "until", "rerun", "force", "dry_run", "json")
    payload = {key: getattr(args, key) for key in keys}
    result = swarm_plan.swarm_run({k: v for k, v in payload.items() if v is not None and v is not False})
    return _emit_result(result, args.json, check_status=True)


def _cmd_board(args: argparse.Namespace) -> int:
    payload = {"plan_id": args.plan_id, "task_id": args.task_id, "full": args.full, "json": args.json}
    result = swarm_plan.swarm_board({k: v for k, v in payload.items() if v not in (None, "", False)})
    return _emit_result(result, args.json)


_COMMANDS = {
    "status": _cmd_status,
    "nodes": _cmd_nodes,
    "discover": _cmd_discover,
    "health": _cmd_health,
    "identity": _cmd_identity,
    "trust": _cmd_trust,
    "dispatch": _cmd_dispatch,
    "vote": _cmd_vote,
    "consensus": _cmd_consensus,
    "plan": _cmd_plan,
    "run": _cmd_run,
    "board": _cmd_board,
}


def register_cli(parser: argparse.ArgumentParser) -> None:
    """Wire up ``eva a2a ...`` subcommands."""
    subs = parser.add_subparsers(dest="a2a_command", required=False)

    subs.add_parser("status", help="Swarm status: peer membership and saved plans")
    subs.add_parser("nodes", help="List swarm peers with liveness, latency, capabilities and host facts")

    p_discover = subs.add_parser("discover", help="Probe peers' Agent Cards now and list their skills")
    p_discover.add_argument("--urls", default=None, help="Extra agent base URLs (comma-separated)")
    p_discover.add_argument("--timeout", type=int, default=None, help="Per-peer probe timeout in seconds")
    p_discover.add_argument(
        "--tailnet", action="store_true", help="Also probe online tailnet peers (tailscale status)"
    )
    p_discover.add_argument("--port", type=int, default=None, help="Port for tailnet peer candidates")

    subs.add_parser("health", help="Show this node's live swarm health and advertised block")

    p_identity = subs.add_parser("identity", help="Show this node's swarm identity and public JWKS")
    p_identity.add_argument(
        "--rotate", action="store_true", help="Mint a new key (peers must re-pin this node)"
    )

    p_trust = subs.add_parser("trust", help="List, pin or unpin peer node identities")
    p_trust.add_argument(
        "action", nargs="?", choices=("list", "pin", "unpin"), default="list",
        help="Trust store operation (default: list)",
    )
    p_trust.add_argument(
        "target", nargs="?", default=None,
        help="For pin: URL or configured peer name; for unpin: node id",
    )
    p_trust.add_argument("--url", default=None, help="Agent base URL or configured peer name to pin")
    p_trust.add_argument("--node", default=None, help="Node id to unpin")

    p_dispatch = subs.add_parser("dispatch", help="Fan a task out to capability-matched peers")
    p_dispatch.add_argument("capability", help="Capability to match (e.g. research) or '*' for all peers")
    p_dispatch.add_argument("message", nargs="+", help="Task/message to send")
    p_dispatch.add_argument("--mode", choices=MODES, default=None,
                            help="Collect all (default), race, pick longest, try in order or require agreement")
    p_dispatch.add_argument("--peers", help="Only send to these configured peer names (comma-separated)")
    p_dispatch.add_argument("--requires", help="Require all these extra capability or host terms (comma-separated)")
    p_dispatch.add_argument("--json-keys", help="Require these fields in each JSON answer (comma-separated)")
    p_dispatch.add_argument("--dry-run", action="store_true", help="Preview recipients without sending a task")
    p_dispatch.add_argument("--json", action="store_true", help="Print JSON and exit nonzero on failed dispatch")
    p_dispatch.add_argument("--quorum", type=int, default=None)
    p_dispatch.add_argument("--limit", type=int, default=None)
    p_dispatch.add_argument("--context-id", default=None)

    p_vote = subs.add_parser("vote", help="Ask peers to choose one option and tally the votes")
    p_vote.add_argument("question", nargs="+", help="Question to put to the peers")
    p_vote.add_argument("--options", required=True, help="Comma-separated choices")
    p_vote.add_argument("--capability", default=None)
    p_vote.add_argument("--quorum", type=int, default=None)
    p_vote.add_argument("--limit", type=int, default=None)
    p_vote.add_argument("--context-id", default=None)

    p_consensus = subs.add_parser(
        "consensus", help="Ask peers to APPROVE/REJECT a proposed host action"
    )
    p_consensus.add_argument("action", nargs="+", help="Proposed host action to corroborate")
    p_consensus.add_argument("--evidence", default=None, help="Observed evidence/symptom")
    p_consensus.add_argument("--capability", default=None)
    p_consensus.add_argument("--quorum", type=int, default=None)
    p_consensus.add_argument("--context-id", default=None)

    p_plan = subs.add_parser("plan", help="Create a swarm plan (task DAG) in the ledger")
    p_plan.add_argument("--goal", required=True)
    p_plan.add_argument("--tasks", default=None, help="Tasks as a JSON array string")
    p_plan.add_argument("--tasks-file", default=None, help="Read the tasks JSON array from a file")
    p_plan.add_argument("--capability", default=None, help="Capability for a single-task plan")
    p_plan.add_argument("--plan-id", default=None)
    p_plan.add_argument("--replace", action="store_true")

    p_run = subs.add_parser("run", help="Execute or resume a swarm plan")
    p_run.add_argument("plan_id")
    p_run.add_argument("--retries", type=int, help="Total attempts per task (1–10, default 2)")
    p_run.add_argument("--parallel", type=int, help=f"Max concurrent tasks (1–{swarm._MAX_WORKERS})")
    p_run.add_argument("--until", metavar="TASK", help="Run only through this task and its prerequisites")
    p_run.add_argument("--rerun", metavar="TASK", help="Refresh this task and downstream results")
    p_run.add_argument("--force", action="store_true", help="Reset and rerun the entire plan")
    p_run.add_argument("--dry-run", action="store_true", help="Preview changes and recipients without sending tasks")
    p_run.add_argument("--json", action="store_true", help="Print JSON and exit nonzero on partial or failed runs")

    p_board = subs.add_parser("board", help="Read the swarm blackboard")
    p_board.add_argument("plan_id", nargs="?", default=None)
    p_board.add_argument("task_id", nargs="?", default=None)
    p_board.add_argument("--full", action="store_true")
    p_board.add_argument("--json", action="store_true", help="Print plan summaries, a full plan or a task as JSON")

    parser.set_defaults(func=dispatch)


def dispatch(args: argparse.Namespace) -> int:
    sub = getattr(args, "a2a_command", None)
    handler = _cmd_status if sub is None else _COMMANDS.get(sub)
    if handler is None:
        print(f"unknown subcommand: {sub}", file=sys.stderr)
        return 2
    return handler(args)
