"""Sealed .eva archives: round trip, wrong passphrase, stdin passphrase."""
from __future__ import annotations

import shutil
from io import StringIO

import pytest

from hermes_cli import soul_archive

pytestmark = pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl not installed")


def test_seal_and_open_round_trip(tmp_path):
    payload = tmp_path / "profile.tar.gz"
    payload.write_bytes(b"not really a tarball, but enough bytes to seal " * 20)
    sealed = soul_archive.seal(payload, tmp_path / "eva.eva", "correct horse battery staple")
    assert sealed.read_bytes().startswith(soul_archive.SEALED_MAGIC)
    assert soul_archive.is_sealed(sealed)
    out = soul_archive.open_sealed(sealed, tmp_path / "opened.tar.gz", "correct horse battery staple")
    assert out.read_bytes() == payload.read_bytes()


def test_wrong_passphrase_is_a_clear_error(tmp_path):
    payload = tmp_path / "profile.tar.gz"
    payload.write_bytes(b"secret payload " * 100)
    sealed = soul_archive.seal(payload, tmp_path / "eva.eva", "right")
    with pytest.raises(soul_archive.SoulArchiveError):
        soul_archive.open_sealed(sealed, tmp_path / "out.tar.gz", "wrong")


def test_plain_tar_gz_is_not_sealed(tmp_path):
    plain = tmp_path / "plain.tar.gz"
    plain.write_bytes(b"\x1f\x8b\x08\x00rest")
    assert not soul_archive.is_sealed(plain)
    assert soul_archive.wants_sealed("/tmp/x.EVA") and not soul_archive.wants_sealed("x.tar.gz")


def test_passphrase_stdin_reads_one_line(monkeypatch):
    monkeypatch.setattr("sys.stdin", StringIO("my passphrase\nmore\n"))
    assert soul_archive.prompt_passphrase(stdin=True) == "my passphrase"


def test_passphrase_stdin_refuses_blank(monkeypatch):
    monkeypatch.setattr("sys.stdin", StringIO("\n"))
    with pytest.raises(soul_archive.SoulArchiveError):
        soul_archive.prompt_passphrase(stdin=True)
