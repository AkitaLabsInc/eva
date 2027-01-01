"""Behaviour tests for the live-health phase of the swarm layer: the ``swarm`` health block on
the Agent Card (``swarm_health``), ``swarm_health`` tool, health-aware ranking, role matching,
``a2a_discover``'s Swarm line and the CLI."""

from __future__ import annotations

import argparse
import json

import pytest

from hermes_platform.host import facts, vitals
from plugins.platforms.a2a import (
    card_signature,
    node_identity,
    protocol,
    swarm,
    swarm_cli,
    swarm_health,
    tools,
)


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "home"))
    for var in ("A2A_ADVERTISE_HEALTH", "A2A_ADVERTISE_HOST", "A2A_SWARM_ROLE"):
        monkeypatch.delenv(var, raising=False)
    swarm._cache.update({"signature": None, "at": 0.0, "nodes": {}})
    yield


def _fake_readings(
    monkeypatch,
    *,
    load=(2.0, 1.0, 0.5),
    cpu: int | None = 4,
    mem: float | None = 41.6,
    uptime: float | None = 7200.0,
    temp: float | None = 45.4,
):
    monkeypatch.setattr(vitals, "load_average", lambda: load)
    monkeypatch.setattr(facts, "cpu_count", lambda: cpu)
    monkeypatch.setattr(vitals, "memory", lambda: vitals.MemoryReading(percent_used=mem))
    monkeypatch.setattr(vitals, "uptime_seconds", lambda: uptime)
    monkeypatch.setattr(vitals, "temperature_celsius", lambda: temp)


def _peers(monkeypatch, mapping):
    monkeypatch.setattr(tools, "_load_config", lambda: {"a2a_agents": mapping})


class TestHealthBlock:
    def test_block_is_flat_ints_and_strings_and_signable(self, monkeypatch):
        _fake_readings(monkeypatch)
        block = swarm_health.health_block()
        assert block == {
            "health": "ok",
            "load_pct": 50,
            "mem_pct": 42,
            "temp_c": 45,
            "uptime_s": 7200,
        }
        assert all(isinstance(value, (str, int, bool)) for value in block.values())
        card = protocol.build_agent_card(
            name="node", url="http://node.example", description="d", swarm=block
        )
        assert card["swarm"] == block
        assert b'"swarm"' in card_signature.canonicalize(card)

    def test_block_carries_active_tasks_and_role(self, monkeypatch):
        _fake_readings(monkeypatch)
        monkeypatch.setenv("A2A_SWARM_ROLE", "Worker")
        block = swarm_health.health_block(active_tasks=3)
        assert block["active_tasks"] == 3
        assert block["role"] == "worker"

    def test_missing_readings_and_bad_inputs_degrade_gracefully(self, monkeypatch):
        _fake_readings(monkeypatch, load=None, cpu=None, mem=None, uptime=None, temp=None)
        assert swarm_health.health_block(active_tasks=-1) == {"health": "ok"}
        assert swarm_health.health_block(active_tasks=True) == {"health": "ok"}

    def test_advertise_health_false_returns_empty_block(self, monkeypatch):
        _fake_readings(monkeypatch)
        monkeypatch.setenv("A2A_ADVERTISE_HEALTH", "false")
        assert swarm_health.health_block() == {}

    def test_role_is_validated(self, monkeypatch):
        monkeypatch.setenv("A2A_SWARM_ROLE", "Coordinator")
        assert swarm_health.swarm_role() == "coordinator"
        monkeypatch.setenv("A2A_SWARM_ROLE", "overlord")
        assert swarm_health.swarm_role() == ""

    @pytest.mark.parametrize(
        ("load_pct", "mem_pct", "expected"),
        [
            (0, 10, "ok"),
            (99, 74, "ok"),
            (100, 10, "busy"),
            (10, 75, "busy"),
            (200, 10, "degraded"),
            (10, 90, "degraded"),
            (300, 10, "critical"),
            (10, 95, "critical"),
            (None, None, "ok"),
            (None, 95, "critical"),
        ],
    )
    def test_tier_thresholds(self, load_pct, mem_pct, expected):
        assert swarm_health._tier(load_pct, mem_pct) == expected

    def test_health_summary_formats_every_field(self):
        block = {
            "role": "worker",
            "health": "busy",
            "load_pct": 150,
            "mem_pct": 80,
            "active_tasks": 2,
            "temp_c": 61,
            "uptime_s": 7200,
        }
        assert (
            swarm_health.health_summary(block)
            == "worker · health busy · load 150% · mem 80% · tasks 2 · temp 61°C · up 2h"
        )
        assert swarm_health.health_summary({}) == ""
        assert swarm_health.health_summary(None) == ""

    @pytest.mark.parametrize(
        ("seconds", "expected"),
        [(45, "45s"), (120, "2m"), (7200, "2h"), (5400, "1h30m"), (86400, "1d"), (90000, "1d1h")],
    )
    def test_uptime_text(self, seconds, expected):
        assert swarm_health._uptime_text(seconds) == expected

    def test_health_rank_maps_tiers(self):
        assert swarm_health.health_rank({"health": "ok"}) == 0
        assert swarm_health.health_rank({"health": "busy"}) == 1
        assert swarm_health.health_rank({"health": "degraded"}) == 2
        assert swarm_health.health_rank({"health": "critical"}) == 3
        assert swarm_health.health_rank({"health": "something-else"}) == 0
        assert swarm_health.health_rank({}) == 0
        assert swarm_health.health_rank(None) == 0


class TestHealthOnCard:
    def test_adapter_card_carries_swarm_block_and_active_tasks(self, monkeypatch):
        from gateway.config import PlatformConfig
        from plugins.platforms.a2a.adapter import A2AAdapter

        _fake_readings(monkeypatch)
        adapter = A2AAdapter(PlatformConfig(enabled=True))
        adapter._active_tasks.add("task-1")
        card = adapter._build_card()
        assert card["swarm"]["health"] == "ok"
        assert card["swarm"]["load_pct"] == 50
        assert card["swarm"]["active_tasks"] == 1
        assert "swarm" not in protocol.build_agent_card(
            name="x", url="http://x.invalid", description="d"
        )

    def test_adapter_card_hides_health_when_disabled(self, monkeypatch):
        from gateway.config import PlatformConfig
        from plugins.platforms.a2a.adapter import A2AAdapter

        _fake_readings(monkeypatch)
        monkeypatch.setenv("A2A_ADVERTISE_HEALTH", "false")
        card = A2AAdapter(PlatformConfig(enabled=True))._build_card()
        assert "swarm" not in card

    def test_signed_card_with_swarm_block_still_verifies(self, monkeypatch):
        from gateway.config import PlatformConfig
        from plugins.platforms.a2a.adapter import A2AAdapter

        _fake_readings(monkeypatch)
        node_identity.ensure_identity()
        card = A2AAdapter(PlatformConfig(enabled=True))._build_card()
        assert card["swarm"]["load_pct"] == 50
        assert node_identity.verify_node_card(card, card["node"]["jwk"]) is True

    def test_a2a_discover_shows_the_swarm_line(self, monkeypatch):
        card = protocol.build_agent_card(
            name="peer",
            url="https://peer.example",
            description="d",
            swarm={"health": "busy", "load_pct": 150, "active_tasks": 1, "role": "worker"},
        )
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: card)
        out = tools.a2a_discover({"url": "https://peer.example"})
        assert "Swarm: worker · health busy · load 150% · tasks 1" in out
        plain = protocol.build_agent_card(name="peer", url="https://peer.example", description="d")
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: plain)
        assert "Swarm:" not in tools.a2a_discover({"url": "https://peer.example"})


class TestHealthRouting:
    def test_ranked_prefers_healthier_online_peer_before_latency(self):
        nodes = {
            "critical": {"online": True, "latency_ms": 1, "swarm": {"health": "critical"}},
            "degraded": {"online": True, "latency_ms": 2, "swarm": {"health": "degraded"}},
            "busy": {"online": True, "latency_ms": 3, "swarm": {"health": "busy"}},
            "ok": {"online": True, "latency_ms": 10, "swarm": {"health": "ok"}},
            "unknown": {"online": True, "latency_ms": 5},
        }
        assert [name for name, _ in swarm._ranked(nodes)] == [
            "unknown",
            "ok",
            "busy",
            "degraded",
            "critical",
        ]

    def test_ranked_keeps_latency_order_without_health_blocks(self):
        nodes = {
            "slow": {"online": True, "latency_ms": 50},
            "fast": {"online": True, "latency_ms": 5},
            "down": {"online": False, "latency_ms": None},
        }
        assert [name for name, _ in swarm._ranked(nodes)] == ["fast", "slow", "down"]

    def test_an_online_overloaded_peer_still_outranks_an_offline_healthy_one(self):
        nodes = {
            "offline-ok": {"online": False, "latency_ms": None},
            "online-critical": {"online": True, "latency_ms": 30, "swarm": {"health": "critical"}},
        }
        assert [name for name, _ in swarm._ranked(nodes)] == ["online-critical", "offline-ok"]

    def test_probe_stores_the_swarm_block_and_nodes_show_it(self, monkeypatch):
        card = {"name": "peer", "description": "", "skills": [], "swarm": {
            "health": "busy", "load_pct": 150, "mem_pct": 80, "active_tasks": 1,
        }}
        _peers(monkeypatch, {"peer": {"url": "http://peer.invalid"}})
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: card)
        out = swarm.swarm_nodes({})
        assert "health busy · load 150% · mem 80% · tasks 1" in out
        assert swarm._membership()["peer"]["swarm"]["health"] == "busy"

    def test_targets_send_work_to_the_healthier_peer_first(self, monkeypatch):
        _peers(
            monkeypatch,
            {
                "busy-peer": {"url": "http://busy.invalid", "capabilities": ["research"]},
                "ok-peer": {"url": "http://ok.invalid", "capabilities": ["research"]},
            },
        )
        nodes = {
            "busy-peer": {
                "name": "busy-peer", "online": True, "latency_ms": 1, "latency": 1,
                "configured_capabilities": ["research"], "skills": [], "host": {},
                "swarm": {"health": "busy"},
            },
            "ok-peer": {
                "name": "ok-peer", "online": True, "latency_ms": 10,
                "configured_capabilities": ["research"], "skills": [], "host": {},
                "swarm": {"health": "ok"},
            },
        }
        monkeypatch.setattr(swarm, "_membership", lambda **kwargs: nodes)
        targets, matched = swarm._targets("research", 0)
        assert [name for name, _ in targets] == ["ok-peer", "busy-peer"]
        assert len(matched) == 2

    def test_role_token_matches_as_a_capability(self):
        worker = {
            "configured_capabilities": [],
            "skills": [],
            "host": {},
            "swarm": {"role": "worker", "health": "ok"},
        }
        assert swarm._node_matches(worker, "worker")
        assert not swarm._node_matches(worker, "coordinator")


class TestSwarmHealthToolAndCli:
    def test_tool_reports_local_health_and_the_advertised_block(self, monkeypatch):
        _fake_readings(monkeypatch)
        out = swarm_health.swarm_health({})
        assert "Swarm health: health ok · load 50% · mem 42% · temp 45°C · up 2h" in out
        assert "advertises this block" in out
        block = json.loads(out.split("Card block: ", 1)[1].splitlines()[0])
        assert block["load_pct"] == 50 and block["health"] == "ok"
        assert "swarm_nodes" in out

    def test_tool_still_shows_readings_when_advertising_is_off(self, monkeypatch):
        _fake_readings(monkeypatch)
        monkeypatch.setenv("A2A_ADVERTISE_HEALTH", "false")
        out = swarm_health.swarm_health({})
        assert "Swarm health: health ok · load 50%" in out
        assert "hidden (A2A_ADVERTISE_HEALTH=false)" in out
        assert "Card block:" not in out

    def test_cli_health_maps_to_the_tool(self, monkeypatch, capsys):
        monkeypatch.setattr(swarm_health, "swarm_health", lambda args=None: "HEALTH-OUT")
        parser = argparse.ArgumentParser()
        swarm_cli.register_cli(parser)
        assert swarm_cli.dispatch(parser.parse_args(["health"])) == 0
        assert capsys.readouterr().out.strip() == "HEALTH-OUT"

    def test_swarm_health_tool_is_registered(self):
        assert "swarm_health" in tools._TOOLS
        _handler, description, properties, required = tools._TOOLS["swarm_health"]
        assert "health" in description
        assert properties == {} and required == []
