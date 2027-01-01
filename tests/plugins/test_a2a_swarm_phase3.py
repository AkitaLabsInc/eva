"""Behaviour tests for the EvaOS-integration phase of the swarm layer: host facts on the Agent
Card and node records, the ``swarm_consensus`` healing gate, and the ``eva a2a`` CLI."""

from __future__ import annotations

import argparse

import pytest

from plugins.platforms.a2a import host_info, protocol, security, swarm, swarm_cli, swarm_plan, tools


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("A2A_ADVERTISE_HOST", raising=False)
    swarm._cache.update({"signature": None, "at": 0.0, "nodes": {}})
    yield


def _card(host: dict | None = None, skills: list | None = None) -> dict:
    card = {"name": "peer", "description": "", "skills": skills or []}
    if host is not None:
        card["host"] = host
    return card


def _peers(monkeypatch, mapping):
    monkeypatch.setattr(tools, "_load_config", lambda: {"a2a_agents": mapping})


def _online(monkeypatch, names=("alpha",), capabilities=("research",), host=None, skills=None):
    _peers(
        monkeypatch,
        {
            name: {"url": f"http://{name}.invalid", "capabilities": list(capabilities)}
            for name in names
        },
    )
    monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: _card(host, skills))



class TestHostFacts:
    def test_adamantium_peer_can_be_selected_by_distribution_or_abi(self, monkeypatch):
        from hermes_platform.host import summary

        machine = {"os_family": "freebsd", "os_release": "15.2-RELEASE",
                   "os_distribution": "adamantium", "os_edition": "Core"}
        monkeypatch.setattr(summary, "machine_facts", lambda: {"machine": machine})
        host = host_info.host_facts()
        assert "Adamantium Core" in host_info.host_summary(host)
        _online(monkeypatch, names=["workhorse"], host=host)
        for capability in ("adamantium", "freebsd"):
            targets, _ = swarm._targets(capability)
            assert [name for name, _ in targets] == ["workhorse"]

    def test_host_facts_are_flat_scalars_and_signable(self):
        host = host_info.host_facts()
        assert host.get("os_family")
        assert "hostname" not in host
        assert all(isinstance(value, (str, int, bool)) for value in host.values())
        card = protocol.build_agent_card(
            name="node", url="http://node.example", description="d", host=host
        )
        assert card["host"] == host
        from plugins.platforms.a2a import card_signature

        assert b'"host"' in card_signature.canonicalize(card)

    def test_advertise_host_false_keeps_facts_off_the_card(self, monkeypatch):
        from gateway.config import PlatformConfig
        from plugins.platforms.a2a.adapter import A2AAdapter

        monkeypatch.setenv("A2A_ADVERTISE_HOST", "false")
        assert host_info.host_facts() == {}
        adapter = A2AAdapter(PlatformConfig(enabled=True))
        assert "host" not in adapter._build_card()

    def test_card_advertises_host_block_by_default(self):
        from gateway.config import PlatformConfig
        from plugins.platforms.a2a.adapter import A2AAdapter

        adapter = A2AAdapter(PlatformConfig(enabled=True))
        card = adapter._build_card()
        assert card["host"]["os_family"] == host_info.host_facts()["os_family"]

    def test_host_summary_formats_known_fields(self):
        summary = host_info.host_summary(
            {"os": "NetBSD 10.0", "arch": "x86_64", "cpu_count": 4, "ram_gb": 8, "machine_kind": "vm"}
        )
        assert summary == "NetBSD 10.0 · x86_64 · 4 CPU · 8 GB · vm"
        assert host_info.host_summary(None) == ""
        assert host_info.host_summary({"os_family": "linux", "os_release": "6.8"}) == "linux 6.8"

    def test_a2a_discover_shows_the_peer_host_line(self, monkeypatch):
        card = protocol.build_agent_card(
            name="peer",
            url="https://peer.example",
            description="d",
            host={"os": "NetBSD 10.0", "arch": "x86_64", "cpu_count": 4, "ram_gb": 8},
        )
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: card)
        out = tools.a2a_discover({"url": "https://peer.example"})
        assert "Host: NetBSD 10.0 · x86_64 · 4 CPU · 8 GB" in out

    def test_swarm_nodes_shows_host_and_matches_host_capability(self, monkeypatch):
        host = {
            "os": "NetBSD 10.0",
            "os_family": "netbsd",
            "arch": "x86_64",
            "cpu_count": 4,
            "ram_gb": 8,
            "machine_kind": "vm",
        }
        _peers(monkeypatch, {"evaos": {"url": "http://evaos.invalid"}})
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: _card(host))
        out = swarm.swarm_nodes({})
        assert "NetBSD 10.0 · x86_64 · 4 CPU · 8 GB · vm" in out
        node = swarm._membership()["evaos"]
        assert node["host"]["os_family"] == "netbsd"
        assert swarm._node_matches(node, "netbsd")
        assert swarm._node_matches(node, "x86_64")
        targets, _ = swarm._targets("netbsd", 0)
        assert [name for name, _ in targets] == ["evaos"]


class TestSwarmConsensus:
    def test_requires_action(self):
        assert "'action' is required" in swarm.swarm_consensus({})

    def test_approved_when_quorum_met_and_prompt_carries_the_evidence(self, monkeypatch):
        _online(monkeypatch, ["alpha", "beta", "gamma"])
        messages = []

        def fake_call(name, entry, message, context_id=""):
            messages.append(message)
            reply = {
                "alpha": "APPROVE — npf is down here too",
                "beta": "APPROVE",
                "gamma": "APPROVE: agree with the diagnosis",
            }[name]
            return (name, reply)

        monkeypatch.setattr(tools, "_call_peer_sync", fake_call)
        out = swarm.swarm_consensus(
            {"action": "restart npfd", "evidence": "npfd not running", "capability": "research"}
        )
        assert (
            "Consensus on 'restart npfd': APPROVED — 3/2 approval(s) of 3 valid vote(s)"
            in out
        )
        assert "- alpha: APPROVE — npf is down here too" in out
        assert "Proposed host action: restart npfd" in messages[0]
        assert "Evidence reported: npfd not running" in messages[0]
        assert "APPROVE or REJECT" in messages[0]

    def test_any_reject_is_a_veto(self, monkeypatch):
        _online(monkeypatch, ["alpha", "beta"])
        replies = {
            "alpha": "APPROVE",
            "beta": "REJECT: disk is still rebuilding, wait for it",
        }
        monkeypatch.setattr(
            tools, "_call_peer_sync", lambda name, entry, msg, ctx="": (name, replies[name])
        )
        out = swarm.swarm_consensus({"action": "reboot", "capability": "research"})
        assert "REJECTED — vetoed by beta (1 approve, 1 reject)" in out
        assert "- beta: REJECT — disk is still rebuilding, wait for it" in out

    def test_quorum_shortfall_is_no_consensus(self, monkeypatch):
        _online(monkeypatch, ["alpha", "beta"])
        monkeypatch.setattr(
            tools, "_call_peer_sync", lambda name, entry, msg, ctx="": (name, "APPROVE")
        )
        out = swarm.swarm_consensus(
            {"action": "reload firewall", "capability": "research", "quorum": 3}
        )
        assert "NO CONSENSUS — 2 approve, 0 reject, 3 required" in out

    def test_unrecognised_or_failed_replies_never_count_as_approval(self, monkeypatch):
        _online(monkeypatch, ["alpha", "beta", "gamma"])
        replies = {"alpha": "maybe later", "beta": "Error: connection refused", "gamma": "APPROVE"}
        monkeypatch.setattr(
            tools, "_call_peer_sync", lambda name, entry, msg, ctx="": (name, replies[name])
        )
        out = swarm.swarm_consensus({"action": "restart pulse", "capability": "research"})
        # valid votes = 1 (gamma) -> required 1 -> approved, the others are surfaced
        assert "APPROVED — 1/1 approval(s) of 1 valid vote(s)" in out
        assert "- alpha: unrecognised reply (not counted as approval)" in out
        assert "- beta: Error: connection refused" in out

    def test_no_answer_is_not_approval(self, monkeypatch):
        _online(monkeypatch, ["alpha", "beta"])
        monkeypatch.setattr(
            tools, "_call_peer_sync", lambda name, entry, msg, ctx="": (name, "Error: down")
        )
        out = swarm.swarm_consensus({"action": "restart pulse", "capability": "research"})
        assert "NO CONSENSUS — 0 approve, 0 reject, 1 required" in out
        assert "APPROVED" not in out

    def test_no_peers_is_an_error_and_never_approval(self, monkeypatch):
        _peers(monkeypatch, {})
        out = swarm.swarm_consensus({"action": "reboot"})
        assert out.startswith("Error:")
        assert "treat as NOT approved" in out

    @pytest.mark.parametrize(
        "reply, expected",
        [
            ("", ("", "")),
            ("APPROVE", ("approve", "")),
            ("APPROVE — npf is down here too", ("approve", "npf is down here too")),
            ("REJECT: disk is still rebuilding", ("reject", "disk is still rebuilding")),
            ("Approved by peer.", ("approve", "by peer")),
            ("maybe later", ("", "")),
        ],
    )
    def test_parse_consensus(self, reply, expected):
        assert swarm._parse_consensus(reply) == expected


class TestSwarmCli:
    @staticmethod
    def _parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser()
        swarm_cli.register_cli(parser)
        return parser

    def test_nodes_prints_tool_output(self, monkeypatch, capsys):
        monkeypatch.setattr(swarm, "swarm_nodes", lambda args=None: "PEERS-OUT")
        args = self._parser().parse_args(["nodes"])
        assert swarm_cli.dispatch(args) == 0
        assert capsys.readouterr().out.strip() == "PEERS-OUT"

    def test_status_shows_nodes_and_plans(self, monkeypatch, capsys):
        monkeypatch.setattr(swarm, "swarm_nodes", lambda args=None: "NODES-OUT")
        monkeypatch.setattr(swarm_plan, "swarm_board", lambda args=None: "PLANS-OUT")
        assert swarm_cli.dispatch(self._parser().parse_args([])) == 0
        out = capsys.readouterr().out
        assert "NODES-OUT" in out and "PLANS-OUT" in out

    def test_error_output_returns_nonzero(self, monkeypatch, capsys):
        monkeypatch.setattr(swarm, "swarm_nodes", lambda args=None: "Error: nope")
        assert swarm_cli.dispatch(self._parser().parse_args(["nodes"])) == 1
        assert "Error: nope" in capsys.readouterr().out

    def test_dispatch_maps_flags_to_tool_args(self, monkeypatch, capsys):
        captured = {}

        def fake_dispatch(payload):
            captured.update(payload)
            return "OK"

        monkeypatch.setattr(swarm, "swarm_dispatch", fake_dispatch)
        args = self._parser().parse_args(
            ["dispatch", "research", "summarize", "today", "--mode", "best", "--quorum", "2", "--limit", "1"]
        )
        assert swarm_cli.dispatch(args) == 0
        assert captured == {
            "capability": "research",
            "message": "summarize today",
            "mode": "best",
            "quorum": 2,
            "limit": 1,
        }

    def test_vote_and_consensus_map_to_tool_args(self, monkeypatch, capsys):
        captured = {}

        def fake_vote(payload):
            captured.update(payload)
            return "OK"

        def fake_consensus(payload):
            captured.update(payload)
            return "OK"

        monkeypatch.setattr(swarm, "swarm_vote", fake_vote)
        monkeypatch.setattr(swarm, "swarm_consensus", fake_consensus)
        args = self._parser().parse_args(
            ["vote", "deploy", "now?", "--options", "deploy,wait", "--quorum", "2"]
        )
        assert swarm_cli.dispatch(args) == 0
        assert captured == {"question": "deploy now?", "options": "deploy,wait", "quorum": 2}
        captured.clear()
        args = self._parser().parse_args(
            ["consensus", "restart", "npfd", "--evidence", "npfd not running", "--quorum", "2"]
        )
        assert swarm_cli.dispatch(args) == 0
        assert captured == {"action": "restart npfd", "evidence": "npfd not running", "quorum": 2}

    def test_discover_maps_urls_and_timeout(self, monkeypatch, capsys):
        captured = {}

        def fake_discover(payload):
            captured.update(payload)
            return "OK"

        monkeypatch.setattr(swarm, "swarm_discover", fake_discover)
        args = self._parser().parse_args(
            ["discover", "--urls", "http://a.invalid", "--timeout", "3"]
        )
        assert swarm_cli.dispatch(args) == 0
        assert captured == {"urls": "http://a.invalid", "timeout": 3}

    def test_plan_reads_tasks_file_and_run_board_map(self, monkeypatch, tmp_path, capsys):
        tasks_file = tmp_path / "tasks.json"
        tasks_file.write_text('[{"id": "a", "message": "m"}]', encoding="utf-8")
        captured = {}

        def fake_plan(payload):
            captured.update(payload)
            return "OK"

        def fake_run(payload):
            captured.update(payload)
            return "OK"

        def fake_board(payload):
            captured.update(payload)
            return "OK"

        monkeypatch.setattr(swarm_plan, "swarm_plan", fake_plan)
        monkeypatch.setattr(swarm_plan, "swarm_run", fake_run)
        monkeypatch.setattr(swarm_plan, "swarm_board", fake_board)
        args = self._parser().parse_args(
            ["plan", "--goal", "g", "--tasks-file", str(tasks_file), "--replace"]
        )
        assert swarm_cli.dispatch(args) == 0
        assert captured["goal"] == "g"
        assert captured["tasks"] == '[{"id": "a", "message": "m"}]'
        assert captured["replace"] is True
        captured.clear()
        args = self._parser().parse_args(["run", "plan-abc", "--retries", "3", "--force"])
        assert swarm_cli.dispatch(args) == 0
        assert captured == {"plan_id": "plan-abc", "retries": 3, "force": True}
        captured.clear()
        args = self._parser().parse_args(["board", "plan-abc", "write", "--full"])
        assert swarm_cli.dispatch(args) == 0
        assert captured == {"plan_id": "plan-abc", "task_id": "write", "full": True}

    def test_plan_reports_unreadable_tasks_file(self, tmp_path, capsys):
        args = self._parser().parse_args(
            ["plan", "--goal", "g", "--tasks-file", str(tmp_path / "missing.json")]
        )
        assert swarm_cli.dispatch(args) == 1
        assert "could not read tasks file" in capsys.readouterr().err


class TestCliRegistration:
    def test_plugin_register_wires_the_a2a_cli_command(self):
        import plugins.platforms.a2a as a2a_plugin

        class _Ctx:
            def __init__(self):
                self.tools, self.platforms, self.cli = [], [], []

            def register_tool(self, **kwargs):
                self.tools.append(kwargs)

            def register_platform(self, **kwargs):
                self.platforms.append(kwargs)

            def register_cli_command(self, **kwargs):
                self.cli.append(kwargs)

        ctx = _Ctx()
        a2a_plugin.register(ctx)
        assert len(ctx.cli) == 1
        command = ctx.cli[0]
        assert command["name"] == "a2a"
        assert command["setup_fn"] is swarm_cli.register_cli
        assert command["handler_fn"] is swarm_cli.dispatch
        assert any(tool["name"] == "swarm_consensus" for tool in ctx.tools)
