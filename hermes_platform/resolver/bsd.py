"""Native ports and pkgsrc executables used to bootstrap a BSD source install."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from hermes_platform.host.facts import os_family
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


@dataclass(frozen=True)
class _ServicePaths:
    directory: Path
    prefix: str
    daemon: Path


_SERVICE_PATHS = {
    "freebsd": _ServicePaths(Path("/usr/local/etc/rc.d"), "/usr/local", Path("/usr/sbin/daemon")),
    "netbsd": _ServicePaths(Path("/etc/rc.d"), "/usr/pkg", Path("/usr/pkg/sbin/daemonize")),
}


def _service_paths(family: str) -> _ServicePaths:
    paths = _SERVICE_PATHS.get(family)
    if paths is None:
        raise RuntimeError(f"Eva rc.d services are unsupported on {family}. Supported systems are FreeBSD and NetBSD.")
    return paths


def service_directory() -> Path:
    """Local rc scripts live in the ports prefix on FreeBSD and the base tree on NetBSD."""
    return _service_paths(os_family()).directory


def service_path() -> str:
    prefix = _service_paths(os_family()).prefix
    return f"/sbin:/bin:/usr/sbin:/usr/bin:{prefix}/sbin:{prefix}/bin"


def service_daemon() -> Path:
    return _service_paths(os_family()).daemon
