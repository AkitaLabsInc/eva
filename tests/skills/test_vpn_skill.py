"""The bundled VPN guide loads through the real skill loader."""

import json

import pytest


@pytest.mark.platforms("linux", "macos", "windows", "freebsd", "netbsd")
def test_vpn_skill_loads_from_a_fresh_profile(tmp_path, monkeypatch):
    from tools.skills_sync import sync_skills
    from tools.skills_tool import skill_view

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    sync_skills(quiet=True)
    result = json.loads(skill_view("vpn"))
    assert result["success"] and result["name"] == "vpn"
    assert "eva vpn status" in result["content"]
