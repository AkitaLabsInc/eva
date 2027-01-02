"""Behaviour contract for ``scripts/evaos_memory.sh`` (dry-run planning)."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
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


def test_installed_jobs_share_the_requested_profile_and_run_from_its_scripts(tmp_path: Path):
    home = tmp_path / "appliance #1"
    fake = tmp_path / "eva"
    fake.write_text('#!/bin/sh\nprintf "%s\\n" "$HERMES_HOME" >> "$LOG"\n')
    fake.chmod(0o755)
    log = tmp_path / "homes"
    env = {**os.environ, "EVA_BIN": str(fake), "LOG": str(log)}
    subprocess.run(["sh", str(SCRIPT), "--eva-home", str(home), "--dir", str(REPO_ROOT)],
                   env=env, check=True)
    assert set(log.read_text().splitlines()) == {str(home)}
    scripts = home / "scripts"
    (home / "memories").mkdir()
    with closing(sqlite3.connect(home / "memories" / "archive.db")) as con, con:
        con.execute("CREATE VIRTUAL TABLE entries USING fts5(title,body,tags,sha,created_at,last_used,uses)")
        con.execute("INSERT INTO entries VALUES ('Hotel', 'Meet in Seattle', '', 'a', 1, 0, 0)")
    (scripts / "memory_eval_set.json").write_text(json.dumps({
        "questions": [{"q": "Seattle", "expect_title": "Hotel"}]}))
    subprocess.run(["sh", str(SCRIPT), "--eva-home", str(home), "--dir", str(REPO_ROOT)],
                   env=env, check=True)
    for job in ("archive_curator.py", "memory_eval.py"):
        result = subprocess.run([sys.executable, str(scripts / job), "--json"], env={**env, "HERMES_HOME": str(home)},
                                cwd=home, text=True, capture_output=True, check=True)
        report = json.loads(result.stdout)
        assert report["notes" if job == "archive_curator.py" else "prefetch_at3"] == 1

    # When running outside Eva, a session store still requires the persistence API.
    (home / "state.db").touch()
    native_env = {**env, "EVA_HOME": str(home), "HOME": str(tmp_path), "USERPROFILE": str(tmp_path)}
    native_env.pop("HERMES_HOME", None)
    native_env.pop("PYTHONPATH", None)
    for job in ("archive_curator.py", "memory_eval.py", "memory_distill.py"):
        result = subprocess.run([sys.executable, "-S", str(scripts / job), "--json"],
                                env=native_env, cwd=home, text=True, capture_output=True, check=True, timeout=30)
        report = json.loads(result.stdout)
        if job == "memory_distill.py":
            assert Path(report["inbox"]).parent == home / "memories"
            assert report["sessions_deferred"] is True
            checkpoint = json.loads((home / "memories" / ".distill-state.json").read_text())
            assert checkpoint["resume_since"] <= report["at"] - 24 * 3600
        else:
            assert report["notes" if job == "archive_curator.py" else "prefetch_at3"] == 1
