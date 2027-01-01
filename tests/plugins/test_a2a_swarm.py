"""Behaviour tests for the A2A swarm layer (``plugins/platforms/a2a/swarm.py``):
Agent-Card-probed membership, health-ranked capability dispatch, quorum and cross-node voting."""

from __future__ import annotations

import threading
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest
from utils import fast_safe_load

from plugins.platforms.a2a import security, swarm, tools


def _card(description="", skills=None):
    return {"name": "peer", "description": description, "skills": skills or []}


def _skill(name, tags=None):
    return {
        "id": f"toolset.{name}",
        "name": name,
        "description": f"Eva '{name}' capabilities",
        "tags": tags if tags is not None else [name],
    }


def _peers(monkeypatch, mapping):
    monkeypatch.setattr(tools, "_load_config", lambda: {"a2a_agents": mapping})


def _stub_calls(monkeypatch, replies=None):
    calls = []

    def fake_call(name, entry, message, context_id=""):
        calls.append((name, message))
        return (name, (replies or {}).get(name, f"reply from {name}"))

    monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
    return calls


def _online_swarm(monkeypatch, names, capabilities=("research",)):
    _peers(
        monkeypatch,
        {name: {"url": f"http://{name}.invalid", "capabilities": list(capabilities)} for name in names},
    )
    monkeypatch.setattr(
        tools, "_fetch_card", lambda url, headers, timeout: _card(skills=[_skill("research")])
    )


@pytest.fixture(autouse=True)
def _fresh_membership():
    swarm._cache.update({"signature": None, "at": 0.0, "nodes": {}})
    yield


class TestSwarmNodesAndDiscover:
    def test_no_peers_explains_how_to_configure(self, monkeypatch):
        _peers(monkeypatch, {})
        out = swarm.swarm_nodes({})
        assert "No A2A peers configured" in out
        assert "a2a_agents" in out

    def test_probes_online_and_offline_peers_with_skills(self, monkeypatch):
        _peers(
            monkeypatch,
            {
                "alpha": {"url": "http://alpha.invalid", "capabilities": ["research"]},
                "beta": {"url": "http://beta.invalid", "capabilities": ["code"]},
            },
        )

        def fake_fetch(url, headers, timeout):
            if url == "http://beta.invalid":
                raise urllib.error.URLError("connection refused")
            return _card("Research node", [_skill("web")])

        monkeypatch.setattr(tools, "_fetch_card", fake_fetch)
        out = swarm.swarm_nodes({})
        assert "Swarm nodes: 2 peer(s), 1 online" in out
        lines = out.splitlines()
        assert lines[1].startswith("  - alpha: online ")
        assert "caps: research" in lines[1]
        assert "skills: web" in lines[1]
        assert "Research node" in lines[1]
        assert lines[2].startswith("  - beta: offline (connection refused)")
        assert "caps: code" in lines[2]

    def test_ranked_orders_online_then_latency_then_name(self):
        nodes = {
            "slow": {"online": True, "latency_ms": 80},
            "down": {"online": False, "latency_ms": None},
            "fast-b": {"online": True, "latency_ms": 10},
            "fast-a": {"online": True, "latency_ms": 10},
        }
        assert [name for name, _ in swarm._ranked(nodes)] == ["fast-a", "fast-b", "slow", "down"]

    def test_discover_rejects_untrusted_card_and_lists_skills(self, monkeypatch):
        _peers(
            monkeypatch,
            {"signed": {"url": "http://signed.invalid"}, "forged": {"url": "http://forged.invalid"}},
        )
        monkeypatch.setattr(
            tools,
            "_fetch_card",
            lambda url, headers, timeout: _card(f"node at {url}", [_skill("research")]),
        )
        monkeypatch.setattr(
            security,
            "verify_peer_card",
            lambda card: ("forged.invalid" not in card["description"], "untrusted signer"),
        )
        out = swarm.swarm_discover({})
        assert "Swarm discovery: 2 peer(s), 1 online" in out
        assert "forged: offline (card rejected: untrusted signer)" in out
        assert "Advertised skills:\n  signed / research: Eva 'research' capabilities" in out

    def test_discover_extra_urls_are_probed_but_not_cached(self, monkeypatch):
        _peers(monkeypatch, {"alpha": {"url": "http://alpha.invalid"}})
        monkeypatch.setattr(
            tools, "_fetch_card", lambda url, headers, timeout: _card(skills=[_skill("web")])
        )
        out = swarm.swarm_discover({"urls": ["http://extra.invalid"]})
        assert "Swarm discovery: 2 peer(s), 2 online" in out
        assert "url:http://extra.invalid: online" in out
        cached = swarm.swarm_nodes({})
        assert "url:http://extra.invalid" not in cached
        assert "Swarm nodes: 1 peer(s), 1 online" in cached


class TestSwarmDispatch:
    def test_agreement_counts_failed_peers_and_cannot_be_lowered_by_quorum(self, monkeypatch):
        _online_swarm(monkeypatch, ["a", "b", "c", "d"])
        replies = {"a": "7", "b": "7", "c": "6", "d": "Error: timeout"}
        _stub_calls(monkeypatch, replies)
        args = {"message": "count", "mode": "agree", "quorum": 1}
        assert "no agreement: 2/3" in swarm.swarm_dispatch(args)
        replies["c"] = " 7\n"
        assert "agreement: 3/4" in swarm.swarm_dispatch(args)
        assert "no agreement: 3/4" in swarm.swarm_dispatch({**args, "quorum": 4})

    def test_aliases_never_supply_a_second_vote_or_use_up_the_limit(self, monkeypatch):
        _peers(monkeypatch, {
            "a": {"url": "http://a.invalid"},
            "alias": {"url": "http://a.invalid/"},
            "mirror": {"url": "http://mirror.invalid"},
            "z": {"url": "http://z.invalid"},
        })
        monkeypatch.setattr(tools, "_fetch_card", lambda url, *_: {
            "node": {"id": "other" if "z.invalid" in url else "same"}
        })
        calls = _stub_calls(monkeypatch, dict.fromkeys(("a", "alias", "mirror", "z"), "yes"))
        args = {"message": "check", "mode": "agree", "limit": 2}
        assert "insufficient peers" in swarm.swarm_dispatch({**args, "peers": ["a", "alias", "mirror"]})
        assert not calls
        assert "agreement: 2/2" in swarm.swarm_dispatch(args)
        assert len(calls) == 2 and ("z", "check") in calls

    def test_repeat_endpoint_cannot_vote_twice_without_a_node_id(self, monkeypatch):
        _peers(monkeypatch, {
            "one": {"url": "http://a.invalid"},
            "two": {"url": "http://A.invalid:80/"},
        })
        monkeypatch.setattr(tools, "_fetch_card", lambda *args: _card())
        calls = _stub_calls(monkeypatch)
        result = swarm.swarm_dispatch({"mode": "agree", "message": "review"})
        assert "insufficient peers" in result
        assert not calls

    def test_dry_run_and_execution_use_the_same_intersection_of_filters(self, monkeypatch):
        _online_swarm(monkeypatch, ["allowed", "excluded", "wrong-role"])
        monkeypatch.setattr(tools, "_fetch_card", lambda url, *_: {
            "skills": [_skill("analysis", tags=["en"])],
            "swarm": {"role": "writer" if "wrong" in url else "reviewer"},
        })
        calls = _stub_calls(monkeypatch)
        args = {"message": "review", "capability": "research", "requires": ["EN", "reviewer"],
                "peers": ["allowed", "wrong-role"]}
        assert "1 peer(s): allowed" in swarm.swarm_dispatch({**args, "dry_run": True})
        assert not calls
        swarm.swarm_dispatch(args)
        assert calls == [("allowed", "review")]

    @pytest.mark.parametrize("invalid", [
        {"peers": []}, {"peers": ""}, {"requires": [None]}, {"mode": "mystery"},
        {"mode": "failover", "quorum": 2}, {"limit": -1}, {"quorum": 1.2},
        {"mode": "agree", "limit": 1}, {"json_keys": [""]},
    ])
    def test_invalid_policy_never_broadens_dispatch(self, monkeypatch, invalid):
        _online_swarm(monkeypatch, ["one"])
        calls = _stub_calls(monkeypatch)
        assert swarm.swarm_dispatch({"message": "work", **invalid}).startswith("Error:")
        assert not calls

    @pytest.mark.parametrize("invalid", [
        "not json", '{"id":null}', '{"id":" "}', '{"missing":0}', '{"id":1,"id":2}',
        '{"id":NaN}', '{"id":1e999}', '["id"]',
    ])
    def test_failover_stops_after_first_valid_object(self, monkeypatch, invalid):
        _online_swarm(monkeypatch, ["a", "b", "c"])
        calls = []

        def answer(name, entry, message, context):
            calls.append(name)
            return name, invalid if len(calls) == 1 else '{"id":0}'

        monkeypatch.setattr(tools, "_call_peer_sync", answer)
        result = swarm.swarm_dispatch({"message": "get id", "mode": "failover", "json_keys": ["id"]})
        assert len(set(calls)) == len(calls) == 2
        assert f'[failover: {calls[1]}]\n{{"id":0}}' in result
        assert f"--- {calls[0]} ---\nError:" in result

    def test_requires_message(self):
        assert "message" in swarm.swarm_dispatch({"capability": "research"})

    def test_matches_card_skills_and_skips_offline_peers(self, monkeypatch):
        _peers(
            monkeypatch,
            {
                "card-only": {"url": "http://card.invalid"},
                "offline": {"url": "http://offline.invalid", "capabilities": ["research"]},
                "configured": {"url": "http://conf.invalid", "capabilities": ["research"]},
            },
        )

        def fake_fetch(url, headers, timeout):
            if "offline" in url:
                raise urllib.error.URLError("down")
            return _card(skills=[_skill("research")] if "card" in url else [])

        monkeypatch.setattr(tools, "_fetch_card", fake_fetch)
        calls = _stub_calls(monkeypatch)
        out = swarm.swarm_dispatch({"capability": "research", "message": "go"})
        assert sorted(name for name, _ in calls) == ["card-only", "configured"]
        assert "Dispatched 'research' to 2 of 3 matched peer(s)" in out
        assert "--- card-only ---\nreply from card-only" in out
        assert "--- configured ---\nreply from configured" in out

    def test_ranks_online_peers_by_latency_and_honours_limit(self, monkeypatch):
        _peers(
            monkeypatch,
            {"slow": {"url": "http://slow.invalid"}, "fast": {"url": "http://fast.invalid"}},
        )
        after = threading.local()

        def fake_monotonic():
            return getattr(after, "value", 0.0)

        def fake_fetch(url, headers, timeout):
            after.value = 1.0 if "slow" in url else 0.01
            return _card(skills=[_skill("research")])

        monkeypatch.setattr(swarm, "time", SimpleNamespace(monotonic=fake_monotonic))
        monkeypatch.setattr(tools, "_fetch_card", fake_fetch)
        calls = _stub_calls(monkeypatch)
        swarm.swarm_dispatch({"capability": "research", "message": "go", "limit": 1})
        assert [name for name, _ in calls] == ["fast"]
        calls.clear()
        out = swarm.swarm_dispatch({"capability": "research", "message": "go"})
        assert out.index("--- fast ---") < out.index("--- slow ---")

    def test_quorum_reports_reached_and_unreached(self, monkeypatch):
        _online_swarm(monkeypatch, ["a", "b"])
        _stub_calls(monkeypatch, {"a": "ok", "b": "Error: boom"})
        unreached = swarm.swarm_dispatch({"capability": "research", "message": "go", "quorum": 2})
        assert "quorum NOT reached: 1/2 successful reply(ies)" in unreached
        assert "--- b ---\nError: boom" in unreached
        reached = swarm.swarm_dispatch({"capability": "research", "message": "go", "quorum": 1})
        assert "quorum reached: 1/1 successful reply(ies)" in reached
        assert "ok" in reached

    def test_first_and_best_modes(self, monkeypatch):
        _online_swarm(monkeypatch, ["a", "b"])
        _stub_calls(monkeypatch, {"a": "short", "b": "a much longer reply"})
        best = swarm.swarm_dispatch({"capability": "research", "message": "go", "mode": "best"})
        assert best.splitlines()[1] == "[best: b]"
        first = swarm.swarm_dispatch({"capability": "research", "message": "go", "mode": "first"})
        assert first.splitlines()[1].startswith("[first: ")

    def test_unknown_capability_errors(self, monkeypatch):
        _online_swarm(monkeypatch, ["a"])
        out = swarm.swarm_dispatch({"capability": "telepathy", "message": "go"})
        assert out == "Error: no configured peers advertise capability 'telepathy'."

    def test_rejected_card_peer_is_never_dispatched_to(self, monkeypatch):
        _peers(
            monkeypatch, {"forged": {"url": "http://forged.invalid", "capabilities": ["research"]}}
        )
        monkeypatch.setattr(
            tools, "_fetch_card", lambda url, headers, timeout: _card(skills=[_skill("research")])
        )
        monkeypatch.setattr(security, "verify_peer_card", lambda card: (False, "untrusted signer"))
        calls = _stub_calls(monkeypatch)
        out = swarm.swarm_dispatch({"capability": "research", "message": "go"})
        assert calls == []
        assert "none are callable" in out
        assert "forged: card rejected: untrusted signer" in out

    def test_probe_failure_does_not_strand_the_swarm(self, monkeypatch):
        _peers(monkeypatch, {"shy": {"url": "http://shy.invalid", "capabilities": ["research"]}})

        def fake_fetch(url, headers, timeout):
            raise urllib.error.URLError("temporarily down")

        monkeypatch.setattr(tools, "_fetch_card", fake_fetch)
        calls = _stub_calls(monkeypatch)
        out = swarm.swarm_dispatch({"capability": "research", "message": "go"})
        assert [name for name, _ in calls] == ["shy"]
        assert "--- shy ---\nreply from shy" in out


class TestSwarmVote:
    def test_requires_question_and_two_options(self):
        assert "'question' is required" in swarm.swarm_vote({"options": ["a", "b"]})
        assert "at least two choices" in swarm.swarm_vote({"options": ["only"], "question": "q?"})

    def test_tallies_majority_and_names_winner(self, monkeypatch):
        _online_swarm(monkeypatch, ["a", "b", "c"])
        _stub_calls(
            monkeypatch,
            {"a": "Option A", "b": "Option A\nbecause it is safer", "c": "Option B"},
        )
        out = swarm.swarm_vote({"question": "Which?", "options": ["Option A", "Option B"]})
        assert "Turnout: 3 valid of 3 peer(s)" in out
        assert "Tally: Option A: 2 (a, b), Option B: 1 (c)" in out
        assert "Winner: Option A (2/3 valid votes, majority)" in out

    def test_plurality_and_tie(self, monkeypatch):
        _online_swarm(monkeypatch, ["a", "b", "c", "d"])
        _stub_calls(monkeypatch, {"a": "x", "b": "x", "c": "y", "d": "z"})
        out = swarm.swarm_vote({"question": "Pick", "options": ["x", "y", "z"]})
        assert "Winner: x (2/4 valid votes, plurality)" in out
        _stub_calls(monkeypatch, {"a": "x", "b": "y", "c": "x", "d": "y"})
        tie = swarm.swarm_vote({"question": "Pick", "options": ["x", "y", "z"]})
        assert "No winner: tie between x, y" in tie

    def test_reports_invalid_replies_and_quorum_shortfall(self, monkeypatch):
        _online_swarm(monkeypatch, ["a", "b"])
        _stub_calls(monkeypatch, {"a": "banana", "b": "Error: unreachable"})
        out = swarm.swarm_vote({"question": "yes or no?", "options": ["yes", "no"], "quorum": 2})
        assert "Turnout: 0 valid of 2 peer(s)" in out
        assert "  - a: unrecognised reply" in out
        assert "  - b: Error: unreachable" in out
        assert "No quorum: 0 valid vote(s), quorum 2 not met." in out

    def test_no_valid_votes_reports_it(self, monkeypatch):
        _online_swarm(monkeypatch, ["a"])
        _stub_calls(monkeypatch, {"a": "banana"})
        out = swarm.swarm_vote({"question": "yes or no?", "options": ["yes", "no"]})
        assert "No valid votes." in out

    def test_capability_filters_the_voters(self, monkeypatch):
        _peers(
            monkeypatch,
            {
                "voter": {"url": "http://voter.invalid", "capabilities": ["research"]},
                "other": {"url": "http://other.invalid", "capabilities": ["code"]},
            },
        )
        monkeypatch.setattr(tools, "_fetch_card", lambda url, headers, timeout: _card())
        calls = _stub_calls(monkeypatch, {"voter": "yes"})
        out = swarm.swarm_vote(
            {"question": "q?", "options": ["yes", "no"], "capability": "research"}
        )
        assert [name for name, _ in calls] == ["voter"]
        assert "Turnout: 1 valid of 1 peer(s)" in out

    def test_parse_vote_respects_token_boundaries(self):
        options = ["go", "no-go"]
        assert swarm._parse_vote("no-go", options) == "no-go"
        assert swarm._parse_vote("I choose go", options) == "go"
        assert swarm._parse_vote("good idea", options) is None


class TestSwarmRegistration:
    def test_swarm_tools_are_part_of_the_a2a_toolset(self):
        for name in ("swarm_nodes", "swarm_discover", "swarm_dispatch", "swarm_vote"):
            assert name in tools._TOOLS

    def test_every_registered_a2a_tool_is_declared_in_the_manifest(self):
        """``provides_tools`` is what imports tools.py in CLI/TUI processes; a registered tool
        missing from it silently would not exist there."""
        manifest = Path(__file__).resolve().parents[2] / "plugins/platforms/a2a/plugin.yaml"
        declared = fast_safe_load(manifest.read_text(encoding="utf-8"))["provides_tools"]
        assert set(tools._TOOLS) <= set(declared)
