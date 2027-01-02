"""Real connector storage requests against local, deterministic HTTPX responses."""
from __future__ import annotations

import hashlib
import threading
import time

import httpx
import pytest

from tools.connectors.gateway import wire
from tools.connectors.gateway.client import ConnectorClient
from tools.connectors.gateway.downloads import Destination, pull
from tools.connectors.gateway.errors import ToolGatewayError
from tools.connectors.gateway.file_paths import Location
from tools.connectors.gateway.file_storage import run_storage_batch

_URL = "https://files.example.test/data?grant=one"
_BODY = b"12345678" * 32768 + b"end"
_ETAG = '"revision-1"'


def _file(name, url=_URL, data=_BODY):
    return wire.DeliveredFile(
        path=name, name=name, url=url, mimetype="application/octet-stream",
        size=len(data), sha256=hashlib.sha256(data).hexdigest(),
    )


def _pull(folder, files, handler, mode="directory"):
    client = ConnectorClient(storage_factory=lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    return pull(client, files, Destination(Location(str(folder), folder), mode))


def test_repeated_verified_links_share_one_get_with_independent_files_and_batch_lifetime(tmp_path):
    calls = []

    def serve(request):
        calls.append(str(request.url))
        return httpx.Response(200, content=_BODY)

    other = _URL.replace("one", "two")
    files = [_file("one"), _file("sub/two"), _file("three", other)]
    for name in ("first", "second"):
        folder = tmp_path / name
        receipt = _pull(folder, files, serve)
        assert (receipt["files"], receipt["bytes"]) == (3, 3 * len(_BODY))
        (folder / "one").write_bytes(b"edited")
        assert (folder / "sub/two").read_bytes() == _BODY
        assert (folder / "three").read_bytes() == _BODY
    assert sorted(calls) == sorted([_URL, other] * 2)


def test_same_url_with_conflicting_checksums_cannot_publish_a_reused_copy(tmp_path):
    files = [_file("one"), _file("two", data=_BODY[:-3] + b"bad")]
    with pytest.raises(ToolGatewayError) as error:
        _pull(tmp_path / "out", files, lambda _: httpx.Response(200, content=_BODY))
    assert error.value.code == "FILE_CHECKSUM_MISMATCH"
    assert not (tmp_path / "out").exists() and not list(tmp_path.glob(".partial-*"))


def test_missing_digest_keeps_independent_attachment_requests(tmp_path):
    calls = []

    def serve(request):
        calls.append(request.method)
        return httpx.Response(200, content=_BODY)

    files = [_file(name).model_copy(update={"sha256": None}) for name in ("a", "b")]
    _pull(tmp_path, files, serve, mode="file")
    assert calls == ["GET", "GET"]


def test_duplicates_count_toward_logical_budget_and_failure_never_publishes(tmp_path, monkeypatch):
    monkeypatch.setattr(wire, "TREE_MAX_BYTES", len(_BODY) + 1)
    folder = tmp_path / "out"
    with pytest.raises(ToolGatewayError) as error:
        _pull(folder, [_file("a"), _file("b")], lambda _: httpx.Response(200, content=_BODY))
    assert error.value.code == "TOO_LARGE"
    assert not folder.exists() and not list(tmp_path.glob(".partial-*"))


class _Dropped(httpx.SyncByteStream):
    def __iter__(self):
        yield _BODY[:131072]
        raise httpx.ReadError("connection lost")


def _interrupted(etag=_ETAG):
    return httpx.Response(200, stream=_Dropped(), headers={
        "Accept-Ranges": "bytes", "Content-Length": str(len(_BODY)), "ETag": etag,
    })


def _tail(data=_BODY, etag=_ETAG, start=131072):
    return httpx.Response(206, content=data[131072:], headers={
        "ETag": etag, "Content-Range": f"bytes {start}-{len(data)-1}/{len(data)}",
    })


def test_interrupted_download_continues_from_the_saved_prefix_and_verifies_whole_file(tmp_path, monkeypatch):
    calls = []

    def serve(request):
        calls.append((request.headers.get("Range"), request.headers.get("If-Range")))
        return _interrupted() if len(calls) == 1 else _tail()

    monkeypatch.setattr(wire, "TREE_MAX_BYTES", len(_BODY))
    folder = tmp_path / "complete"
    receipt = _pull(folder, [_file("a")], serve)
    assert calls == [(None, None), ("bytes=131072-", _ETAG)]
    assert receipt["bytes"] == len(_BODY)
    assert (folder / "a").read_bytes() == _BODY


@pytest.mark.parametrize("reply", [
    lambda: _tail(etag='"changed"'),
    lambda: _tail(start=16),
    lambda: _tail(data=_BODY[:-3] + b"bad"),
    lambda: httpx.Response(200, content=_BODY[131072:]),
    lambda: httpx.Response(403),
    lambda: httpx.Response(206, stream=_Dropped(), headers={
        "ETag": _ETAG, "Content-Range": f"bytes 131072-{len(_BODY)-1}/{len(_BODY)}",
    }),
])
def test_resume_rejects_changed_or_invalid_replies_and_does_not_loop(tmp_path, reply):
    calls = []

    def serve(request):
        calls.append(request.method)
        return _interrupted() if len(calls) == 1 else reply()

    with pytest.raises(ToolGatewayError):
        _pull(tmp_path / "out", [_file("a")], serve)
    assert calls == ["GET", "GET"]
    assert not (tmp_path / "out").exists() and not list(tmp_path.glob(".partial-*"))


@pytest.mark.parametrize("etag,hashed", [('W/"weak"', True), ("", True), (_ETAG, False)])
def test_unverifiable_downloads_are_not_retried(tmp_path, etag, hashed):
    calls = []

    def serve(request):
        calls.append(request.method)
        return _interrupted(etag)

    item = _file("a")
    if not hashed:
        item = item.model_copy(update={"sha256": None})
    with pytest.raises(ToolGatewayError) as failure:
        _pull(tmp_path, [item], serve, mode="file")
    assert failure.value.code == "TRANSPORT_ERROR" and calls == ["GET"]
    assert not (tmp_path / "a").exists() and not list(tmp_path.glob(".partial-*"))


def test_cancel_after_writing_prefix_never_sends_recovery_get():
    calls = []
    cancel = threading.Event()

    def serve(request):
        calls.append(request.method)
        return _interrupted()

    saved = bytearray()

    def save(chunk):
        saved.extend(chunk)
        if len(saved) == 131072:
            cancel.set()

    client = ConnectorClient(storage_factory=lambda: httpx.Client(transport=httpx.MockTransport(serve)))
    with pytest.raises(ToolGatewayError, match="cancelled"):
        client.get_file(_URL, save, max_bytes=len(_BODY), deadline=time.monotonic() + 30,
                        verified_size=len(_BODY), cancel=cancel)
    assert calls == ["GET"] and saved == _BODY[:131072]


def test_failed_batch_stops_pulling_work_and_preserves_the_first_error():
    taken = []
    ready = threading.Barrier(8, timeout=10)

    class Jobs(list):
        def __iter__(self):
            for job in super().__iter__():
                taken.append(job)
                yield job

    def send(job, cancel):
        ready.wait()
        if job == 0:
            raise ToolGatewayError("Storage unavailable", code="TRANSPORT_ERROR")
        assert cancel.wait(10)
        raise ToolGatewayError("Cancelled", code="DOWNLOAD_FAILED")

    with pytest.raises(ToolGatewayError, match="Storage unavailable"):
        run_storage_batch(Jobs(range(5000)), send, name="connector-test")
    assert taken == list(range(8))
