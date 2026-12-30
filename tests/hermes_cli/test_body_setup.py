"""Configuring the EvaOS monitor uses the real installer against an isolated staging tree."""
from __future__ import annotations

import argparse
import json

import pytest

from hermes_cli.host_cmd import cmd_host
from hermes_cli.subcommands.host import build_host_parser


def _command(*args):
    parser = argparse.ArgumentParser()
    build_host_parser(parser.add_subparsers(), cmd_host=cmd_host)
    cmd_host(parser.parse_args(["host", *args]))


@pytest.mark.platforms("posix")
def test_setup_preserves_existing_policy_and_verifies_each_change(tmp_path, capsys):
    stage = tmp_path / "appliance preview"
    stage.mkdir()

    def run(*options):
        _command("setup", "--stage", str(stage), "--json", *options)
        return json.loads(capsys.readouterr().out)

    plan = run()
    assert not list(stage.iterdir()) and plan["policy"] == "observe"
    assert {"policy", "service", "savecore", "archive", "schedule"} == set(plan["changes"])
    applied = run("--policy", "both", "--apply")
    assert applied["verified"] and applied["policy"] == "both"
    config = stage / "etc/rc.conf.d/eva_body"
    before = config.stat()
    assert run()["policy"] == "both"
    assert run("--apply")["changes"] == []
    assert config.stat().st_ino == before.st_ino
    assert not (stage / "var/backups/evaos").exists()
    (stage / "etc/rc.d/eva_body").unlink()
    assert run("--apply")["changes"] == ["service"]
    assert run()["policy"] == "both"
    assert run("--policy", "heal")["changes"] == ["policy"]
    assert run("--policy", "heal", "--apply")["verified"]
    assert run()["policy"] == "heal"


@pytest.mark.platforms("posix")
def test_setup_preserves_unrecognized_settings_and_rejects_live_root(tmp_path):
    config = tmp_path / "etc/rc.conf.d/eva_body"
    config.parent.mkdir(parents=True)
    marker = tmp_path / "executed"
    config.write_text(f"eva_body=YES\ntouch {marker}\n")
    for args in (["setup", "--stage", str(tmp_path), "--apply"], ["setup", "--stage", "/"],
                 ["check", "--policy", "heal"], ["maintain", "--stage", str(tmp_path)]):
        with pytest.raises(SystemExit):
            _command(*args)
    assert not marker.exists()
    assert "touch" in config.read_text()
    assert not (tmp_path / "etc/rc.d/eva_body").exists()
