"""``eva a2a ...`` CLI: swarm membership, dispatch, voting, consensus, planning and the ledger.

The command is named ``a2a`` — the platform name — because a bundled platform plugin is deferred:
the CLI materialises the deferred platform whose name equals the invoked command, which is what
runs ``register_cli_command`` in a CLI process (``hermes_cli/main.py``).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import swarm, swarm_plan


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
    payload = {"urls": args.urls, "timeout": args.timeout}
    return _emit(swarm.swarm_discover({k: v for k, v in payload.items() if v}))


def _cmd_dispatch(args: argparse.Namespace) -> int:
    payload = {
        "capability": args.capability,
        "message": " ".join(args.message),
        "mode": args.mode,
        "quorum": args.quorum,
        "limit": args.limit,
        "context_id": args.context_id,
    }
    return _emit(swarm.swarm_dispatch({k: v for k, v in payload.items() if v not in (None, "")}))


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


def _cmd_run(args: argparse.Namespace) -> int:
    payload = {"plan_id": args.plan_id, "retries": args.retries, "force": args.force}
    return _emit(
        swarm_plan.swarm_run({k: v for k, v in payload.items() if v not in (None, "", False)})
    )


def _cmd_board(args: argparse.Namespace) -> int:
    payload = {"plan_id": args.plan_id, "task_id": args.task_id, "full": args.full}
    return _emit(
        swarm_plan.swarm_board({k: v for k, v in payload.items() if v not in (None, "", False)})
    )


_COMMANDS = {
    "status": _cmd_status,
    "nodes": _cmd_nodes,
    "discover": _cmd_discover,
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

    p_dispatch = subs.add_parser("dispatch", help="Fan a task out to capability-matched peers")
    p_dispatch.add_argument("capability", help="Capability to match (e.g. research) or '*' for all peers")
    p_dispatch.add_argument("message", nargs="+", help="Task/message to send")
    p_dispatch.add_argument("--mode", choices=("all", "first", "best"), default=None)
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
    p_run.add_argument("--retries", type=int, default=None)
    p_run.add_argument("--force", action="store_true")

    p_board = subs.add_parser("board", help="Read the swarm blackboard")
    p_board.add_argument("plan_id", nargs="?", default=None)
    p_board.add_argument("task_id", nargs="?", default=None)
    p_board.add_argument("--full", action="store_true")

    parser.set_defaults(func=dispatch)


def dispatch(args: argparse.Namespace) -> int:
    sub = getattr(args, "a2a_command", None)
    handler = _cmd_status if sub is None else _COMMANDS.get(sub)
    if handler is None:
        print(f"unknown subcommand: {sub}", file=sys.stderr)
        return 2
    return handler(args)
