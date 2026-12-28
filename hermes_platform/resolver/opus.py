"""Resolve the host's optional Opus runtime without installing anything."""

import ctypes
import ctypes.util
import functools

from hermes_platform.host.facts import is_bsd


@functools.lru_cache(maxsize=1)
def load_opus() -> ctypes.CDLL | None:
    # FreeBSD ports and NetBSD pkgsrc need not live on the default loader path.
    names = [ctypes.util.find_library("opus")]
    if is_bsd():
        for directory in ("/usr/local/lib", "/usr/pkg/lib"):
            names.extend((f"{directory}/libopus.so.0", f"{directory}/libopus.so"))
    for name in names:
        if name:
            try:
                return ctypes.CDLL(name)
            except OSError:
                continue
    return None
