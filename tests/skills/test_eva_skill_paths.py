"""Installed skill instructions and standalone launchers use the same Eva paths."""

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from tools import skills_sync, skills_tool

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(("skill", "variable"), [("maps", "MAPS"), ("grounded-citations", "S")])
def test_rendered_script_path_runs_in_a_profile_with_spaces(tmp_path, monkeypatch, skill, variable):
    home = tmp_path / "Eva Home"
    monkeypatch.setenv("HERMES_HOME", str(home))
    skills_sync.sync_skills(quiet=True)
    view = json.loads(skills_tool.skill_view(skill))
    command = next(line for line in view["content"].splitlines() if line.startswith(variable + "="))
    [assignment] = shlex.split(command)
    script = Path(assignment.split("=", 1)[1])
    assert script.is_relative_to(home) and script.is_file()
    run = subprocess.run([sys.executable, str(script), "--help"], cwd=tmp_path, capture_output=True,
                         text=True, timeout=60, check=False)
    assert run.returncode == 0 and "usage:" in run.stdout.lower(), run.stderr


@pytest.mark.platforms("posix")
@pytest.mark.parametrize("skill", ["skills/research/grounded-citations", "optional-skills/productivity/google-workspace"])
def test_standalone_skill_home_follows_new_and_legacy_profiles(tmp_path, skill):
    # Each skill runs with a system interpreter, independently of Eva's checkout.
    env = dict(os.environ, HOME=str(tmp_path), HERMES_DATA_DIR_SUFFIX="", HERMES_HOME="", EVA_HOME="")

    def read_home():
        result = subprocess.run(
            [sys.executable, "-S", "-c", "from _hermes_home import get_hermes_home; print(get_hermes_home())"],
            cwd=ROOT / skill / "scripts", env={**env, "PYTHONPATH": ""}, text=True,
            capture_output=True, timeout=60, check=True,
        )
        return Path(result.stdout.strip())

    assert read_home() == tmp_path / ".eva"
    (tmp_path / ".hermes").mkdir()
    assert read_home() == tmp_path / ".hermes"
    (tmp_path / ".eva").mkdir()
    assert read_home() == tmp_path / ".eva"
    env["EVA_HOME"] = "~/profiles/new"
    assert read_home() == tmp_path / "profiles/new"
    env["HERMES_HOME"] = str(tmp_path / "original")
    assert read_home() == tmp_path / "original"
