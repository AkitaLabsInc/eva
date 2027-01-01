"""Behaviour contract for ``scripts/evaos_usb.sh``.

The script writes the NetBSD install image to a USB stick: it resolves the image (download or
``--image``), refuses a mounted target, and only touches the device with ``--yes``. Without
``--yes`` it prints the plan. These tests drive it with paths in ``tmp_path``.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest

from tests.scripts.test_evaos_install import stubs

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "evaos_usb.sh"


def run(*args: str, env: dict | None = None):
    return subprocess.run(
        ["sh", str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, **(env or {})}, check=False,
    )


def test_plan_prints_the_dd_command_and_leaves_the_device_alone(tmp_path: Path):
    device = tmp_path / "stick.bin"
    device.write_bytes(b"unchanged")
    image = tmp_path / "NetBSD-11.1-amd64-install.img.gz"
    image.write_bytes(b"x")
    proc = run("--device", str(device), "--image", str(image))
    assert proc.returncode == 0, proc.stderr
    assert f"gunzip -c {image} | dd of={device} bs=4194304" in proc.stdout
    assert device.read_bytes() == b"unchanged"


def test_plan_names_the_download_when_no_image_is_given(tmp_path: Path):
    device = tmp_path / "stick.bin"
    device.write_bytes(b"")
    proc = run("--device", str(device), env={"XDG_CACHE_HOME": str(tmp_path / "cache")})
    assert proc.returncode == 0, proc.stderr
    assert "https://cdn.netbsd.org/pub/NetBSD/NetBSD-11.1/images/NetBSD-11.1-amd64-install.img.gz" in proc.stdout
    assert f"dd of={device} bs=4194304" in proc.stdout


def test_yes_refuses_a_regular_file_as_device(tmp_path: Path):
    device = tmp_path / "not_a_disk"
    device.write_bytes(b"")
    image = tmp_path / "img"
    image.write_bytes(b"x")
    proc = run("--device", str(device), "--image", str(image), "--yes")
    assert proc.returncode == 2
    assert "not a block device" in proc.stderr
    assert device.read_bytes() == b""


def test_missing_device_or_image_is_refused(tmp_path: Path):
    assert run().returncode == 2
    proc = run("--device", str(tmp_path / "nope"))
    assert proc.returncode == 2 and "no such device" in proc.stderr
    device = tmp_path / "stick"
    device.write_bytes(b"")
    proc = run("--device", str(device), "--image", str(tmp_path / "nope.img"))
    assert proc.returncode == 2 and "no such image" in proc.stderr


def test_help_lists_the_device_option():
    proc = run("--help")
    assert proc.returncode == 0
    assert "--device PATH" in proc.stdout


def test_image_preview_and_existing_output_are_non_destructive(tmp_path: Path):
    dest = tmp_path / "installer.img"
    proc = run("--output", str(dest))
    assert proc.returncode == 0 and "Plan only" in proc.stdout
    assert not dest.exists()
    dest.write_bytes(b"keep")
    assert run("--output", str(dest), "--yes").returncode == 2
    assert run("--output", str(dest), "--device", str(dest), "--yes").returncode == 2
    assert dest.read_bytes() == b"keep"


def test_cached_image_and_partial_download_must_pass_exact_release_checksum(tmp_path: Path):
    name = "NetBSD-11.1-amd64-install.img.gz"
    cached = tmp_path / "evaos" / name
    cached.parent.mkdir()
    data = gzip.compress(b"wrong file")
    cached.write_bytes(data)
    actual = hashlib.sha512(data).hexdigest()
    manifest = tmp_path / "release"
    manifest.write_text(f"SHA512 ({name}.torrent) = {actual}\nSHA512 ({name}) = {'0' * 128}\n")
    fetch = tmp_path / "curl"
    fetch.write_text("""#!/bin/sh
while [ "$1" != "-o" ]; do shift; done
case "$3" in
    */SHA512) cp "$MANIFEST" "$2" ;;
    *) echo partial > "$2"; exit 1 ;;
esac
""")
    fetch.chmod(0o755)
    env = {"PATH": f"{tmp_path}:{os.environ['PATH']}", "XDG_CACHE_HOME": str(tmp_path),
           "MANIFEST": str(manifest)}
    dest = tmp_path / "output.img"
    proc = run("--output", str(dest), "--yes", env=env)
    assert proc.returncode == 2 and "SHA512 mismatch" in proc.stderr
    assert not dest.exists()
    cached.unlink(missing_ok=True)
    proc = run("--output", str(dest), "--yes", env=env)
    assert proc.returncode == 2 and "could not download" in proc.stderr
    assert not cached.exists() and not dest.exists()


def test_local_image_errors_leave_no_output(tmp_path: Path):
    src = tmp_path / "broken.img.gz"
    src.write_bytes(gzip.compress(b"short")[:-5])
    dest = tmp_path / "prepared.img"
    args = ("--image", str(src), "--output", str(dest), "--yes")
    bad = run(*args, "--sha512", "0" * 128)
    assert bad.returncode == 2 and "SHA512 mismatch" in bad.stderr
    assert run(*args).returncode != 0
    assert not dest.exists()


def ui_bundle(path: Path, *, portable: bool = True) -> None:
    with tarfile.open(path, "w:gz") as archive:
        for folder, product in (("ui-tui/dist", "tui"), ("hermes_cli/web_dist", "web"),
                                ("apps/desktop/dist-webapp", "webapp")):
            data = json.dumps({"product": product, "portable": portable}).encode()
            item = tarfile.TarInfo(f"{folder}/hermes-build.json")
            item.size = len(data)
            archive.addfile(item, io.BytesIO(data))


@pytest.mark.platforms("linux")
def test_reject_nonportable_bundle_before_publishing(tmp_path: Path):
    archive = tmp_path / "ui.tgz"
    ui_bundle(archive, portable=False)
    src = tmp_path / "source.img"
    src.write_bytes(b"unused")
    dest = tmp_path / "output.img"
    proc = run("--output", str(dest), "--image", str(src), "--ui-bundle", str(archive), "--yes")
    assert proc.returncode == 2 and "portable tui" in proc.stderr
    assert not dest.exists()


@pytest.mark.platforms("linux")
@pytest.mark.skipif(not all(shutil.which(name) for name in ("sfdisk", "mformat", "mcopy", "mmd")),
                    reason="image integration needs util-linux and mtools")
@pytest.mark.parametrize("with_ui", [False, True])
def test_build_installer_preserves_bootloader_partition_table_and_root(tmp_path: Path, with_ui: bool):
    src = tmp_path / "stock image.img"
    with src.open("wb") as f:
        f.truncate(12 * 1024 * 1024)
    subprocess.run(["sfdisk", str(src)], text=True, check=True, capture_output=True, input=(
        "label: gpt\nstart=2048, size=16384, type=uefi\n"
        "start=18432, size=4096, type=49f48d5a-b10e-11dc-b99b-0019d1879648\n"))
    fat = f"{src}@@1048576"
    subprocess.run(["mformat", "-i", fat, "-T", "16384", "::"], check=True)
    subprocess.run(["mmd", "-i", fat, "::/efi", "::/efi/boot"], check=True)
    subprocess.run(["mcopy", "-i", fat, "-", "::/efi/boot/bootx64.efi"], input=b"original", check=True)
    before = src.read_bytes()
    dest = tmp_path / "Eva OS.img"
    archive = tmp_path / "portable ui.tgz"
    if with_ui:
        ui_bundle(archive)
    options = ("--ui-bundle", str(archive)) if with_ui else ()
    proc = run("--output", str(dest), "--image", str(src), "--yes", *options)
    assert proc.returncode == 0, proc.stderr
    assert src.read_bytes() == before
    after = dest.read_bytes()
    assert before[:1048576] == after[:1048576]
    assert before[9 * 1048576:] == after[9 * 1048576:]

    def read(name):
        return subprocess.check_output(["mcopy", "-i", f"{dest}@@1048576", f"::/{name}", "-"])

    assert read("efi/boot/bootx64.efi") == b"original"
    assert b"EvaOS" in read("evaos/readme.txt")
    setup = tmp_path / "setup.sh"
    setup.write_bytes(read("evaos/setup.sh"))
    (tmp_path / "install.sh").write_bytes(read("evaos/install.sh"))
    if with_ui:
        (tmp_path / "ui.tgz").write_bytes(read("evaos/ui.tgz"))
        assert (tmp_path / "ui.tgz").read_bytes() == archive.read_bytes()
    env = {**os.environ, "PATH": f"{stubs(tmp_path)}:{os.environ['PATH']}"}
    plan = subprocess.check_output(["sh", str(setup), "--dry-run"], env=env, timeout=10, encoding="utf-8")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, encoding="ascii").strip()
    assert f"--commit {revision}" in plan
    assert ("ui.tgz" in plan) is with_ui
