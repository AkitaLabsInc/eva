"""Eva's Python entry point and shared runtime imports.

Use ``from eva import get_eva_home, scope, yaml`` in application code. Older launchers
can import the original modules first. Both spellings use the same module objects,
including profile context, locks and logging handlers.

Keep optional dependencies and storage off the bootstrap path. In particular, a
caller resolving its home during an update might have only the standard library.
"""

# The CLI repairs interrupted updates before any other checkout module can be imported.
if __name__ == "__main__":
    from hermes_cli.main import main

    raise SystemExit(main())

from importlib import import_module
from types import ModuleType
from typing import TYPE_CHECKING

from hermes_constants import (
    display_hermes_home as display_eva_home,
    get_default_hermes_root as get_default_eva_root,
    get_hermes_home as get_eva_home,
    get_process_hermes_home as get_process_eva_home,
    hermes_home_key as eva_home_key,
    mkdir_under_hermes_home as mkdir_under_eva_home,
)

if TYPE_CHECKING:
    import hermes_bootstrap as bootstrap
    import hermes_constants as constants
    import hermes_constants_scratch as constants_scratch
    import hermes_constants_scratch_detach as constants_scratch_detach
    import hermes_constants_scratch_stuck as constants_scratch_stuck
    import hermes_dir_acl as dir_acl
    import hermes_logging as logging
    import hermes_scope as scope
    import hermes_startup_watchdog as startup_watchdog
    import hermes_state_common as state_common
    import hermes_state_loop_guard as state_loop_guard
    import hermes_time as time
    import hermes_yaml as yaml
    import persistence_assembly as state

_MODULES = {
    "bootstrap": "hermes_bootstrap",
    "constants": "hermes_constants",
    "constants_scratch": "hermes_constants_scratch",
    "constants_scratch_detach": "hermes_constants_scratch_detach",
    "constants_scratch_stuck": "hermes_constants_scratch_stuck",
    "dir_acl": "hermes_dir_acl",
    "logging": "hermes_logging",
    "scope": "hermes_scope",
    "startup_watchdog": "hermes_startup_watchdog",
    # SessionDB and its registry are retiring plugin interfaces. Use the shared store directly.
    "state": "persistence_assembly",
    "state_common": "hermes_state_common",
    "state_loop_guard": "hermes_state_loop_guard",
    "time": "hermes_time",
    "yaml": "hermes_yaml",
}

__all__ = [
    "display_eva_home",
    "eva_home_key",
    "get_default_eva_root",
    "get_eva_home",
    "get_process_eva_home",
    "mkdir_under_eva_home",
] + list(_MODULES)


def __getattr__(name: str) -> ModuleType:
    target = _MODULES.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    return import_module(target)


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
