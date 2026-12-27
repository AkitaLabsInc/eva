"""The NetBSD build may prune unused Rust crates, but cannot introduce an unverified one."""
import subprocess

import pytest

from scripts import netbsd_lint


def _crate(name, version, checksum):
    return f'[[package]]\nname = "{name}"\nversion = "{version}"\nchecksum = "{checksum}"\n'


@pytest.mark.parametrize("substitute", [False, True])
def test_mio_must_match_the_verified_ty_source(tmp_path, monkeypatch, substitute):
    ruff = tmp_path / "ruff"
    ty = tmp_path / "ty"
    ruff.mkdir()
    ty.mkdir()
    original = _crate("mio", "1.0.4", "a" * 64)
    fixed = _crate("mio", "1.2.4", "b" * 64)
    (ruff / "Cargo.lock").write_text(original)
    (ty / "Cargo.lock").write_text(fixed + _crate("unused", "1.0.0", "c" * 64))

    def update(args, *, cwd, **kwargs):
        version = args[args.index("--precise") + 1]
        checksum = "d" * 64 if substitute else "b" * 64
        (cwd / "Cargo.lock").write_text(_crate("mio", version, checksum))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(netbsd_lint.subprocess, "run", update)
    if substitute:
        with pytest.raises(ValueError, match="Unexpected dependency"):
            netbsd_lint._prepare_locks(ruff, ty)
    else:
        netbsd_lint._prepare_locks(ruff, ty)
        assert netbsd_lint._crates(ruff) == netbsd_lint._crates(ty) == {("mio", "1.2.4", "b" * 64)}
