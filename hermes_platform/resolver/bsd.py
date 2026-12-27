"""Native ports and pkgsrc executables used to bootstrap a BSD source install."""

from __future__ import annotations

from pathlib import Path

from hermes_platform.resolver.core import LookupContext, locate_command
from hermes_platform.resolver.known_dirs import bsd_package_dirs


def package_command(*names: str) -> Path | None:
    """Only search the OS package prefix. A launcher must never persist an activated venv's Python."""
    dirs = bsd_package_dirs()
    for name in names:
        result = locate_command(name, LookupContext(path=""), known_dirs=dirs)
        if result.found:
            return Path(result.command[0])
    return None


def package_python() -> Path | None:
    return package_command("python3.14")
