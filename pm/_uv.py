"""Pinned tool acquisition for PM's private Python engine; never worker API."""
from __future__ import annotations

from pathlib import Path

from pm.filesystem import native
from pm.package import InstallError
from pm.registry import get_package
from pm.store import BSD_TARGETS, current_target


def _toolchain(*, realize: bool = True, explicit: bool = False) -> tuple[Path, Path] | None:
    """Resolve uv and Python from PM's store or the BSD package prefix.

    A read-only probe never installs. A sealed Windows payload builds on a verified writable
    copy of its Python: uv starts a venv's ``Scripts\\python.exe`` to query it, and that
    redirector runs outside the package, so its target must too. A redirector naming the
    packaged interpreter dies with exit 101 (#135236). Hermes itself still enters those venvs
    on the packaged interpreter (``pm.environments.venv_command``).
    """
    from pm.install import _installed_location, _lockfile, ensure, sealed
    from pm.user_facing import writable_copy

    target = current_target()
    if target in BSD_TARGETS:
        from hermes_platform.resolver.bsd import package_command, package_python

        uv = package_command("uv-3.14", "uv")
        python = package_python()
        if uv and python:
            return uv, python
        if not realize:
            return None
        remedy = ("pkg_add python314 py314-uv" if target.startswith("netbsd-")
                  else "pkg install python314 py314-sqlite3 uv")
        raise InstallError("toolchain", "native Python 3.14 and uv are required", f"run `{remedy}`")

    if realize:
        ensure("uv", explicit=explicit)

    lockfile = _lockfile()
    binaries = {}
    for name in ("uv", "python"):
        package = get_package(name)
        location = _installed_location(package, lockfile, target)
        if location is None:
            if not realize:
                return None
            raise InstallError(name, "pinned tool is unavailable", "run `hermes pm install`")
        if name == "python" and target.startswith("win32") and sealed():
            location = writable_copy(name, realize=realize, explicit=explicit,
                                     why="a writable Python is required for bundled builds")
            if location is None:
                return None
        facts, store = location
        binary = package.binary(store.entry(facts.get(name)["entry"]), target)
        if binary is None or not binary.is_file():
            if not realize:
                return None
            raise InstallError(name, "installed binary is missing", "run `hermes pm install`")
        binaries[name] = binary
    # Callers execute and compare these outside PM's own file calls: the ordinary spelling, not the store's.
    return Path(native(binaries["uv"])), Path(native(binaries["python"]))
