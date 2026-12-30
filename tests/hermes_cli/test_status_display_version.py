"""``/api/status`` and ``/api/system/stats`` advertise the running identity, not only the base version.

A source checkout has no release tag, so ``base_version`` is ``unknown`` by design
(``hermes_cli.version_info``); the identity a client shows is ``display_version``
(``git.<sha>``). The dashboard read only ``version`` and rendered ``vunknown``.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from hermes_cli import web_server


@pytest.fixture
def loopback_client(monkeypatch):
    monkeypatch.setattr(web_server.app.state, "bound_host", "127.0.0.1", raising=False)
    monkeypatch.setattr(web_server.app.state, "bound_port", 8080, raising=False)
    monkeypatch.setattr(web_server.app.state, "auth_required", False, raising=False)
    client = TestClient(web_server.app, base_url="http://127.0.0.1:8080")
    client.headers[web_server._SESSION_HEADER_NAME] = web_server._SESSION_TOKEN
    return client


def test_tagless_checkout_reports_its_git_identity(loopback_client, monkeypatch):
    from hermes_cli.web_routers import status

    monkeypatch.setattr(status, "get_version_info", lambda: SimpleNamespace(
        base_version="unknown", derived_version="git.dd7a06c", display_version="git.dd7a06c"))

    body = loopback_client.get("/api/status").json()
    assert body["version"] == "unknown"
    assert body["display_version"] == "git.dd7a06c"

    stats = loopback_client.get("/api/system/stats").json()
    assert stats["hermes_version"] == "unknown"
    assert stats["hermes_display_version"] == "git.dd7a06c"
