"""Contracts for the FreeBSD and NetBSD rc.d resolver."""
import pytest

from hermes_platform.host.facts import os_family
from hermes_platform.resolver import bsd


@pytest.mark.platforms("linux", "macos", "windows")
@pytest.mark.parametrize("resolve", [bsd.service_directory, bsd.service_path, bsd.service_daemon])
def test_rcd_lookup_explains_an_unsupported_host(resolve):
    with pytest.raises(RuntimeError, match="unsupported") as error:
        resolve()
    assert os_family() in str(error.value)


@pytest.mark.parametrize("family", ["openbsd", "openbsd7", "dragonfly"])
def test_unsupported_bsd_has_no_fallback_service_layout(family):
    with pytest.raises(RuntimeError, match=f"unsupported on {family}") as error:
        bsd._service_paths(family)
    assert "FreeBSD" in str(error.value) and "NetBSD" in str(error.value)
