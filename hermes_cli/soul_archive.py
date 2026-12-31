"""Sealed ``.eva`` archives: a profile export sealed with a passphrase.

``eva profile export NAME -o name.eva`` writes one and ``eva profile import name.eva`` opens it.
The payload is exactly the ``.tar.gz`` a plain profile export writes (config, SOUL.md, memories,
skills, sessions — credentials already dropped there), sealed with openssl AES-256-CBC + PBKDF2.

The passphrase is asked for at the terminal (or read from stdin with ``--passphrase-stdin``) and
handed to openssl through the environment, never through argv.
"""

from __future__ import annotations

import getpass
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

from agent.secret_sources.base import build_minimal_provider_env

SEALED_MAGIC = b"Salted__"   # openssl enc -salt header
SUFFIX = ".eva"
_PASS_ENV = "EVA_SOUL_PASSPHRASE"


class SoulArchiveError(ValueError):
    """A .eva archive could not be sealed, opened or read."""


def _openssl() -> str:
    exe = shutil.which("openssl")
    if not exe:
        raise SoulArchiveError("openssl is needed to seal or open a .eva archive (install openssl, "
                               "or write a plain .tar.gz export with `eva profile export`)")
    return exe


def is_sealed(path: Path) -> bool:
    """True when the file starts with the openssl salt header (an encrypted archive)."""
    try:
        with open(path, "rb") as fh:
            return fh.read(len(SEALED_MAGIC)) == SEALED_MAGIC
    except OSError:
        return False


def _run(argv: list[str], passphrase: str, what: str) -> None:
    env = build_minimal_provider_env(os.environ, extra_env={_PASS_ENV: passphrase})
    try:
        result = subprocess.run([*argv, "-pass", f"env:{_PASS_ENV}"], env=env, capture_output=True,
                                text=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SoulArchiveError(f"could not {what}: {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or "").strip().splitlines()[-1:] or ["openssl failed"]
        raise SoulArchiveError(f"could not {what}: {detail[0]}")


def seal(archive: Path, output: Path, passphrase: str) -> Path:
    """Encrypt the plain profile-export *archive* to *output*; returns *output*."""
    if not passphrase:
        raise SoulArchiveError("a passphrase is required to write a .eva archive")
    output.parent.mkdir(parents=True, exist_ok=True)
    _run([_openssl(), "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", str(archive),
          "-out", str(output)], passphrase, "seal the .eva archive")
    try:
        os.chmod(output, 0o600)
    except OSError:
        pass
    if not output.exists() or output.stat().st_size == 0:
        raise SoulArchiveError("the .eva archive was not written")
    return output


def open_sealed(source: Path, target: Path, passphrase: str) -> Path:
    """Decrypt a sealed archive to *target* (a .tar.gz); returns *target*."""
    if not passphrase:
        raise SoulArchiveError("a passphrase is required to open a .eva archive")
    _run([_openssl(), "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-in", str(source),
          "-out", str(target)], passphrase, "open the .eva archive")
    if not target.exists() or target.stat().st_size == 0:
        raise SoulArchiveError("wrong passphrase or damaged archive")
    return target


def prompt_passphrase(*, stdin: bool = False, confirm: bool = False) -> str:
    """The passphrase: the first line of stdin (``--passphrase-stdin``) or a hidden terminal
    prompt, twice when *confirm* (writing a new archive)."""
    if stdin:
        value = sys.stdin.readline().rstrip("\r\n")
    else:
        try:
            value = getpass.getpass("Passphrase: ")
            if confirm and value:
                if getpass.getpass("Repeat passphrase: ") != value:
                    raise SoulArchiveError("passphrases did not match")
        except EOFError as exc:  # no terminal
            raise SoulArchiveError("no terminal for the passphrase; use --passphrase-stdin") from exc
    if not value:
        raise SoulArchiveError("a passphrase is required (it may not be empty)")
    return value


def wants_sealed(path: Optional[str]) -> bool:
    return bool(path) and str(path).lower().endswith(SUFFIX)
