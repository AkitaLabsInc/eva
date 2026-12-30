"""Native evidence is consumed as data and only aggregate counters leave the reader."""
from __future__ import annotations

import json


def test_failed_then_accepted_requires_an_ordered_match_on_the_same_ssh_source(tmp_path):
    from hermes_platform.host.netbsd import logs

    path = tmp_path / "authlog"
    cursor = {}
    prefix = "Dec 30 10:11:01 box sshd[91]: "
    failed = prefix + "Failed password for invalid user example from 192.0.2.8 port 50 ssh2\n"
    accepted = prefix + "Accepted publickey for operator from 192.0.2.8 port 51 ssh2\n"
    path.write_text(failed * 5)
    assert logs.auth_window(path, cursor) == (0, False)
    with path.open("a") as handle:
        handle.write(accepted + failed * 3 + accepted.replace("192.0.2.8", "192.0.2.7"))
    logs.auth_window(path, cursor)
    assert cursor["auth_after_failures"] == 0
    with path.open("a") as handle:
        handle.write(failed * 3 + accepted)
    logs.auth_window(path, cursor)
    assert cursor["auth_after_failures"] == 1
    assert "192.0.2" not in json.dumps(cursor) and "operator" not in json.dumps(cursor)
    logs.auth_window(path, cursor)
    assert cursor["auth_after_failures"] == 0


def test_npf_checks_the_live_rules_and_hook_without_reporting_a_policy_body():
    from hermes_platform.host.netbsd.guard import policy_status

    rules = 'group "external" {\n ruleset "blocklistd"\n}\ngroup default {\n block all\n}\n'
    live = '# filtering: active\n' + rules.replace('"blocklistd"', '"blocklistd" # id="3"')
    assert policy_status(live, rules) == {"hook": True, "policy_match": True}
    assert policy_status(live.replace('"blocklistd"', '"other"'), rules) == {"hook": False, "policy_match": False}
    assert policy_status(None, rules) == {"hook": None, "policy_match": None}
    assert policy_status(live, None) == {"hook": True, "policy_match": None}


def test_rearming_only_starts_an_enabled_matching_filter_and_checks_the_result(monkeypatch):
    import pytest
    from hermes_platform.host.netbsd import operations

    calls = []
    policy = {"state": "inactive", "guard": {"hook": True, "policy_match": False}}
    monkeypatch.setattr(operations.sensors, "firewall", lambda: policy)
    monkeypatch.setattr(operations, "filter_enabled", lambda: True)
    monkeypatch.setattr(operations.sensors, "command", lambda *args: calls.append(args) or "")
    with pytest.raises(ValueError):
        operations.firewall(True)
    policy["guard"]["policy_match"] = True
    operations.firewall(False)
    assert calls == []
    with pytest.raises(ValueError):
        operations.firewall(True)
    assert calls == [("/sbin/npfctl", "start")]
    policy["state"] = "active"
    operations.firewall(True)
    assert len(calls) == 1
