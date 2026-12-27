"""Build the repository's pinned lint tools natively, outside the Hermes environment."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import tomllib
import urllib.request

from scripts.ci.lint_baseline import pinned_ty_version
from scripts.code_health.ruff_runner import pinned_version


def _sources(root: Path, work: Path) -> dict[str, Path]:
    packages = tomllib.loads((root / "uv.lock").read_text(encoding="utf-8-sig"))["package"]
    versions = {"ruff": pinned_version(root), "ty": pinned_ty_version(root)}
    result = {}
    for name, version in versions.items():
        package, = (p for p in packages if p["name"] == name and p["version"] == version)
        dist = package["sdist"]
        source = work / f"{name}-{version}"
        archive = work / (source.name + ".tar.gz")
        with urllib.request.urlopen(dist["url"], timeout=120) as response, archive.open("wb") as out:
            shutil.copyfileobj(response, out)
        with archive.open("rb") as f:
            if "sha256:" + hashlib.file_digest(f, "sha256").hexdigest() != dist["hash"]:
                raise ValueError(f"Source checksum mismatch for {name} {version}")
        with tarfile.open(archive) as bundle:
            bundle.extractall(work, filter="data")
        project = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8-sig"))
        result[name] = source / project["tool"]["maturin"]["manifest-path"]
    return result


def _crates(workspace: Path) -> set[tuple[str, str, str]]:
    packages = tomllib.loads((workspace / "Cargo.lock").read_text(encoding="utf-8-sig"))["package"]
    return {(p["name"], p["version"], p["checksum"]) for p in packages if "checksum" in p}


def _prepare_locks(ruff: Path, ty: Path) -> None:
    # Both sdists omit some workspace members. Cargo must prune their lock
    # entries before --locked works. The only addition allowed is ty's mio,
    # since Ruff's mio 1.0.4 uses the old NetBSD kevent.udata type.
    fixed, = (crate for crate in _crates(ty) if crate[0] == "mio")
    for workspace in (ruff, ty):
        before = _crates(workspace)
        current, = (crate for crate in before if crate[0] == "mio")
        selected = fixed if current[1] == "1.0.4" else current
        subprocess.run(["cargo", "update", "-p", f"mio@{current[1]}", "--precise", selected[1]],
                       cwd=workspace, check=True, timeout=600)
        after = _crates(workspace)
        if selected not in after or after - before - {selected}:
            raise ValueError(f"Unexpected dependency changes in {workspace}/Cargo.lock")


def build(root: Path) -> None:
    destination = root / ".build/netbsd-lint"
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        work = Path(tmp)
        sources = _sources(root, work)
        _prepare_locks(sources["ruff"].parents[2], sources["ty"].parents[2])
        target = Path(os.environ.get("CARGO_TARGET_DIR", destination / "target")).resolve()
        for name, manifest in sources.items():
            subprocess.run(["cargo", "build", "--locked", "--release", "--bin", name,
                            "--manifest-path", str(manifest), "--target-dir", str(target)],
                           cwd=manifest.parent, check=True, timeout=7200)
            binary = target / "release" / name
            actual = subprocess.check_output([binary, "--version"], encoding="utf-8", timeout=30).split()
            version = pinned_version(root) if name == "ruff" else pinned_ty_version(root)
            if actual[:2] != [name, version]:
                raise ValueError(f"Expected {name} {version}, got {actual}")
            shutil.copy2(binary, work / name)
        out = destination / "bin"
        out.mkdir(exist_ok=True)
        for name in sources:
            (work / name).replace(out / name)
        print(f"Built both pinned tools. Prepend {out} to PATH.")


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1])
