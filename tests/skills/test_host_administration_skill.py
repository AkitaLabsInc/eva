"""The bundled maintenance guide is discoverable through the real skill loader."""
import json

import pytest


@pytest.mark.platforms("linux", "freebsd", "netbsd")
def test_host_administration_loads_from_a_fresh_profile(tmp_path, monkeypatch):
    from tools.skills_sync import sync_skills
    from tools.skills_tool import skill_view

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    sync_skills(quiet=True)
    result = json.loads(skill_view("host-administration"))
    assert result["success"] and result["name"] == "host-administration"
    assert result["content"]
