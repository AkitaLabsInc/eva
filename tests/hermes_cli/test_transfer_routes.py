"""``/api/ops/transfer/*``: a backup copied in JSON or binary chunks, then restored.

The real routes on a FastAPI app; only the spawned ``hermes import`` is recorded, not run.
"""

import base64
import hashlib
import io
import zipfile
from types import SimpleNamespace

import pytest


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from hermes_cli.web_routers import import_ops
    from hermes_cli.web_routers import transfer

    home = tmp_path / "hermes"
    home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))
    spawned: list[list[str]] = []
    monkeypatch.setattr(import_ops, "_spawn_hermes_action",
                        lambda argv, name, **kw: spawned.append(argv) or SimpleNamespace(pid=1))
    app = FastAPI()
    app.include_router(transfer.router)
    return TestClient(app), spawned


def _zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("config.yaml", "display:\n  skin: ares\n")
    return buf.getvalue()


def _send(http, upload_id, offset, data: bytes):
    return http.post("/api/ops/transfer/chunk",
                     json={"upload_id": upload_id, "offset": offset, "data": base64.b64encode(data).decode()})


def test_chunks_assemble_the_archive_and_restore_keeps_the_host(client):
    http, spawned = client
    archive = _zip()
    first = _send(http, None, 0, archive[:10]).json()
    assert _send(http, first["upload_id"], 10, archive[10:]).json()["received"] == len(archive)
    # A retried chunk rewrites from its own offset; a gap names what the upload holds.
    assert _send(http, first["upload_id"], 10, archive[10:]).json()["received"] == len(archive)
    gap = _send(http, first["upload_id"], len(archive) + 5, b"x")
    assert gap.status_code == 409 and gap.json()["detail"]["received"] == len(archive)

    started = http.post("/api/ops/transfer/restore", json={"upload_id": first["upload_id"], "size": len(archive)})

    assert started.status_code == 200 and started.json()["name"] == "import"
    assert spawned[0][-4:] == ["--force", "--keep-host", "--messaging-off", "--routines-paused"]


def test_a_body_past_one_chunk_is_refused_before_it_is_read(client):
    http, _ = client
    from hermes_cli.web_routers.transfer import _BODY_MAX
    response = http.post("/api/ops/transfer/chunk", content=b"x" * (_BODY_MAX + 1),
                         headers={"content-type": "application/json"})
    assert response.status_code == 413


def test_starting_an_upload_reclaims_abandoned_ones(client):
    """A canceled or failed transfer never reaches restore; the next upload drops its leftovers."""
    import os
    import time

    from hermes_cli.web_routers.transfer import _backups
    http, _ = client
    backups = _backups(None)
    backups.mkdir(parents=True, exist_ok=True)
    stale, live = backups / f"transfer-upload-{'a' * 24}.zip", backups / f"transfer-upload-{'b' * 24}.zip"
    stale.write_bytes(b"partial")
    live.write_bytes(b"in progress")
    two_hours_ago = time.time() - 7200
    os.utime(stale, (two_hours_ago, two_hours_ago))

    assert _send(http, None, 0, b"PK").status_code == 200

    assert not stale.exists() and live.exists()


def test_a_late_duplicate_chunk_never_cuts_off_the_chunks_after_it(client):
    """A dropped request can land after its retry and the next chunk: it must not truncate them."""
    http, _ = client
    archive = _zip()
    first = _send(http, None, 0, archive[:10]).json()
    assert _send(http, first["upload_id"], 10, archive[10:20]).json()["received"] == 20
    assert _send(http, first["upload_id"], 20, archive[20:]).json()["received"] == len(archive)

    late = _send(http, first["upload_id"], 10, archive[10:20])
    differing = _send(http, first["upload_id"], 10, b"x" * 10)

    assert late.status_code == 200 and late.json()["received"] == len(archive)
    assert differing.status_code == 409
    restored = http.post("/api/ops/transfer/restore", json={"upload_id": first["upload_id"], "size": len(archive)})
    assert restored.status_code == 200


def test_backup_read_negotiates_only_verified_binary_and_keeps_json_compatible(client):
    from hermes_cli.web_routers.transfer import _backups

    http, _ = client
    archive = _backups(None) / "source.zip"
    archive.parent.mkdir(parents=True, exist_ok=True)
    blob = _zip()
    archive.write_bytes(blob)
    url = "/api/ops/backup/chunk"
    headers = {"X-Eva-Accept-Binary": "1"}
    params = {"archive": str(archive), "offset": 7, "length": 17}
    plain = http.get(url, params=params, headers=headers).json()
    assert base64.b64decode(plain["data"]) == blob[7:24]
    params["verify"] = 1
    verified = http.get(url, params=params).json()
    response = http.get(url, params=params, headers=headers)
    assert response.headers["content-type"] == "application/octet-stream"
    assert response.headers["cache-control"] == "no-store"
    assert response.content == blob[7:24] == base64.b64decode(verified["data"])
    assert response.headers["x-eva-revision"] == verified["revision"]
    assert response.headers["x-eva-sha256"] == hashlib.sha256(response.content).hexdigest()
    assert response.headers["x-eva-offset"] == "7"
    assert response.headers["x-eva-size"] == str(len(blob))
    assert http.get(url, params={**params, "length": 0}, headers=headers).status_code == 400


def test_verified_chunks_can_switch_to_binary_and_refuse_corruption(client):
    from hermes_cli.web_routers.transfer import _backups

    http, _ = client
    archive = _backups(None) / "source.zip"
    archive.parent.mkdir(parents=True, exist_ok=True)
    blob = _zip()
    archive.write_bytes(blob)

    def read(offset):
        return http.get("/api/ops/backup/chunk", params={
            "archive": str(archive), "offset": offset, "length": 10 if offset == 0 else len(blob), "verify": 1,
        }).json()

    first, tail = read(0), read(10)
    assert first["revision"] == tail["revision"]
    assert tail["sha256"] == hashlib.sha256(blob[10:]).hexdigest()
    start = http.post("/api/ops/transfer/chunk", json={
        "data": first["data"], "offset": 0, "sha256": first["sha256"],
    }).json()
    assert start["binary"] is True
    headers = {"content-type": "application/octet-stream", "x-eva-upload-id": start["upload_id"],
               "x-eva-offset": "10", "x-eva-sha256": tail["sha256"]}
    url = "/api/ops/transfer/chunk"
    assert http.post(url, content=b"broken", headers=headers).status_code == 409
    for _ in range(2):
        assert http.post(url, content=blob[10:], headers=headers).json()["received"] == len(blob)
    assert http.post("/api/ops/transfer/restore",
                     json={"size": len(blob), "upload_id": start["upload_id"]}).status_code == 200
    archive.write_bytes(blob + b"!")
    assert read(0)["revision"] != first["revision"]


def test_unverified_binary_cannot_start_an_upload(client):
    http, _ = client
    response = http.post("/api/ops/transfer/chunk", content=b"bad",
                         headers={"content-type": "application/octet-stream", "x-eva-offset": "0"})
    assert response.status_code == 400


def test_negotiated_compression_is_bounded_and_checked_after_decoding(client):
    from hermes_cli.web_routers.transfer import CHUNK_MAX

    zstd = pytest.importorskip("compression.zstd")
    http, _ = client
    url = "/api/ops/transfer/chunk"
    start = http.post(url, json={"offset": 0, "data": "YQ==", "sha256": hashlib.sha256(b"a").hexdigest()}).json()
    assert start["zstd"] is True
    data = b"eva" * 40000
    headers = {"content-type": "application/octet-stream", "x-eva-upload-id": start["upload_id"],
               "x-eva-offset": "1", "x-eva-sha256": hashlib.sha256(data).hexdigest(), "x-eva-compression": "zstd"}
    encoded = zstd.compress(data)
    for malformed in (encoded[:-1], encoded + encoded, b"bad frame"):
        assert http.post(url, content=malformed, headers=headers).status_code == 400
    assert http.post(url, content=zstd.compress(bytes(CHUNK_MAX + 1)), headers=headers).status_code == 413
    assert http.post(url, content=encoded, headers=headers).json()["received"] == len(data) + 1
