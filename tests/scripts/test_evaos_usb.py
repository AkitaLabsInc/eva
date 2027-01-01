"""Behaviour contract for ``scripts/evaos_usb.sh``.

The script writes the NetBSD install image to a USB stick: it resolves the image (download or
``--image``), refuses a mounted target, and only touches the device with ``--yes``. Without
``--yes`` it prints the plan. These tests drive it with paths in ``tmp_path``.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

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
    assert f"gunzip -c {image} | dd of={device} bs=4m" in proc.stdout
    assert device.read_bytes() == b"unchanged"


def test_plan_names_the_download_when_no_image_is_given(tmp_path: Path):
    device = tmp_path / "stick.bin"
    device.write_bytes(b"")
    proc = run("--device", str(device), env={"XDG_CACHE_HOME": str(tmp_path / "cache")})
    assert proc.returncode == 0, proc.stderr
    assert "https://cdn.netbsd.org/pub/NetBSD/NetBSD-11.1/images/NetBSD-11.1-amd64-install.img.gz" in proc.stdout
    assert f"dd of={device} bs=4m" in proc.stdout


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
