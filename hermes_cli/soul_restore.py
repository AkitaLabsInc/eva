"""Restore an Eva soul archive into a home — the install-time half of the portable identity.

A soul archive is what ``eva profile export`` writes when the output is sealed (``.eva``, or any
name with ``--seal``): the profile's ``config.yaml``, ``SOUL.md``, memories, skills, scripts, cron,
sessions and (when exported from a host) the ``body/`` journal. Laying its files into a fresh home
makes a new box start as the same Eva.

``eva setup`` offers this on a first run when an archive is sitting in ``~/Downloads``, the current
directory or ``$HOME`` (``eva-*-soul.tar.gz`` / ``eva-*-soul.tgz`` / ``*.eva``), or unconditionally
with ``eva setup --import ARCHIVE``. ``restore_soul`` is also the library call behind that.
"""

from __future__ import annotations

import os
import shutil
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from typing import NamedTuple, Optional

from hermes_cli import soul_archive
from hermes_cli.soul_archive import SoulArchiveError

SOUL_GLOBS = ("eva-*-soul.tar.gz", "eva-*-soul.tgz", "*.eva")


class RestoreSummary(NamedTuple):
    files: int
    dirs: int
    top: tuple[str, ...]   # top-level names laid into the home


def find_soul_archives(search_dirs: Optional[list[Path]] = None) -> list[Path]:
    """Soul archives in ~/Downloads, the current directory and $HOME (newest first, no duplicates)."""
    dirs = search_dirs if search_dirs is not None else [
        Path.home() / "Downloads", Path.cwd(), Path.home()]
    found: dict[Path, float] = {}
    for folder in dirs:
        try:
            if not folder.is_dir():
                continue
        except OSError:
            continue
        for pattern in SOUL_GLOBS:
            for path in folder.glob(pattern):
                try:
                    if path.is_file() and path.stat().st_size > 0:
                        found.setdefault(path.resolve(), path.stat().st_mtime)
                except OSError:
                    continue
    return [p for p, _ in sorted(found.items(), key=lambda kv: kv[1], reverse=True)]


def _parts(name: str) -> tuple[str, ...]:
    if name.startswith("/") or "\\" in name:
        raise SoulArchiveError(f"unsafe path in soul archive: {name!r}")
    parts = tuple(p for p in PurePosixPath(name).parts if p not in ("", "."))
    if any(p == ".." for p in parts):
        raise SoulArchiveError(f"unsafe path in soul archive: {name!r}")
    return parts


def restore_soul(archive: Path, hermes_home: Path, *, passphrase: Optional[str] = None,
                 passphrase_stdin: bool = False) -> RestoreSummary:
    """Lay the files of the soul *archive* into *hermes_home* (overwriting same-named files).

    Sealed archives are opened with *passphrase* (or asked for, or read from stdin with
    *passphrase_stdin*). The archive's single root directory (``default/`` in a profile export) is
    stripped. Raises :class:`SoulArchiveError` on a missing, unsafe or unreadable archive.
    """
    source_archive = Path(archive).expanduser()
    if not source_archive.is_file():
        raise SoulArchiveError(f"no soul archive at {source_archive}")
    hermes_home = Path(hermes_home)
    with tempfile.TemporaryDirectory(prefix="eva-restore-") as tmp:
        source = source_archive
        if soul_archive.is_sealed(source_archive):
            pw = passphrase or soul_archive.prompt_passphrase(stdin=passphrase_stdin)
            source = soul_archive.open_sealed(source_archive, Path(tmp) / "soul.tar.gz", pw)

        with tarfile.open(source, "r:*") as tar:
            members = tar.getmembers()
            entries = [(m, _parts(m.name)) for m in members]
            entries = [(m, parts) for m, parts in entries if parts]
            if not entries:
                raise SoulArchiveError("the soul archive is empty")
            # One common root directory (a profile export is rooted at the profile name): strip it.
            tops = {parts[0] for _, parts in entries}
            strip = False
            if len(tops) == 1:
                only = next(iter(tops))
                single = [(m, p) for m, p in entries if len(p) == 1]
                strip = all(len(p) > 1 for m, p in entries if not m.isdir()) and (
                    not single or all(m.isdir() for m, _ in single))
            hermes_home.mkdir(parents=True, exist_ok=True)
            files = dirs = 0
            restored_top: set[str] = set()
            for member, parts in entries:
                if strip:
                    parts = parts[1:]
                    if not parts:
                        continue
                target = hermes_home.joinpath(*parts)
                restored_top.add(parts[0])
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    dirs += 1
                elif member.isfile():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    src = tar.extractfile(member)
                    if src is None:
                        continue
                    with src, open(target, "wb") as out:
                        shutil.copyfileobj(src, out)
                    try:
                        os.chmod(target, member.mode & 0o777)
                    except OSError:
                        pass
                    files += 1
                # links, devices: skipped
    if not files:
        raise SoulArchiveError("the soul archive had no files to restore")
    return RestoreSummary(files=files, dirs=dirs, top=tuple(sorted(restored_top)))


def _describe(summary: RestoreSummary) -> str:
    names = ", ".join(summary.top)
    return f"{summary.files} files restored ({names})"


def offer_soul_restore(hermes_home: Path) -> str:
    """First-run offer: an archive sits nearby → ask, passphrase, restore.

    Returns a label naming what was restored (``"the Eva soul archive <name>"``) or ``""`` when
    nothing was found, the user declined, or the restore failed (setup simply goes on).
    """
    from hermes_cli.setup import (_info, is_noninteractive, print_header, print_info,
                                  print_success, print_warning, prompt_choice, prompt_yes_no)
    if is_noninteractive():
        return ""
    candidates = find_soul_archives()
    if not candidates:
        return ""
    print_header("Restore an Eva soul archive?", gap=True)
    _info("A soul archive carries another Eva's soul, memories, skills, settings and sessions.",
          "Found: " + ", ".join(p.name for p in candidates[:4]))
    if not prompt_yes_no(f"Restore {candidates[0].name} into this installation?", default=False):
        print_info("Skipped. Import it later with: eva profile import <file> --name <name>")
        return ""
    pick = candidates[0]
    if len(candidates) > 1:
        labels = [p.name for p in candidates]
        pick = candidates[prompt_choice("Which archive?", labels, 0)]
    try:
        summary = restore_soul(pick, hermes_home)
    except (SoulArchiveError, OSError, tarfile.TarError) as exc:
        print_warning(f"Could not restore {pick.name}: {exc}")
        return ""
    print_success(f"Restored {pick.name} — {_describe(summary)}")
    return f"the Eva soul archive {pick.name}"


def restore_for_setup(archive: Path, hermes_home: Path) -> str:
    """The ``eva setup --import ARCHIVE`` path: restore or exit with a clear message."""
    from hermes_cli.setup import print_error, print_header, print_success
    print_header(f"Restoring Eva soul archive: {Path(archive).name}", gap=True)
    try:
        summary = restore_soul(archive, hermes_home)
    except (SoulArchiveError, OSError, tarfile.TarError) as exc:
        print_error(f"Could not restore {archive}: {exc}")
        raise SystemExit(1) from exc
    print_success(f"Restored {Path(archive).name} — {_describe(summary)}")
    return f"the Eva soul archive {Path(archive).name}"
