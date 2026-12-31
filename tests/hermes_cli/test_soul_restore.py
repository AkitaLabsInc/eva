"""Restoring a soul archive into a home (install-time import)."""
from __future__ import annotations

import io
import tarfile

import pytest

from hermes_cli import soul_archive, soul_restore
from hermes_cli.soul_archive import SoulArchiveError


def _make_archive(path, files: dict[str, bytes], root: str = "default"):
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(f"{root}/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return path


def test_restore_lays_files_into_home_and_strips_the_root(tmp_path):
    archive = _make_archive(tmp_path / "eva-host-20260101-120000-soul.tar.gz", {
        "config.yaml": b"model: x\n",
        "SOUL.md": b"# soul\n",
        "memories/MEMORY.md": b"- fact\n",
    })
    home = tmp_path / "home"
    summary = soul_restore.restore_soul(archive, home)
    assert summary.files == 3
    assert (home / "config.yaml").read_text() == "model: x\n"
    assert (home / "memories" / "MEMORY.md").read_text() == "- fact\n"
    assert "config.yaml" in summary.top and "memories" in summary.top
    assert not (home / "default").exists()


def test_sealed_archive_opens_with_passphrase(tmp_path):
    plain = _make_archive(tmp_path / "plain.tar.gz", {"SOUL.md": b"# s\n"})
    sealed = soul_archive.seal(plain, tmp_path / "eva-h-20260101-120000-soul.tar.gz", "pw")
    home = tmp_path / "home"
    summary = soul_restore.restore_soul(sealed, home, passphrase="pw")
    assert summary.files == 1 and (home / "SOUL.md").read_text() == "# s\n"
    with pytest.raises(SoulArchiveError):
        soul_restore.restore_soul(sealed, tmp_path / "other", passphrase="wrong")


def test_unsafe_member_is_refused(tmp_path):
    archive = tmp_path / "evil.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo("../outside.txt")
        info.size = 3
        tar.addfile(info, io.BytesIO(b"bad"))
    with pytest.raises(SoulArchiveError):
        soul_restore.restore_soul(archive, tmp_path / "home")
    assert not (tmp_path / "outside.txt").exists()


def test_missing_archive_is_a_clear_error(tmp_path):
    with pytest.raises(SoulArchiveError):
        soul_restore.restore_soul(tmp_path / "nope.tar.gz", tmp_path / "home")


def test_offer_restores_when_the_user_says_yes(tmp_path, monkeypatch):
    from hermes_cli import setup as setup_mod

    archive = _make_archive(tmp_path / "eva-box-20260101-120000-soul.tar.gz", {"SOUL.md": b"# s\n"})
    monkeypatch.setattr(setup_mod, "is_noninteractive", lambda: False)
    monkeypatch.setattr(setup_mod, "prompt_yes_no", lambda *a, **k: True)
    monkeypatch.setattr(soul_restore, "find_soul_archives", lambda: [archive])
    home = tmp_path / "home"
    label = soul_restore.offer_soul_restore(home)
    assert "eva-box-20260101-120000-soul.tar.gz" in label
    assert (home / "SOUL.md").read_text() == "# s\n"


def test_offer_skips_when_declined(tmp_path, monkeypatch):
    from hermes_cli import setup as setup_mod

    archive = _make_archive(tmp_path / "eva-box-20260101-120000-soul.tar.gz", {"SOUL.md": b"# s\n"})
    monkeypatch.setattr(setup_mod, "is_noninteractive", lambda: False)
    monkeypatch.setattr(setup_mod, "prompt_yes_no", lambda *a, **k: False)
    monkeypatch.setattr(soul_restore, "find_soul_archives", lambda: [archive])
    home = tmp_path / "home"
    assert soul_restore.offer_soul_restore(home) == ""
    assert not (home / "SOUL.md").exists()


def test_find_soul_archives_matches_the_naming_convention(tmp_path):
    good = tmp_path / "eva-box-20260101-120000-soul.tar.gz"
    good.write_bytes(b"x")
    (tmp_path / "eva-box-20260101-120000-soul.tgz").write_bytes(b"x")
    (tmp_path / "other.tar.gz").write_bytes(b"x")
    found = soul_restore.find_soul_archives([tmp_path])
    names = {p.name for p in found}
    assert "eva-box-20260101-120000-soul.tar.gz" in names
    assert "eva-box-20260101-120000-soul.tgz" in names
    assert "other.tar.gz" not in names
