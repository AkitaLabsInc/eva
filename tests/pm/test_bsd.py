"""Source-only hosts use their native tools, even under a stripped service PATH."""

import platform
import subprocess

import pytest

from pm.defaults import default_packages
from pm.lock import Lockfile
from pm.paths import lockfile_path
from pm.registry import get_package, tool_roots
from pm.store import current_target


@pytest.mark.parametrize("target", ["freebsd-x64", "freebsd-arm64", "netbsd-x64", "netbsd-arm64"])
def test_no_foreign_artifacts_selected(target):
    lock = Lockfile(lockfile_path())
    assert not default_packages(lock.names(), target=target, declined_names=frozenset())
    for name in lock.names():
        assert get_package(name).missing_reason(target) or lock.artifacts(name, target)


@pytest.mark.platforms("freebsd", "netbsd")
def test_source_toolchain_and_launcher_share_native_python(tmp_path, monkeypatch):
    from hermes_cli._launchers import resolve_store_python
    from pm._uv import _toolchain

    monkeypatch.setenv("PATH", "/bin:/usr/bin")
    assert current_target().split("-")[0] == platform.system().lower()
    assert not tool_roots(Lockfile(lockfile_path()).names())
    tools = _toolchain(realize=False)
    assert tools is not None
    uv, python = tools
    assert resolve_store_python(tmp_path, publication=True) == python
    subprocess.run([uv, "--version"], check=True)
    subprocess.run([python, "-I", "-c", "import sqlite3, ssl, sys; assert sys.version_info[:2] == (3, 14)"],
                   check=True)
