"""Behaviour contract for ``scripts/evaos_memory.sh`` (dry-run planning)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "evaos_memory.sh"


def test_dry_run_plans_memory_tier_provisioning(tmp_path: Path):
    fake = tmp_path / "bin" / "eva"
    fake.parent.mkdir(parents=True)
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    env = {**os.environ, "EVA_BIN": str(fake), "HERMES_HOME": str(tmp_path / "home")}
    proc = subprocess.run(
        ["sh", str(SCRIPT), "--eva-home", str(tmp_path / "home"), "--dir", str(REPO_ROOT), "--dry-run"],
        capture_output=True, text=True, encoding="utf-8", env=env, check=False)
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert "archive_curator.py" in out and "memory_eval.py" in out
    assert "memory_eval_set.json" in out and "memory_distill.py" in out
    assert "config set memory.provider memory-archive" in out
    assert "cron create" in out and "Archive memory curator" in out and "Memory recall eval" in out
    assert "Memory distill" in out
    assert not (tmp_path / "home" / "scripts").exists()


def test_refuses_without_the_bundled_provider(tmp_path: Path):
    env = {**os.environ, "EVA_BIN": str(tmp_path / "missing")}
    proc = subprocess.run(
        ["sh", str(SCRIPT), "--dir", str(tmp_path), "--dry-run"],
        capture_output=True, text=True, encoding="utf-8", env=env, check=False)
    assert proc.returncode != 0
