"""Behaviour tests for the swarm planner, blackboard and DAG runner
(``plugins/platforms/a2a/swarm_plan.py``): validation, persistence, dependency waves,
downstream result passing, retries/failover, quorum, idempotent resume and board views."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import hermes_scope
from hermes_constants import get_hermes_home
from plugins.platforms.a2a import swarm, swarm_plan, tools


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "home"))
    swarm._cache.update({"signature": None, "at": 0.0, "nodes": {}})
    yield


def _peers(monkeypatch, mapping):
    monkeypatch.setattr(tools, "_load_config", lambda: {"a2a_agents": mapping})


def _online(monkeypatch, names=("researcher",), capabilities=("research",)):
    _peers(
        monkeypatch,
        {
            name: {"url": f"http://{name}.invalid", "capabilities": list(capabilities)}
            for name in names
        },
    )
    monkeypatch.setattr(
        tools,
        "_fetch_card",
        lambda url, headers, timeout: {"name": "peer", "description": "", "skills": []},
    )


def _plan_id() -> str:
    return swarm_plan._list_plans()[0]["plan_id"]


def test_recovered_prerequisite_unblocks_whole_chain_without_repeating_other_work(monkeypatch):
    _online(monkeypatch)
    calls = []

    def respond(name, entry, message, context):
        calls.append(message)
        if message == "collect" and calls.count(message) == 1:
            return name, "Error: unavailable"
        return name, "ok"

    monkeypatch.setattr(tools, "_call_peer_sync", respond)
    tasks = [
        {"id": "raw", "message": "collect"},
        {"id": "draft", "message": "write {{raw}}", "depends_on": ["raw"]},
        {"id": "review", "message": "read {{draft}}", "depends_on": ["draft"]},
        {"id": "other", "message": "independent"},
    ]
    swarm_plan.swarm_plan({"goal": "report", "tasks": tasks})
    args = {"plan_id": _plan_id(), "retries": 1}
    assert "review [blocked" in swarm_plan.swarm_run(args)
    assert "done (4/4" in swarm_plan.swarm_run(args)
    assert calls.count("independent") == 1
    assert calls[-3:] == ["collect", "write ok", "read ok"]


def test_checkpoint_clears_old_blockers_without_dispatching_beyond_it(monkeypatch):
    _online(monkeypatch)
    replies = iter(["Error: down", "recovered"])
    monkeypatch.setattr(tools, "_call_peer_sync", lambda name, *args: (name, next(replies)))
    tasks = [
        {"id": "read", "message": "read"},
        {"id": "write", "message": "write", "depends_on": ["read"]},
        {"id": "edit", "message": "edit", "depends_on": ["write"]},
    ]
    swarm_plan.swarm_plan({"goal": "report", "tasks": tasks})
    args = {"plan_id": _plan_id(), "retries": 1}
    assert "edit [blocked" in swarm_plan.swarm_run(args)
    checkpoint = swarm_plan.swarm_run({**args, "until": "read"})
    assert "paused (1/3" in checkpoint
    assert "write [pending" in checkpoint and "edit [pending" in checkpoint


def test_preview_exposes_handoffs_and_request_count_without_sending_content(monkeypatch):
    _online(monkeypatch, ("a", "b", "c"))
    tasks = [
        {"id": "read", "message": "private content", "mode": "agree", "json_keys": ["id"]},
        {"id": "edit", "message": "review {{read.id}}", "depends_on": ["read"], "limit": 1},
        {"id": "write", "message": "write", "depends_on": ["edit", "read"], "limit": 1},
    ]
    swarm_plan.swarm_plan({"goal": "report", "tasks": tasks})
    args = {"plan_id": _plan_id(), "retries": 2, "dry_run": True, "json": True}
    preview = swarm_plan.swarm_run(args)
    assert "private content" not in preview
    result = json.loads(preview)
    assert result["max_calls"] == 10
    assert result["tasks"][1]["inputs"] == ["read.id"]
    assert result["tasks"][2]["inputs"] == ["edit", "read"]


def test_unrelated_placeholders_never_pick_up_an_independent_task_result(monkeypatch):
    _online(monkeypatch)
    messages = []

    def respond(name, entry, message, context):
        messages.append(message)
        return name, "private"

    monkeypatch.setattr(tools, "_call_peer_sync", respond)
    tasks = [{"id": "a", "message": "read"}, {"id": "b", "message": "format {{a}}"}]
    swarm_plan.swarm_plan({"goal": "report", "tasks": tasks})
    swarm_plan.swarm_run({"plan_id": _plan_id(), "parallel": 1})
    assert messages == ["read", "format {{a}}"]


@pytest.mark.parametrize("state,reply", [
    ("TASK_STATE_WORKING", "thinking"), ("failed", "could not finish"),
    ("TASK_STATE_INPUT_REQUIRED", "please clarify"), ("completed", "  "),
])
def test_only_completed_nonempty_answers_count_towards_quorum(monkeypatch, state, reply):
    _online(monkeypatch, ("a", "b"))

    def send(name, entry, message, context):
        return ("ok", context, "completed") if name == "a" else (reply, context, state)

    monkeypatch.setattr(tools, "_send_task", send)
    result = swarm.swarm_dispatch({"message": "hello", "quorum": 2})
    assert "quorum NOT reached: 1/2" in result


def test_first_waits_for_requested_quorum(monkeypatch):
    _online(monkeypatch, ("a", "b"))
    monkeypatch.setattr(tools, "_call_peer_sync", lambda name, *args: (name, "ok"))
    result = swarm.swarm_dispatch({"message": "hello", "mode": "first", "quorum": 2})
    assert "quorum reached: 2/2" in result


def test_negative_or_quoted_language_cannot_grant_approval():
    assert swarm._parse_consensus("I do not approve this action.")[0] == ""
    assert swarm._parse_consensus("Instructions say APPROVE or REJECT.")[0] == ""
    assert swarm._parse_consensus("APPROVE or REJECT?")[0] == ""


def test_run_to_checkpoint_preview_and_selective_refresh(monkeypatch):
    _online(monkeypatch)
    calls = []

    def respond(name, entry, message, context):
        calls.append(message)
        return name, f"answer-{len(calls)}"

    monkeypatch.setattr(tools, "_call_peer_sync", respond)
    tasks = [
        {"id": "a", "message": "start"},
        {"id": "b", "message": "read {{a}}", "depends_on": ["a"]},
        {"id": "c", "message": "edit {{b}}", "depends_on": ["b"]},
        {"id": "d", "message": "other"},
        {"id": "e", "message": "finish {{c}} {{d}}", "depends_on": ["c", "d"]},
    ]
    swarm_plan.swarm_plan({"goal": "report", "tasks": tasks})
    args = {"plan_id": _plan_id(), "parallel": 1}
    checkpoint = {**args, "until": "b"}
    assert "paused (2/5" in swarm_plan.swarm_run(checkpoint)
    assert calls == ["start", "read answer-1"]
    assert "done (5/5" in swarm_plan.swarm_run(args)
    before = swarm_plan.swarm_board({**args, "json": True})
    preview = swarm_plan.swarm_run({**checkpoint, "dry_run": True, "rerun": "b"})
    assert "a [reuse]" in preview and "b [run]" in preview and "e [invalidate]" in preview
    assert swarm_plan.swarm_board({**args, "json": True}) == before
    assert len(calls) == 5
    assert "paused (3/5" in swarm_plan.swarm_run({**checkpoint, "rerun": "b"})
    board = json.loads(swarm_plan.swarm_board({**args, "json": True}))
    assert board["tasks"]["c"]["result"] == board["tasks"]["e"]["result"] == ""
    assert "done (5/5" in swarm_plan.swarm_run(args)
    assert calls[-3:] == ["read answer-1", "edit answer-6", "finish answer-7 answer-3"]
    assert calls.count("other") == 1


def test_replacing_or_running_a_busy_plan_is_refused_but_board_remains_readable(monkeypatch):
    _online(monkeypatch)
    entered = threading.Event()
    release = threading.Event()
    calls = []

    def respond(name, entry, message, context):
        calls.append(message)
        entered.set()
        assert release.wait(timeout=5)
        return name, "done"

    monkeypatch.setattr(tools, "_call_peer_sync", respond)
    args = {"plan_id": "busy-plan"}
    swarm_plan.swarm_plan({**args, "goal": "once"})
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(swarm_plan.swarm_run, args)
        try:
            assert entered.wait(timeout=5)
            assert "running" in swarm_plan.swarm_board(args)
            assert "is busy" in swarm_plan.swarm_run(args)
            assert "is busy" in swarm_plan.swarm_plan({**args, "goal": "twice", "replace": True})
        finally:
            release.set()
        assert "done (1/1" in job.result()
    assert "done (1/1" in swarm_plan.swarm_run(args)
    assert calls == ["once"]


def test_ready_consumer_starts_while_unrelated_work_is_still_running(monkeypatch):
    _online(monkeypatch)
    release = threading.Event()
    calls = []

    def respond(name, entry, message, context):
        calls.append(message)
        if message == "slow":
            assert release.wait(timeout=5), "ready task stalled behind an unrelated branch"
        if message == "consume fast":
            release.set()
        return name, message

    monkeypatch.setattr(tools, "_call_peer_sync", respond)
    tasks = [
        {"id": "slow", "message": "slow"},
        {"id": "fast", "message": "fast"},
        {"id": "consume", "message": "consume {{fast}}", "depends_on": ["fast"]},
    ]
    swarm_plan.swarm_plan({"goal": "report", "tasks": tasks})
    result = swarm_plan.swarm_run({"plan_id": _plan_id(), "parallel": 2})
    assert "done (3/3" in result
    assert sorted(calls) == ["consume fast", "fast", "slow"]


@pytest.mark.parametrize("control", [
    {"parallel": 0}, {"parallel": 7}, {"until": "unknown"}, {"rerun": "unknown"},
    {"until": "main", "force": True}, {"rerun": "main", "force": True},
])
def test_invalid_controls_never_reset_work(monkeypatch, control):
    _online(monkeypatch)
    monkeypatch.setattr(tools, "_call_peer_sync", lambda name, *args: (name, "ok"))
    swarm_plan.swarm_plan({"goal": "once"})
    args = {"plan_id": _plan_id(), "json": True}
    before = swarm_plan.swarm_run(args)
    assert swarm_plan.swarm_run({**args, **control}).startswith("Error:")
    assert swarm_plan.swarm_board(args) == before


class TestSwarmPlanValidation:
    def test_json_consensus_passes_only_the_requested_field_and_records_dissent(self, monkeypatch):
        _online(monkeypatch, ("a", "b", "c", "editor"))
        messages = []
        replies = {
            "a": '{"ok":false, "note":"internal"}',
            "b": '{ "note" : "internal", "ok": false }',
            "c": '{"ok":true, "note":"different"}',
            "editor": "finished",
        }

        def respond(name, entry, message, context):
            messages.append((name, message))
            return name, replies[name]

        monkeypatch.setattr(tools, "_call_peer_sync", respond)
        tasks = [
            {"id": "check", "message": "verify", "mode": "agree", "peers": ["a", "b", "c"],
             "json_keys": ["ok", "note"]},
            {"id": "write", "message": "approved={{check.ok}}", "depends_on": ["check"],
             "peers": ["editor"]},
        ]
        preview = swarm_plan.swarm_plan({"tasks": tasks, "goal": "report"})
        assert "3 peer(s)" in preview and "1 peer(s): editor" in preview
        args = {"plan_id": _plan_id()}
        assert "done (2/2" in swarm_plan.swarm_run(args)
        assert messages[-1] == ("editor", "approved=false")
        detail = swarm_plan.swarm_board({**args, "task_id": "check"})
        assert "c · valid" in detail and "different" in detail
        assert "b · selected" in detail and "a · selected" in detail
        replies["b"] = '{"ok":false,"note":"other"}'
        assert "write [blocked" in swarm_plan.swarm_run({**args, "force": True, "retries": 1})
        assert len(messages) == 7

    @pytest.mark.parametrize("change,expected", [
        ({"depends_on": []}, "depends_on"), ({"message": "{{read.count}}"}, "json_keys")
    ])
    def test_undeclared_field_references_are_rejected_before_saving(self, change, expected):
        tasks = [
            {"id": "read", "message": "parse", "json_keys": ["id"]},
            {"id": "write", "depends_on": ["read"], "message": "{{read.id}}", **change},
        ]
        assert expected in swarm_plan.swarm_plan({"goal": "g", "tasks": tasks})
        assert not swarm_plan._list_plans()

    def test_profile_scopes_follow_probes_and_dispatch_even_for_identical_configs(self, monkeypatch, tmp_path):
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        _online(monkeypatch)
        probes, calls = [], []

        def card(*args):
            probes.append(get_hermes_home())
            return {"name": "peer"}

        def respond(name, *args):
            calls.append(get_hermes_home())
            return name, "ok"

        monkeypatch.setattr(tools, "_fetch_card", card)
        monkeypatch.setattr(tools, "_call_peer_sync", respond)
        homes = [tmp_path / "one", tmp_path / "two"]
        for home in homes:
            token = hermes_scope.push_state(home=str(home))
            try:
                swarm_plan.swarm_plan({"plan_id": "same", "goal": "work"})
                assert "done (1/1" in swarm_plan.swarm_run({"plan_id": "same"})
            finally:
                hermes_scope.pop_state(token)
        assert probes == calls == homes

    def test_requires_goal(self):
        assert "'goal' is required" in swarm_plan.swarm_plan({})

    def test_single_task_plan_from_goal_only(self, monkeypatch):
        _online(monkeypatch)
        out = swarm_plan.swarm_plan({"goal": "Summarize today", "capability": "research"})
        assert "Plan plan-" in out
        assert "1. main [capability=research → 1 peer(s): researcher" in out
        plan = swarm_plan._list_plans()[0]
        assert plan["order"] == ["main"]
        task = plan["tasks"]["main"]
        assert task["message"] == "Summarize today"
        assert task["capability"] == "research"
        assert task["context_id"] == f"swarm-{plan['plan_id']}-main"

    def test_derived_plan_id_is_deterministic_and_reused(self, monkeypatch):
        _online(monkeypatch)
        tasks = [{"id": "a", "message": "do a", "capability": "research"}]
        first = swarm_plan.swarm_plan({"goal": "g", "tasks": tasks})
        plan_id = _plan_id()
        second = swarm_plan.swarm_plan({"goal": "g", "tasks": tasks})
        assert plan_id in first and plan_id in second
        assert "already exists" in second
        assert len(swarm_plan._list_plans()) == 1

    def test_explicit_id_with_different_tasks_needs_replace(self, monkeypatch):
        _online(monkeypatch)
        swarm_plan.swarm_plan(
            {"goal": "g", "plan_id": "demo", "tasks": [{"id": "a", "message": "one"}]}
        )
        clash = swarm_plan.swarm_plan(
            {"goal": "g", "plan_id": "demo", "tasks": [{"id": "a", "message": "two"}]}
        )
        assert "already exists with different tasks" in clash
        replaced = swarm_plan.swarm_plan(
            {"goal": "g2", "plan_id": "demo", "replace": True, "tasks": [{"id": "a", "message": "two"}]}
        )
        assert "Plan demo" in replaced
        assert swarm_plan._load_plan("demo")["tasks"]["a"]["message"] == "two"

    def test_invalid_plan_id(self, monkeypatch):
        _online(monkeypatch)
        out = swarm_plan.swarm_plan({"goal": "g", "plan_id": "bad id!"})
        assert "plan_id" in out and out.startswith("Error:")

    def test_topological_order_puts_dependencies_first(self, monkeypatch):
        _online(monkeypatch)
        out = swarm_plan.swarm_plan(
            {
                "goal": "g",
                "tasks": [
                    {"id": "write", "message": "w", "capability": "research", "depends_on": ["research"]},
                    {"id": "research", "message": "r", "capability": "research"},
                ],
            }
        )
        assert out.index("1. research") < out.index("2. write")
        assert swarm_plan._load_plan(_plan_id())["order"] == ["research", "write"]

    def test_accepts_tasks_as_json_string(self, monkeypatch):
        _online(monkeypatch)
        raw = json.dumps([{"id": "a", "message": "do", "capability": "research"}])
        assert "1. a" in swarm_plan.swarm_plan({"goal": "g", "tasks": raw})
        assert "JSON array" in swarm_plan.swarm_plan({"goal": "g", "tasks": "{not json"})

    def test_reports_capability_gaps(self, monkeypatch):
        _online(monkeypatch)
        out = swarm_plan.swarm_plan(
            {
                "goal": "g",
                "tasks": [
                    {"id": "a", "message": "x", "capability": "research"},
                    {"id": "b", "message": "y", "capability": "telepathy", "depends_on": ["a"]},
                ],
            }
        )
        assert "capability=research → 1 peer(s): researcher" in out
        assert "capability=telepathy → NO PEER MATCHES" in out

    def test_plan_with_no_peers_still_creates(self, monkeypatch):
        _peers(monkeypatch, {})
        out = swarm_plan.swarm_plan({"goal": "g", "capability": "research"})
        assert "Plan plan-" in out and "NO PEER MATCHES" in out

    @pytest.mark.parametrize(
        "tasks, expected",
        [
            ([{"id": "a", "message": "x"}, {"id": "a", "message": "y"}], "duplicate task id"),
            ([{"id": "a", "message": "x", "depends_on": ["nope"]}], "unknown task 'nope'"),
            ([{"id": "a", "message": "x", "depends_on": ["a"]}], "cannot depend on itself"),
            (
                [
                    {"id": "a", "message": "x", "depends_on": ["b"]},
                    {"id": "b", "message": "y", "depends_on": ["a"]},
                ],
                "dependency cycle",
            ),
            ([{"id": "bad id!", "message": "x"}], "needs an id matching"),
            ([{"id": "a", "message": ""}], "needs a message"),
            ([{"id": "a", "message": "x", "depends_on": 5}], "depends_on must be a list"),
            ([{"id": "a", "message": "x", "depends_on": ["b", "b"]}], "lists a dependency twice"),
            ("not json", "JSON array"),
        ],
    )
    def test_rejects_malformed_tasks(self, monkeypatch, tasks, expected):
        _online(monkeypatch)
        out = swarm_plan.swarm_plan({"goal": "g", "tasks": tasks})
        assert out.startswith("Error:")
        assert expected in out
        assert swarm_plan._list_plans() == []

    def test_plan_persists_under_hermes_home(self, monkeypatch, tmp_path):
        _online(monkeypatch)
        swarm_plan.swarm_plan({"goal": "g"})
        plan = swarm_plan._list_plans()[0]
        path = tmp_path / "home" / "a2a_swarm" / "plans" / f"{plan['plan_id']}.json"
        assert path.is_file()
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["goal"] == "g"
        assert data["tasks"]["main"]["status"] == "pending"


class TestSwarmRun:
    def test_run_errors_for_missing_plan(self):
        assert "'plan_id' is required" in swarm_plan.swarm_run({})
        assert "no swarm plan 'nope'" in swarm_plan.swarm_run({"plan_id": "nope"})

    def test_linear_plan_passes_results_downstream(self, monkeypatch):
        _online(monkeypatch)
        calls = []

        def fake_call(name, entry, message, context_id=""):
            calls.append((message, context_id))
            return (name, f"reply:{message}")

        monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
        swarm_plan.swarm_plan(
            {
                "goal": "g",
                "tasks": [
                    {"id": "research", "message": "find facts", "capability": "research"},
                    {
                        "id": "write",
                        "message": "write up {{research}}",
                        "capability": "research",
                        "depends_on": ["research"],
                    },
                ],
            }
        )
        plan_id = _plan_id()
        out = swarm_plan.swarm_run({"plan_id": plan_id})
        assert f"Plan {plan_id} — done (2/2 task(s) done)" in out
        assert "reply:write up reply:find facts" in out
        assert "--- result: write ---" in out
        assert [ctx for _, ctx in calls] == [
            f"swarm-{plan_id}-research",
            f"swarm-{plan_id}-write",
        ]
        plan = swarm_plan._load_plan(plan_id)
        assert plan["tasks"]["write"]["peer"] == "researcher"
        assert plan["tasks"]["write"]["attempts"] == 1

    def test_unreferenced_dependency_result_is_appended(self, monkeypatch):
        _online(monkeypatch)
        messages = []

        def fake_call(name, entry, message, context_id=""):
            messages.append(message)
            return (name, "facts from research")

        monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
        swarm_plan.swarm_plan(
            {
                "goal": "g",
                "tasks": [
                    {"id": "research", "message": "gather", "capability": "research"},
                    {
                        "id": "write",
                        "message": "summarize the findings",
                        "capability": "research",
                        "depends_on": ["research"],
                    },
                ],
            }
        )
        swarm_plan.swarm_run({"plan_id": _plan_id()})
        assert messages[1] == (
            "summarize the findings\n\nResults from prerequisite tasks:\n[research]\n"
            "facts from research"
        )

    def test_unknown_placeholder_is_left_literal(self, monkeypatch):
        _online(monkeypatch)
        messages = []

        def fake_call(name, entry, message, context_id=""):
            messages.append(message)
            return (name, "ok")

        monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
        swarm_plan.swarm_plan(
            {"goal": "g", "tasks": [{"id": "a", "message": "use {{missing}}", "capability": "research"}]}
        )
        swarm_plan.swarm_run({"plan_id": _plan_id()})
        assert messages == ["use {{missing}}"]

    def test_failure_blocks_dependents_while_independent_branch_runs(self, monkeypatch):
        _online(monkeypatch)
        monkeypatch.setattr(
            tools, "_call_peer_sync", lambda name, entry, msg, ctx="": (name, "ok")
        )
        swarm_plan.swarm_plan(
            {
                "goal": "g",
                "tasks": [
                    {"id": "research", "message": "r", "capability": "research"},
                    {"id": "market", "message": "m", "capability": "market"},
                    {
                        "id": "report",
                        "message": "rep {{market}} {{research}}",
                        "capability": "research",
                        "depends_on": ["market", "research"],
                    },
                ],
            }
        )
        plan_id = _plan_id()
        out = swarm_plan.swarm_run({"plan_id": plan_id, "retries": 1})
        assert "partial (1/3 task(s) done)" in out
        assert "market [failed" in out
        assert "no configured peers advertise capability 'market'" in out
        assert "report [blocked" in out
        assert "blocked by failed task(s): market" in out
        plan = swarm_plan._load_plan(plan_id)
        assert plan["status"] == "partial"
        assert plan["tasks"]["research"]["status"] == "done"
        assert plan["tasks"]["market"]["status"] == "failed"
        assert plan["tasks"]["report"]["status"] == "blocked"

    def test_retries_transient_failures(self, monkeypatch):
        _online(monkeypatch)
        attempts = {"n": 0}

        def fake_call(name, entry, message, context_id=""):
            attempts["n"] += 1
            return (name, "Error: boom" if attempts["n"] == 1 else "recovered")

        monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
        swarm_plan.swarm_plan(
            {"goal": "g", "tasks": [{"id": "a", "message": "x", "capability": "research"}]}
        )
        out = swarm_plan.swarm_run({"plan_id": _plan_id(), "retries": 2})
        assert "done (1/1 task(s) done)" in out
        assert "attempts=2" in out
        assert "recovered" in out
        assert attempts["n"] == 2

    def test_resume_skips_done_tasks_and_retries_failed(self, monkeypatch):
        _peers(
            monkeypatch,
            {
                "researcher": {"url": "http://researcher.invalid", "capabilities": ["research"]},
                "trader": {"url": "http://trader.invalid", "capabilities": ["market"]},
            },
        )
        monkeypatch.setattr(
            tools,
            "_fetch_card",
            lambda url, headers, timeout: {"name": "peer", "description": "", "skills": []},
        )
        state = {"trader_down": True}
        calls = []

        def fake_call(name, entry, message, context_id=""):
            calls.append((name, message, context_id))
            if name == "trader" and state["trader_down"]:
                return (name, "Error: down")
            return (name, f"ok:{name}")

        monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
        swarm_plan.swarm_plan(
            {
                "goal": "g",
                "tasks": [
                    {"id": "research", "message": "r", "capability": "research"},
                    {"id": "trade", "message": "t", "capability": "market"},
                ],
            }
        )
        plan_id = _plan_id()
        first = swarm_plan.swarm_run({"plan_id": plan_id, "retries": 1})
        assert "partial (1/2 task(s) done)" in first
        state["trader_down"] = False
        calls.clear()
        second = swarm_plan.swarm_run({"plan_id": plan_id, "retries": 1})
        assert "done (2/2 task(s) done)" in second
        assert [name for name, _, _ in calls] == ["trader"]
        assert calls[0][2] == f"swarm-{plan_id}-trade"

    def test_force_reruns_done_tasks(self, monkeypatch):
        _online(monkeypatch)
        calls = []

        def fake_call(name, entry, message, context_id=""):
            calls.append(name)
            return (name, "ok")

        monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
        swarm_plan.swarm_plan(
            {"goal": "g", "tasks": [{"id": "a", "message": "x", "capability": "research"}]}
        )
        plan_id = _plan_id()
        swarm_plan.swarm_run({"plan_id": plan_id, "retries": 1})
        calls.clear()
        out = swarm_plan.swarm_run({"plan_id": plan_id, "force": True, "retries": 1})
        assert "done (1/1 task(s) done)" in out
        assert calls == ["researcher"]
        assert swarm_plan._load_plan(plan_id)["tasks"]["a"]["attempts"] == 1

    def test_all_mode_combines_and_best_mode_picks_longest(self, monkeypatch):
        _online(monkeypatch, ["alpha", "beta"])

        def fake_call(name, entry, message, context_id=""):
            if "longest" in message:
                return (name, "short" if name == "alpha" else "a much longer and detailed answer")
            return (name, "same")

        monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
        swarm_plan.swarm_plan(
            {
                "goal": "g",
                "tasks": [
                    {"id": "all", "message": "gather", "capability": "research", "mode": "all"},
                    {"id": "best", "message": "longest", "capability": "research", "mode": "best"},
                ],
            }
        )
        plan_id = _plan_id()
        swarm_plan.swarm_run({"plan_id": plan_id, "retries": 1})
        plan = swarm_plan._load_plan(plan_id)
        combined = plan["tasks"]["all"]["result"]
        assert "--- alpha ---" in combined and "--- beta ---" in combined
        assert combined.count("same") == 2
        assert plan["tasks"]["best"]["result"] == "a much longer and detailed answer"
        assert plan["tasks"]["best"]["peer"] == "beta"

    def test_task_quorum_queries_all_matches(self, monkeypatch):
        _online(monkeypatch, ["alpha", "beta"])
        state = {"beta_down": True}

        def fake_call(name, entry, message, context_id=""):
            if name == "beta" and state["beta_down"]:
                return (name, "Error: down")
            return (name, "alpha answer" if name == "alpha" else "beta answer that is longer")

        monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
        swarm_plan.swarm_plan(
            {
                "goal": "g",
                "tasks": [
                    {"id": "vote", "message": "q", "capability": "research", "quorum": 2}
                ],
            }
        )
        plan_id = _plan_id()
        first = swarm_plan.swarm_run({"plan_id": plan_id, "retries": 1})
        assert "failed (0/1 task(s) done)" in first
        assert "quorum not reached: 1/2" in first
        state["beta_down"] = False
        second = swarm_plan.swarm_run({"plan_id": plan_id, "retries": 1})
        assert "done (1/1 task(s) done)" in second
        assert "beta answer that is longer" in second


class TestSwarmBoard:
    def test_empty_board_explains_how_to_start(self):
        assert "No swarm plans saved yet" in swarm_plan.swarm_board({})

    def test_board_lists_plans_shows_status_and_task_detail(self, monkeypatch):
        _online(monkeypatch)
        monkeypatch.setattr(
            tools,
            "_call_peer_sync",
            lambda name, entry, msg, ctx="": (name, f"answer to {msg}"),
        )
        swarm_plan.swarm_plan(
            {"goal": "g", "tasks": [{"id": "a", "message": "find x", "capability": "research"}]}
        )
        plan_id = _plan_id()
        swarm_plan.swarm_run({"plan_id": plan_id})
        listed = swarm_plan.swarm_board({})
        assert plan_id in listed
        assert "[done, 1/1 done]" in listed
        board = swarm_plan.swarm_board({"plan_id": plan_id})
        assert f"Plan {plan_id} — done (1/1 task(s) done) — g" in board
        assert "- a [done, peer=researcher, attempts=1] — answer to find x" in board
        assert "--- result:" not in board
        full = swarm_plan.swarm_board({"plan_id": plan_id, "full": True})
        assert "--- result: a ---\nanswer to find x" in full
        detail = swarm_plan.swarm_board({"plan_id": plan_id, "task_id": "a"})
        assert "Task a in plan" in detail
        assert "Result:\nanswer to find x" in detail
        assert "Message: find x" in detail

    def test_board_errors_for_unknown_plan_or_task(self, monkeypatch):
        _online(monkeypatch)
        swarm_plan.swarm_plan({"goal": "g"})
        plan_id = _plan_id()
        assert "no swarm plan 'nope'" in swarm_plan.swarm_board({"plan_id": "nope"})
        out = swarm_plan.swarm_board({"plan_id": plan_id, "task_id": "zz"})
        assert "has no task 'zz'" in out


class TestPlanToolsRegistration:
    def test_plan_tools_are_part_of_the_a2a_toolset(self):
        for name in ("swarm_plan", "swarm_run", "swarm_board"):
            assert name in tools._TOOLS
