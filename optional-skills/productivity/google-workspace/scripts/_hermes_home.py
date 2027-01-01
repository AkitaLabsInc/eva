"""Resolve the active Eva profile even when this skill runs under a standalone Python.

The original module and function names also work on older installations.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from hermes_constants import display_hermes_home
    from hermes_constants import get_hermes_home
except (ModuleNotFoundError, ImportError):

    def get_hermes_home() -> Path:
        """Follow the same explicit overrides and platform defaults as Eva."""
        value = os.environ.get("HERMES_HOME", "").strip() or os.environ.get("EVA_HOME", "").strip()
        if value:
            return Path(os.path.expanduser(os.path.expandvars(value)))
        suffix = os.environ.get("HERMES_DATA_DIR_SUFFIX", "")
        if os.name == "nt":
            local = os.environ.get("LOCALAPPDATA", "").strip()
            base = Path(local) if local else Path.home() / "AppData" / "Local"
            prefix = ""
        else:
            base, prefix = Path.home(), "."
        current = base / (prefix + "eva" + suffix)
        legacy = base / (prefix + "hermes" + suffix)
        return legacy if not current.is_dir() and legacy.is_dir() else current

    def display_hermes_home() -> str:
        """Return a user-friendly ``~/``-shortened display string.

        Mirrors ``hermes_constants.display_hermes_home()``."""
        home = get_hermes_home()
        try:
            return "~/" + home.relative_to(Path.home()).as_posix()
        except ValueError:
            return str(home)
