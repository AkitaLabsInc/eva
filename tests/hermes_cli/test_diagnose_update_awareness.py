"""Diagnosis findings and JSON for Eva's cached GitHub self-update awareness."""

from __future__ import annotations

import json

from hermes_cli import diagnose_cmd
from hermes_platform.host import vitals
from hermes_platform.host.observability import EvidenceSource, FirewallStatus, UpdateState


def _status(**overrides):
    status = {
        "supported": True,
        "update_available": True,
        "behind": 2,
        "current_sha": "a" * 40,
        "target_sha": "b" * 40,
        "branch": "main",
        "dirty": False,
        "held": None,
        "apply": "spawned",
        "commits": ["fix: one", "fix: two"],
        "checked_at": "2026-01-01T00:00:00+00:00",
    }
    status.update(overrides)
    return status


def _by_fingerprint(findings):
    return {finding.fingerprint: finding for finding in findings}


def test_no_receipt_means_no_findings():
    assert diagnose_cmd.findings_from_eva_update_awareness(None) == ()
    assert diagnose_cmd.findings_from_eva_update_awareness({}) == ()


def test_spawned_update_is_info_and_names_the_branch():
    finding = _by_fingerprint(
        diagnose_cmd.findings_from_eva_update_awareness(_status())
    )["eva:update-available"]
    assert finding.severity == "info"
    assert "2 commit(s) behind origin/main" in finding.detail
    assert "aaaaaaaa -> bbbbbbbb" in finding.detail
    assert finding.evidence == ("fix: one", "fix: two")
    assert "Wait for the update" in finding.suggestion


def test_available_but_not_spawned_warns_with_apply_reason():
    finding = _by_fingerprint(
        diagnose_cmd.findings_from_eva_update_awareness(
            _status(apply="dirty-tree", dirty=True)
        )
    )["eva:update-available"]
    assert finding.severity == "warning"
    assert "Local changes in the checkout prevent automatic apply." in finding.detail
    assert "Commit or stash local changes" in finding.suggestion


def test_check_failure_and_spawn_failure_are_both_reported():
    findings = _by_fingerprint(
        diagnose_cmd.findings_from_eva_update_awareness(
            _status(
                error="network unreachable",
                message="GitHub could not be reached",
                apply="spawn-failed",
                apply_error="RuntimeError: detached launch failed",
                output_path="/tmp/hermes/update-output.txt",
            )
        )
    )
    check = findings["eva:update-check-failed"]
    assert check.severity == "warning"
    assert "GitHub could not be reached" in check.detail
    assert "eva update --check" in check.suggestion

    spawn = findings["eva:self-update-failed"]
    assert spawn.severity == "high"
    assert "detached launch failed" in spawn.detail
    assert spawn.evidence == ("/tmp/hermes/update-output.txt",)
    assert "eva logs update" in spawn.suggestion


def test_a_held_release_is_reported_instead_of_available():
    findings = _by_fingerprint(
        diagnose_cmd.findings_from_eva_update_awareness(
            _status(held="release downgrade guard", apply="held")
        )
    )
    assert "eva:update-held" in findings
    assert "eva:update-available" not in findings
    assert findings["eva:update-held"].severity == "warning"


def test_summary_bounds_fields_and_drops_output_path_when_absent():
    summary = diagnose_cmd._eva_update_summary(_status(behind=-1, commits=["a" * 1000]))
    assert summary["behind"] is None
    assert summary["supported"] is True
    assert summary["update_available"] is True
    assert summary["dirty"] is False
    assert summary["checked_at"] == "2026-01-01T00:00:00+00:00"
    assert len(summary["commits"]) == 1
    assert len(summary["commits"][0]) <= diagnose_cmd._MAX_EVIDENCE_CHARS
    assert "output_path" not in summary
    assert diagnose_cmd._eva_update_summary(None) is None


def test_diagnosis_json_includes_the_eva_update_receipt():
    diagnosis = diagnose_cmd.Diagnosis(
        hostname="host",
        since="24h",
        generated_at="2026-01-01T00:00:00+00:00",
        findings=(),
        sources=(EvidenceSource("test", "ok"),),
        firewall=FirewallStatus(),
        updates=UpdateState(),
        vitals=vitals.HostVitals(
            hostname="host",
            uptime_seconds=None,
            load_average=None,
            cpu_count=None,
            cpu_percent=None,
            memory=vitals.MemoryReading(),
            disks=(),
            battery=vitals.BatteryReading(),
            temperature_c=None,
            network=vitals.NetworkReading(),
            processes=None,
            is_root=False,
        ),
        eva_update=diagnose_cmd._eva_update_summary(_status()),
    )
    payload = json.loads(json.dumps(diagnose_cmd.diagnosis_to_dict(diagnosis)))
    assert payload["eva_update"]["update_available"] is True
    assert payload["eva_update"]["apply"] == "spawned"
    assert not diagnosis.exit_code
