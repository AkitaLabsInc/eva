"""Cold reads for profile B under A's scope must complete with the configured IdP.

Use real imports in a fresh interpreter to catch a recursive fetch under B's lock.
"""
from __future__ import annotations

import os
import sys

from .stub_plane import TOKEN, StubPlane, remote_env
from .test_remote_nous_cold_boot import REPO, _run, _value

CROSS_PROFILE_READ = """
import json, os
from pathlib import Path
home = Path(os.environ["HERMES_HOME"])
from agent.runtime_scope import bind_profile_scope
from hermes_cli.config_backend import get_config_backend
with bind_profile_scope(home / "profiles" / "a", hydrate_secrets=False):
    get_config_backend()._state(home / "profiles" / "b")  # B's first read, while A is bound
from hermes_scope import current_scope
assert current_scope() is None
print("RESULT=" + json.dumps("ok"))
"""


def test_cold_read_of_another_profile_inside_a_bound_scope_completes(tmp_path):
    home = tmp_path / ".hermes"
    for name in ("a", "b"):
        (home / "profiles" / name).mkdir(parents=True)
    with StubPlane() as plane:
        env = {k: v for k, v in os.environ.items() if k in {"PATH", "LANG", "TZ", "TMPDIR", "PYTHONHASHSEED"}}
        env.update(remote_env(plane), HOME=str(tmp_path), HERMES_HOME=str(home), PYTHONPATH=str(REPO),
                   PYTHONDONTWRITEBYTECODE="1")
        assert _value(_run([sys.executable, "-c", CROSS_PROFILE_READ], env)) == "ok"
        gets = [r for r in plane.requests if r["method"] == "GET"]
        assert {r["profile"] for r in gets} >= {"b"} and {r["auth"] for r in gets} == {f"Bearer {TOKEN}"}
