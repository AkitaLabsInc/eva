"""Eva code and existing launchers must work in the same process and profile."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


def test_module_launch_can_reach_bootstrap_without_constants(tmp_path):
    """A partial source update must reach the launcher's repair step first."""
    root = Path(__file__).resolve().parents[1]
    (tmp_path / "hermes_cli").mkdir()
    for file in ("eva.py", "hermes_cli/__init__.py", "hermes_cli/main.py"):
        shutil.copy2(root / file, tmp_path / file)
    (tmp_path / "hermes_bootstrap.py").write_text("print('repair reached')\nraise SystemExit(0)\n")
    result = subprocess.run(
        [sys.executable, "-S", "-m", "eva"], cwd=tmp_path, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(tmp_path), "HERMES_HOME": str(tmp_path / "home")},
        timeout=60, check=False,
    )
    assert result.returncode == 0 and result.stdout.strip() == "repair reached", result.stderr


@pytest.mark.parametrize("first", ["eva", "hermes"])
def test_mixed_imports_share_modules_in_either_order(tmp_path, first):
    # A new interpreter also tests that loading the facade leaves the CLI and storage asleep.
    program = """
import importlib
import sys

if sys.argv[1] == "hermes":
    import hermes_constants, hermes_scope
import eva
assert "hermes_cli.main" not in sys.modules
assert "persistence_assembly" not in sys.modules
assert "hermes_yaml" not in sys.modules
for name in ("bootstrap", "constants", "constants_scratch", "constants_scratch_detach",
             "constants_scratch_stuck", "dir_acl", "logging", "scope", "startup_watchdog",
             "state_common", "state_loop_guard", "time", "yaml"):
    assert getattr(eva, name) is importlib.import_module("hermes_" + name), name
assert eva.yaml.safe_load("enabled: yes") == {"enabled": True}
assert "hermes_state" not in sys.modules and "hermes_state_registry" not in sys.modules
"""
    subprocess.run(
        [sys.executable, "-c", program, first], cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, "HERMES_HOME": str(tmp_path)}, check=True, timeout=60,
    )


def test_eva_and_legacy_callers_share_the_bound_profile_and_store(tmp_path, monkeypatch):
    from eva import get_eva_home, mkdir_under_eva_home, scope, state
    from hermes_constants import get_hermes_home, set_hermes_home_override
    from persistence_assembly import open_persistence, profile_scope

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "default"))
    work = tmp_path / "work"
    with set_hermes_home_override(work):
        assert get_eva_home() == work
        mkdir_under_eva_home(work / "body")
        assert (work / "body").is_dir()
        with state.open_persistence(state.profile_scope()) as new, open_persistence(profile_scope()) as old:
            assert new.serves_same_store(old)
        with scope.push_state(home=str(tmp_path / "other")):
            assert get_hermes_home() == get_eva_home() == tmp_path / "other"
        assert get_hermes_home() == work
    assert get_eva_home() == tmp_path / "default"
