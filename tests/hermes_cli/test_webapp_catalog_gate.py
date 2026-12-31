"""The Webapp's market catalog snapshots answer without a session.

Desktop fetches ``/catalog/plugins.json`` and ``/catalog/skills.json`` with
``credentials: 'omit'`` because they are build-emitted static assets. Behind the
sign-in gate a redirect to ``/login`` answers the fetch with HTML, so the market
shows "Could not load the catalog".
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hermes_cli import web_server
from hermes_cli.dashboard_auth import clear_providers, register_provider
from tests.hermes_cli.conftest_dashboard_auth import StubAuthProvider

CATALOGS = {
    "/catalog/plugins.json": b'[{"id":"demo-plugin"}]',
    "/catalog/skills.json": b'[{"id":"demo-skill"}]',
}


@pytest.fixture
def gated_webapp(monkeypatch, tmp_path):
    """The gateway's Webapp behind the sign-in gate, serving a dist with catalog snapshots."""
    dist = tmp_path / "dist-webapp"
    catalog_dir = dist / "catalog"
    catalog_dir.mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Eva</title>", encoding="utf-8")
    for path, payload in CATALOGS.items():
        (catalog_dir / path.rsplit("/", 1)[1]).write_bytes(payload)
    clear_providers()
    register_provider(StubAuthProvider())
    for key, value in (("bound_host", "0.0.0.0"), ("bound_port", 9119), ("auth_required", True),
                       ("trusted_public_hosts", frozenset()), ("ui_surface", "webapp"),
                       ("listener_public_url", ""), ("web_dist", dist)):
        monkeypatch.setattr(web_server.app.state, key, value, raising=False)
    yield TestClient(web_server.app, base_url="http://127.0.0.1:9119")
    clear_providers()


@pytest.mark.parametrize("prefix", [None, "/hermes"])
@pytest.mark.parametrize("path", sorted(CATALOGS))
def test_catalog_snapshot_answers_without_a_session(gated_webapp, path, prefix):
    headers = {"X-Forwarded-Prefix": prefix} if prefix else {}

    response = gated_webapp.get(path, headers=headers, follow_redirects=False)

    assert response.status_code == 200, response.headers.get("location")
    assert response.content == CATALOGS[path]
    assert response.headers["content-type"].split(";")[0] == "application/json"


@pytest.mark.parametrize("path", ["/catalog", "/catalogx/plugins.json", "/catalog-other/skills.json"])
def test_paths_outside_the_catalog_mount_still_require_sign_in(gated_webapp, path):
    response = gated_webapp.get(path, follow_redirects=False)

    assert response.status_code == 302
    assert "/login" in response.headers["location"]


def test_missing_catalog_snapshot_is_a_404_not_the_page(gated_webapp):
    (web_server.app.state.web_dist / "catalog" / "plugins.json").unlink()

    response = gated_webapp.get("/catalog/plugins.json", follow_redirects=False)

    assert response.status_code == 404
    assert "html" not in response.headers.get("content-type", "")


def test_catalog_snapshot_linked_outside_the_dist_is_a_404(gated_webapp, tmp_path):
    dist = web_server.app.state.web_dist
    outside = tmp_path / "outside.json"
    outside.write_bytes(b'[{"private":"outside-dist"}]')
    catalog = dist / "catalog" / "plugins.json"
    catalog.unlink()
    catalog.symlink_to(outside)

    response = gated_webapp.get("/catalog/plugins.json", follow_redirects=False)

    assert response.status_code == 404
    assert b"outside-dist" not in response.content
    assert "html" not in response.headers.get("content-type", "")
