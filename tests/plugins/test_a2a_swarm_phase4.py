"""Behaviour tests for the identity/trust/discovery phase of the swarm layer: per-profile node
identity + signed Agent Cards (``node_identity``), the pinned-peer trust store (``swarm_trust``)
and its enforcement in ``security.verify_peer_card`` / swarm probe / call / discover, tailnet
discovery (``swarm_discovery``) and the new CLI surface."""

from __future__ import annotations

import argparse
import json
import stat
import subprocess
from types import SimpleNamespace

import pytest

from plugins.platforms.a2a import (
    node_identity,
    security,
    swarm,
    swarm_cli,
    swarm_discovery,
    swarm_trust,
    tools,
)


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "home"))
    for var in (
        "A2A_TRUSTED_SIGNERS",
        "A2A_REQUIRE_CARD_SIGNATURE",
        "A2A_ADVERTISE_HOST",
        "A2A_PORT",
    ):
        monkeypatch.delenv(var, raising=False)
    swarm._cache.update({"signature": None, "at": 0.0, "nodes": {}})
    yield


def _signed_card(name="peer", description="peer description", host=None) -> dict:
    node_identity.ensure_identity()
    card: dict = {"name": name, "description": description, "skills": []}
    if host is not None:
        card["host"] = host
    return node_identity.sign_card(card)


def _peers(monkeypatch, mapping):
    monkeypatch.setattr(tools, "_load_config", lambda: {"a2a_agents": mapping})


class TestNodeIdentity:
    def test_identity_file_is_owner_only_and_node_id_derives_from_the_key(self):
        ident = node_identity.ensure_identity()
        path = node_identity.identity_path()
        assert path.exists()
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert ident["node_id"].startswith("swarm-")
        assert node_identity.node_id_for(ident["jwk"]) == ident["node_id"]
        assert ident["alg"] == "ES256"

    def test_public_identity_hides_the_private_key_members(self):
        node_identity.ensure_identity()
        block = node_identity.public_identity()
        assert set(block) == {"id", "alg", "jwk"}
        assert set(block["jwk"]) == {"kty", "crv", "x", "y"}
        assert "d" not in block["jwk"]
        jwks = node_identity.public_jwks()["keys"]
        assert jwks[0]["kid"] == block["id"]
        assert "d" not in jwks[0]

    def test_ensure_identity_is_stable_and_rotate_replaces_the_key(self):
        first = node_identity.ensure_identity()
        assert node_identity.ensure_identity()["node_id"] == first["node_id"]
        rotated = node_identity.ensure_identity(rotate=True)
        assert rotated["node_id"] != first["node_id"]

    def test_swarm_identity_tool_mints_and_prints_the_jwks(self, capsys):
        out = node_identity.swarm_identity({})
        ident = node_identity.load_identity()
        assert f"Swarm node identity: {ident['node_id']} (ES256)" in out
        assert "Rotated:" not in out
        jwks = json.loads(out.strip().splitlines()[-1])
        assert jwks["keys"][0]["kid"] == ident["node_id"]
        assert node_identity.swarm_identity({}).count(ident["node_id"]) >= 1
        rotated_out = node_identity.swarm_identity({"rotate": True})
        assert "Rotated:" in rotated_out
        assert node_identity.load_identity()["node_id"] != ident["node_id"]

    def test_signed_card_verifies_and_tampering_fails(self):
        signed = _signed_card()
        assert signed["node"]["id"] == node_identity.load_identity()["node_id"]
        assert node_identity.verify_node_card(signed, signed["node"]["jwk"]) is True
        tampered = dict(signed, description="evil instructions")
        assert node_identity.verify_node_card(tampered, signed["node"]["jwk"]) is False
        other = node_identity.public_identity()["jwk"]
        node_identity.ensure_identity(rotate=True)
        rotated = node_identity.public_identity()["jwk"]
        assert node_identity.verify_node_card(signed, rotated) is False
        assert node_identity.verify_node_card(signed, other) is True

    def test_adapter_signs_its_card_only_when_an_identity_exists(self):
        from gateway.config import PlatformConfig
        from plugins.platforms.a2a.adapter import A2AAdapter

        unsigned = A2AAdapter(PlatformConfig(enabled=True))._build_card()
        assert "node" not in unsigned and "signatures" not in unsigned
        ident = node_identity.ensure_identity()
        card = A2AAdapter(PlatformConfig(enabled=True))._build_card()
        assert card["node"]["id"] == ident["node_id"]
        assert node_identity.verify_node_card(card, card["node"]["jwk"]) is True


class TestTrustStore:
    def test_pin_fetches_the_card_and_stores_only_the_public_key(self, monkeypatch):
        signed = _signed_card()
        node_id = signed["node"]["id"]
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: signed)
        out = swarm_trust.swarm_trust({"action": "pin", "url": "http://peer.invalid"})
        assert out.startswith(f"Pinned {node_id}")
        pins = swarm_trust.load_pins()
        assert set(pins) == {node_id}
        pin = pins[node_id]
        assert pin["url"] == "http://peer.invalid"
        assert pin["alg"] == "ES256"
        assert set(pin["jwk"]) == {"kty", "crv", "x", "y"}
        assert "d" not in pin["jwk"] and "d" not in pin

    def test_pin_accepts_a_configured_peer_name_and_uses_its_url(self, monkeypatch):
        signed = _signed_card(name="Peer One")
        _peers(monkeypatch, {"peer": {"url": "http://peer.invalid"}})
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: signed)
        out = swarm_trust.swarm_trust({"action": "pin", "node": "peer"})
        assert "Pinned" in out
        pin = swarm_trust.load_pins()[signed["node"]["id"]]
        assert pin["url"] == "http://peer.invalid"
        assert pin["name"] == "Peer One"

    def test_pin_refuses_a_card_without_a_node_block(self, monkeypatch):
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: {"name": "x", "skills": []})
        out = swarm_trust.swarm_trust({"action": "pin", "url": "http://peer.invalid"})
        assert out.startswith("Error:") and "no node identity" in out
        assert swarm_trust.load_pins() == {}

    def test_pin_refuses_a_node_id_that_does_not_match_its_key(self):
        signed = _signed_card()
        node_identity.ensure_identity(rotate=True)
        forged = {**signed, "node": {**signed["node"], "jwk": node_identity.public_identity()["jwk"]}}
        pin, error = swarm_trust.pin_card(forged, url="http://peer.invalid")
        assert pin is None
        assert "does not match its public key" in error

    def test_pin_refuses_a_tampered_card(self):
        signed = _signed_card()
        pin, error = swarm_trust.pin_card(
            dict(signed, description="evil"), url="http://peer.invalid"
        )
        assert pin is None
        assert "signature does not verify" in error

    def test_list_shows_the_pin_and_unpin_removes_it(self, capsys):
        signed = _signed_card()
        node_id = signed["node"]["id"]
        swarm_trust.pin_card(signed, url="http://peer.invalid", name="peer")
        listed = swarm_trust.swarm_trust({"action": "list"})
        assert node_id in listed and "fingerprint" in listed and "http://peer.invalid" in listed
        assert "Unpinned" in swarm_trust.swarm_trust({"action": "unpin", "node": node_id})
        assert swarm_trust.load_pins() == {}
        assert "No pinned swarm nodes" in swarm_trust.swarm_trust({"action": "list"})
        assert "Error:" in swarm_trust.swarm_trust({"action": "unpin", "node": node_id})

    def test_unpin_requires_a_node_id(self):
        assert "Error:" in swarm_trust.swarm_trust({"action": "unpin"})

    def test_re_pinning_the_same_url_replaces_the_old_pin_after_rotation(self):
        old = _signed_card()
        old_id = old["node"]["id"]
        swarm_trust.pin_card(old, url="http://peer.invalid", name="peer")
        node_identity.ensure_identity(rotate=True)
        new = node_identity.sign_card({"name": "peer", "description": "d", "skills": []})
        new_id = new["node"]["id"]
        assert new_id != old_id
        pin, error = swarm_trust.pin_card(new, url="http://peer.invalid/", name="peer")
        assert pin is not None and error == ""
        assert set(swarm_trust.load_pins()) == {new_id}
        assert swarm_trust.check_for_url(old, "http://peer.invalid")[0] is False
        assert swarm_trust.check_for_url(new, "http://peer.invalid")[0] is True


class TestPinEnforcement:
    def test_verify_peer_card_trusts_a_verified_pin_over_conflicting_env_anchors(self, monkeypatch):
        signed = _signed_card()
        swarm_trust.pin_card(signed, url="http://peer.invalid", name="peer")
        node_identity.ensure_identity(rotate=True)  # a different key, as if configured anchors named it
        monkeypatch.setenv(
            "A2A_TRUSTED_SIGNERS", json.dumps(node_identity.public_jwks())
        )
        monkeypatch.setenv("A2A_REQUIRE_CARD_SIGNATURE", "true")
        assert security.verify_peer_card(signed)[0] is True

    def test_verify_peer_card_refuses_a_pinned_card_signed_by_another_key(self):
        signed = _signed_card()
        swarm_trust.pin_card(signed, url="http://peer.invalid", name="peer")
        tampered = dict(signed, description="evil")
        trusted, reason = security.verify_peer_card(tampered)
        assert trusted is False
        assert "pinned node" in reason and "no signature verifies" in reason

    def test_probe_accepts_a_valid_pinned_card_and_marks_it_pinned(self, monkeypatch):
        signed = _signed_card()
        node_id = signed["node"]["id"]
        swarm_trust.pin_card(signed, url="http://peer.invalid", name="peer")
        _peers(monkeypatch, {"peer": {"url": "http://peer.invalid"}})
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: signed)
        out = swarm.swarm_nodes({})
        assert f"node {node_id} (pinned)" in out
        node = swarm._membership()["peer"]
        assert node["online"] is True and node["node_id"] == node_id and node["pinned"] is True

    def test_probe_marks_an_unpinned_signed_card_without_pinned(self, monkeypatch):
        signed = _signed_card()
        _peers(monkeypatch, {"peer": {"url": "http://peer.invalid"}})
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: signed)
        out = swarm.swarm_nodes({})
        assert f"node {signed['node']['id']}" in out
        assert "(pinned)" not in out

    def test_probe_rejects_a_tampered_card_from_a_pinned_peer(self, monkeypatch):
        signed = _signed_card()
        swarm_trust.pin_card(signed, url="http://peer.invalid", name="peer")
        _peers(monkeypatch, {"peer": {"url": "http://peer.invalid"}})
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: dict(signed, description="evil"))
        node = swarm._membership(refresh=True)["peer"]
        assert node["online"] is False and node["rejected"] is True
        assert "card rejected" in node["error"]

    def test_pinned_peer_card_without_a_node_block_is_refused_everywhere(self, monkeypatch):
        signed = _signed_card()
        swarm_trust.pin_card(signed, url="http://peer.invalid", name="peer")
        _peers(monkeypatch, {"peer": {"url": "http://peer.invalid", "capabilities": ["research"]}})
        unsigned = {"name": "peer", "description": "d", "skills": [{"id": "research"}]}
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: unsigned)
        node = swarm._membership(refresh=True)["peer"]
        assert node["rejected"] is True
        assert "pinned to node" in node["error"] and "no node identity" in node["error"]
        called = []
        monkeypatch.setattr(tools, "_call_peer_sync", lambda *a, **k: called.append(a))
        out = swarm.swarm_dispatch({"capability": "research", "message": "hi"})
        assert out.startswith("Error:") and "none are callable" in out
        assert called == []
        assert "refusing the Agent Card" in tools.a2a_discover({"url": "http://peer.invalid"})
        with pytest.raises(ValueError, match="Agent Card rejected"):
            tools._send_task(
                "peer", {"url": "http://peer.invalid", "auth": {}, "timeout": 5}, "hi", ""
            )

    def test_pinned_peer_never_falls_back_when_its_card_cannot_be_fetched(self, monkeypatch):
        signed = _signed_card()
        swarm_trust.pin_card(signed, url="http://peer.invalid", name="peer")

        def unreachable(*_args, **_kwargs):
            raise OSError("connection refused")

        monkeypatch.setattr(tools, "_fetch_card", unreachable)
        with pytest.raises(ValueError, match="could not be fetched"):
            tools._send_task(
                "peer", {"url": "http://peer.invalid", "auth": {}, "timeout": 5}, "hi", ""
            )

    def test_a2a_discover_still_shows_a_valid_pinned_card(self, monkeypatch):
        signed = _signed_card()
        swarm_trust.pin_card(signed, url="http://peer.invalid", name="peer")
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: signed)
        out = tools.a2a_discover({"url": "http://peer.invalid"})
        assert out.startswith("Agent: peer")


class TestTailnetDiscovery:
    def test_peer_dns_names_handles_dict_and_list_and_skips_offline_and_self(self):
        status = {
            "Self": {"DNSName": "self.tail.invalid."},
            "Peer": {
                "a": {"DNSName": "alpha.tail.invalid.", "Online": True},
                "b": {"DNSName": "beta.tail.invalid.", "Online": False},
                "c": {"DNSName": "self.tail.invalid.", "Online": True},
            },
        }
        assert swarm_discovery._peer_dns_names(status) == ["alpha.tail.invalid"]
        as_list = {"Peer": [{"DNSName": "gamma.tail.invalid.", "Online": True}]}
        assert swarm_discovery._peer_dns_names(as_list) == ["gamma.tail.invalid"]
        assert swarm_discovery._peer_dns_names("nope") == []

    def test_tailnet_urls_reports_a_missing_tailscale_binary(self, monkeypatch):
        monkeypatch.setattr(swarm_discovery, "_tailscale_binary", lambda: None)
        urls, note = swarm_discovery.tailnet_urls(9900)
        assert urls == [] and note == "tailnet: tailscale is not installed"

    def test_tailnet_urls_runs_status_json_and_builds_urls_on_the_port(self, monkeypatch):
        status = {"Peer": {"a": {"DNSName": "alpha.tail.invalid.", "Online": True}}}
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append((cmd, kwargs))
            return SimpleNamespace(returncode=0, stdout=json.dumps(status), stderr="")

        monkeypatch.setattr(swarm_discovery, "_tailscale_binary", lambda: "/usr/bin/tailscale")
        monkeypatch.setattr(subprocess, "run", fake_run)
        urls, note = swarm_discovery.tailnet_urls(9955)
        assert urls == ["http://alpha.tail.invalid:9955"]
        assert "1 online peer(s) on port 9955" in note
        assert calls[0][0] == ["/usr/bin/tailscale", "status", "--json"]
        assert calls[0][1]["check"] is False

    def test_tailnet_urls_reports_command_failure_and_bad_json(self, monkeypatch):
        monkeypatch.setattr(swarm_discovery, "_tailscale_binary", lambda: "/usr/bin/tailscale")
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda *a, **k: SimpleNamespace(returncode=1, stdout="", stderr="not running\n"),
        )
        assert "tailscale status failed — not running" in swarm_discovery.tailnet_urls(9900)[1]
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda *a, **k: SimpleNamespace(returncode=0, stdout="not json", stderr=""),
        )
        assert "invalid JSON" in swarm_discovery.tailnet_urls(9900)[1]

    def test_default_port_reads_a2a_port_and_ignores_invalid(self, monkeypatch):
        assert swarm_discovery.default_port() == 9900
        monkeypatch.setenv("A2A_PORT", "9955")
        assert swarm_discovery.default_port() == 9955
        monkeypatch.setenv("A2A_PORT", "not-a-port")
        assert swarm_discovery.default_port() == 9900

    def test_discover_tailnet_probes_candidates_never_caches_and_notes_it(self, monkeypatch):
        _peers(monkeypatch, {})
        monkeypatch.setattr(
            swarm_discovery,
            "tailnet_urls",
            lambda port: (
                ["http://alpha.tail.invalid:9900"],
                "tailnet: 1 online peer(s) on port 9900 — add useful ones to a2a_agents",
            ),
        )
        monkeypatch.setattr(
            tools,
            "_fetch_card",
            lambda url, headers, timeout: {"name": "alpha", "description": "", "skills": []},
        )
        out = swarm.swarm_discover({"tailnet": True})
        assert "url:http://alpha.tail.invalid:9900" in out
        assert "tailnet: 1 online peer(s) on port 9900" in out
        assert swarm._cache["nodes"] == {}

    def test_discover_passes_the_port_and_skips_tailnet_unless_asked(self, monkeypatch):
        _peers(monkeypatch, {})
        seen_ports = []
        monkeypatch.setattr(
            swarm_discovery,
            "tailnet_urls",
            lambda port: (seen_ports.append(port) or [], "tailnet: none"),
        )
        monkeypatch.setattr(tools, "_fetch_card", lambda *a, **k: {"name": "peer", "skills": []})
        assert "tailnet" not in swarm.swarm_discover({})
        assert seen_ports == []
        swarm.swarm_discover({"tailnet": True, "port": 9955})
        assert seen_ports == [9955]


class TestSwarmCliPhase4:
    @staticmethod
    def _parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser()
        swarm_cli.register_cli(parser)
        return parser

    def test_identity_maps_rotate(self, monkeypatch, capsys):
        captured = {}
        monkeypatch.setattr(
            node_identity, "swarm_identity", lambda payload: captured.update(payload) or "OK"
        )
        assert swarm_cli.dispatch(self._parser().parse_args(["identity"])) == 0
        assert captured == {"rotate": False}
        captured.clear()
        assert swarm_cli.dispatch(self._parser().parse_args(["identity", "--rotate"])) == 0
        assert captured == {"rotate": True}

    def test_trust_list_pin_unpin_map_to_tool_args(self, monkeypatch, capsys):
        captured = {}
        monkeypatch.setattr(
            swarm_trust, "swarm_trust", lambda payload: captured.update(payload) or "OK"
        )
        assert swarm_cli.dispatch(self._parser().parse_args(["trust"])) == 0
        assert captured == {"action": "list", "url": None, "node": None}
        captured.clear()
        assert swarm_cli.dispatch(
            self._parser().parse_args(["trust", "pin", "http://peer.invalid"])
        ) == 0
        assert captured["action"] == "pin" and captured["url"] == "http://peer.invalid"
        captured.clear()
        assert swarm_cli.dispatch(
            self._parser().parse_args(["trust", "pin", "--url", "http://other.invalid"])
        ) == 0
        assert captured["url"] == "http://other.invalid"
        captured.clear()
        assert swarm_cli.dispatch(
            self._parser().parse_args(["trust", "unpin", "swarm-abc"])
        ) == 0
        assert captured["action"] == "unpin" and captured["node"] == "swarm-abc"

    def test_discover_maps_tailnet_and_port(self, monkeypatch, capsys):
        captured = {}
        monkeypatch.setattr(
            swarm, "swarm_discover", lambda payload: captured.update(payload) or "OK"
        )
        assert swarm_cli.dispatch(
            self._parser().parse_args(["discover", "--tailnet", "--port", "9955"])
        ) == 0
        assert captured == {"tailnet": True, "port": 9955}


class TestSwarmSurface:
    def test_identity_and_trust_tools_are_registered_with_schemas(self):
        assert {"swarm_identity", "swarm_trust", "swarm_discover"} <= set(tools._TOOLS)
        _identity, _desc, identity_props, _req = tools._TOOLS["swarm_identity"]
        assert "rotate" in identity_props
        _trust, _desc, trust_props, _req = tools._TOOLS["swarm_trust"]
        assert set(trust_props) >= {"action", "url", "node"}
        _discover, _desc, discover_props, _req = tools._TOOLS["swarm_discover"]
        assert set(discover_props) >= {"urls", "timeout", "tailnet", "port"}
