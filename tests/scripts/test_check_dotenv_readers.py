"""Tests for ``scripts/check_dotenv_readers.py`` ratchet guard."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location("check_dotenv_readers", ROOT / "scripts" / "check_dotenv_readers.py")
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


def test_repo_passes_dotenv_reader_guard():
    assert _MOD.main([]) == 0


def test_flags_direct_dotenv_imports_and_calls(tmp_path):
    bad = tmp_path / "bad_reader.py"
    bad.write_text(
        "from dotenv import dotenv_values\n"
        "import dotenv\n"
        "vals = dotenv_values('.env')\n",
        encoding="utf-8",
    )
    findings = _MOD.scan_file(bad)
    assert len(findings) == 3


def test_suppression_requires_reason(tmp_path):
    no_reason = tmp_path / "no_reason.py"
    no_reason.write_text("import dotenv  # dotenv-reader: ok\n", encoding="utf-8")
    assert len(_MOD.scan_file(no_reason)) == 1

    with_reason = tmp_path / "with_reason.py"
    with_reason.write_text("import dotenv  # dotenv-reader: ok — test sentinel\n", encoding="utf-8")
    assert _MOD.scan_file(with_reason) == []


def test_ignores_unrelated_parse_stream_and_catches_dynamic_import_and_missing_target(tmp_path):
    unrelated = tmp_path / "unrelated.py"
    unrelated.write_text("result = decoder.parse_stream(payload)\n", encoding="utf-8")
    assert _MOD.scan_file(unrelated) == []

    dyn = tmp_path / "dyn.py"
    dyn.write_text("vals = __import__('dotenv').dotenv_values('.env')\n", encoding="utf-8")
    assert len(_MOD.scan_file(dyn)) == 1

    assert _MOD.main([str(tmp_path / "does_not_exist.py")]) == 1


def test_repo_scan_skips_excluded_subtrees_but_explicit_paths_still_work(tmp_path, monkeypatch):
    runtime = tmp_path / "apps" / "backend" / "runtime.py"
    nested = tmp_path / "apps" / "ui-assets" / "node_modules"
    generated = tmp_path / "apps" / ".build"
    for folder in (runtime.parent, nested, generated):
        folder.mkdir(parents=True)
    runtime.write_text("import os\n", encoding="utf-8")
    for folder in (nested, generated):
        (folder / "unused.py").write_text("import dotenv\n", encoding="utf-8")

    visited = set()
    scandir = os.scandir

    def record(directory):
        if isinstance(directory, (str, Path)):
            visited.add(Path(directory))
        return scandir(directory)

    monkeypatch.setattr(_MOD, "ROOT", tmp_path)
    with monkeypatch.context() as scope:
        scope.setattr(os, "scandir", record)
        assert _MOD._iter_repo_python_files() == [runtime]
    assert not visited.intersection({nested, generated})
    assert _MOD.main([str(nested)]) == 1
