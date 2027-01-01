"""Add a pinned EvaOS setup kit to a copy of a NetBSD/amd64 installer.

Called by evaos_usb.sh after source verification. Only mtools sees the detached
EFI partition. No mounts, loop devices or superuser privileges are needed.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import tempfile
from typing import BinaryIO
import zlib

EFI = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
NETBSD_FFS = "49f48d5a-b10e-11dc-b99b-0019d1879648"
PRODUCTS = {"ui-tui/dist": "tui", "hermes_cli/web_dist": "web", "apps/desktop/dist-webapp": "webapp"}
MIB = 1024 * 1024


def check_bundle(path: Path) -> None:
    """Require a portable build of all three products before packaging it for root setup."""
    receipts = {f"{base}/hermes-build.json": product for base, product in PRODUCTS.items()}
    seen = set()
    with tarfile.open(path, "r:gz") as archive:
        for item in archive:
            name = PurePosixPath(item.name)
            if (".." in name.parts or not (item.isfile() or item.isdir())
                    or not any(name.is_relative_to(base) for base in PRODUCTS)
                    or name in seen):
                raise ValueError(f"unexpected UI bundle entry: {item.name}")
            seen.add(name)
            if product := receipts.pop(str(name), None):
                if not item.isfile() or item.size > MIB:
                    raise ValueError(f"invalid {product} receipt")
                stream = archive.extractfile(item)
                if stream is None:
                    raise ValueError(f"unreadable {product} receipt")
                with stream:
                    receipt = json.load(stream)
                if (not isinstance(receipt, dict) or receipt.get("portable") is not True
                        or receipt.get("product") != product):
                    raise ValueError(f"expected a portable {product} build")
    if receipts:
        raise ValueError("missing portable UI receipts: " + ", ".join(receipts))


def prepare_kit(kit: Path, bundle: Path | None) -> str:
    repo = Path(__file__).resolve().parents[1]
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "HEAD"], cwd=repo, encoding="ascii", timeout=30,
    ).strip()
    script = subprocess.check_output(["git", "show", f"{revision}:scripts/evaos_install.sh"], cwd=repo, timeout=30)
    (kit / "install.sh").write_bytes(script)
    ui_option = ""
    if bundle is not None:
        shutil.copyfile(bundle, kit / "ui.tgz")
        check_bundle(kit / "ui.tgz")
        ui_option = ' --ui-bundle "$here/ui.tgz"'
    (kit / "setup.sh").write_text(f"""#!/bin/sh
set -eu
here=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
exec sh "$here/install.sh" "$@" --commit {revision}{ui_option}
""", encoding="utf-8")
    (kit / "readme.txt").write_text(f"""EvaOS for NetBSD/amd64
Eva revision {revision}

Boot the USB drive and install NetBSD on a separate disk with sysinst.
Boot the installed system, configure networking and mount the USB EFI
partition read-only. From its evaos directory, as root, review install.sh
and preview the install with

    sh setup.sh --dry-run

To provision this host run

    sh setup.sh

Setup downloads native packages and Eva from GitHub. It configures the
standalone host and gateway. Nothing in this directory runs at boot.
""", encoding="utf-8")
    return revision


def efi_region(image: Path) -> tuple[int, int]:
    table = json.loads(subprocess.check_output(["sfdisk", "--json", image], timeout=30))["partitiontable"]
    if table["label"] != "gpt" or table["unit"] != "sectors" or table["sectorsize"] != 512:
        raise ValueError("expected a 512-byte sector GPT image")
    partitions = sorted(table["partitions"], key=lambda p: p["start"])
    types = [p["type"].lower() for p in partitions]
    if types.count(EFI) != 1 or NETBSD_FFS not in types:
        raise ValueError("expected one EFI partition and a NetBSD FFS partition")
    end = table["firstlba"]
    limit = min(table["lastlba"] + 1, image.stat().st_size // 512 - 33)
    for part in partitions:
        if part["start"] < end or part["size"] <= 0:
            raise ValueError("invalid or overlapping partitions")
        end = part["start"] + part["size"]
        if end > limit:
            raise ValueError("partition exceeds the usable disk area")
    efi = partitions[types.index(EFI)]
    return efi["start"] * 512, efi["size"] * 512


def copy_region(source: BinaryIO, target: BinaryIO, size: int) -> None:
    while size:
        data = source.read(min(MIB, size))
        if not data:
            raise ValueError("truncated partition")
        target.write(data)
        size -= len(data)


def add_kit(image: Path, kit: Path, esp: Path) -> None:
    offset, length = efi_region(image)
    with image.open("rb") as src, esp.open("wb") as dst:
        src.seek(offset)
        copy_region(src, dst, length)

    def read(name: str) -> bytes:
        return subprocess.check_output(["mcopy", "-i", esp, f"::/{name}", "-"], stdin=subprocess.DEVNULL, timeout=60)

    boot = read("efi/boot/bootx64.efi")
    if not boot:
        raise ValueError("empty EFI bootloader")
    files = sorted(kit.iterdir())
    subprocess.run(["mmd", "-i", esp, "::/evaos"], check=True, stdin=subprocess.DEVNULL, timeout=30)
    subprocess.run(["mcopy", "-i", esp, *files, "::/evaos/"], check=True, stdin=subprocess.DEVNULL, timeout=60)
    for path in files:
        if read(f"evaos/{path.name}") != path.read_bytes():
            raise ValueError(f"failed readback: {path.name}")
    if read("efi/boot/bootx64.efi") != boot or esp.stat().st_size != length:
        raise ValueError("EFI bootloader or partition size changed")
    with esp.open("rb") as src, image.open("r+b") as dst:
        dst.seek(offset)
        copy_region(src, dst, length)


def build(source: Path, output: Path, bundle: Path | None) -> None:
    if output.is_symlink() or output.exists():
        raise FileExistsError(f"output already exists: {output}")
    if not source.is_file():
        raise ValueError("expected a regular installer image")
    with tempfile.TemporaryDirectory(prefix=".evaos-", dir=output.parent) as tmp:
        work = Path(tmp).resolve()
        kit = work / "kit"
        kit.mkdir()
        revision = prepare_kit(kit, bundle)
        image = work / "installer.img"
        if source.suffix == ".gz":
            with gzip.open(source, "rb") as src, image.open("wb") as dst:
                shutil.copyfileobj(src, dst, MIB)
        else:
            shutil.copyfile(source, image)
        add_kit(image, kit, work / "efi.img")
        # Publish only a complete image. A concurrent build cannot overwrite an existing path.
        os.link(image, output)
    print(f"Built {output} with Eva {revision}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ui-bundle", type=Path)
    args = parser.parse_args()
    try:
        build(args.source, args.output, args.ui_bundle)
    except (OSError, EOFError, ValueError, KeyError, zlib.error, tarfile.TarError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
