"""Replacement orchestrator behaviour (``hermes_cli.replace_hermes``).

Exercises real local git repositories plus injected runner/process seams so no
services, installers, network, or old-checkout processes are touched.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import signal
import subprocess
import sys
import tarfile
import time
import types
from pathlib import Path

import pytest

from hermes_cli import replace_hermes, update_lock
from hermes_cli.replace_hermes import (
    Completed,
    INSTALL_STAGES,
    ReplaceError,
    ReplaceOptions,
    Runner,
    _confirm,
    _create_backup,
    _discover_rcd_services,
    _is_local_origin,
    _is_nous_origin,
    _is_eva_origin,
    _installer_command,
    _stage_clone,
    _stop_processes,
    _stop_service,
    _start_service,
    _validate_remote,
    build_parser,
    execute_replacement,
    find_old_root_processes,
    main,
    prepare_replacement,
)
from hermes_cli.update_lock import HANDOFF_PID_ENV, UpdateLock, checkout_lock_fds


def _git(path: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=path, capture_output=True, text=True, check=True,
    )
    return proc.stdout


def _init_repo(path: Path, files: dict[str, str], message: str) -> str:
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.name", "Eva Test")
    _git(path, "config", "user.email", "eva-test@example.invalid")
    for rel, content in files.items():
        target = path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "-m", message)
    return _git(path, "rev-parse", "HEAD").strip()


def _add_commit(path: Path, files: dict[str, str], message: str) -> str:
    for rel, content in files.items():
        target = path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    _git(path, "add", "-A")
    _git(path, "commit", "-q", "-m", message)
    return _git(path, "rev-parse", "HEAD").strip()


def _create_home(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / ".env").write_text("API_KEY=secret\n", encoding="utf-8")
    (path / "config.yaml").write_text("model: test\n", encoding="utf-8")
    (path / "SOUL.md").write_text("soul\n", encoding="utf-8")
    for rel in ("memories/note.md", "sessions/s.json", "skills/a/SKILL.md", "cron/job.json"):
        target = path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("preserved\n", encoding="utf-8")
    return path


class _Workspace:
    def __init__(self, tmp_path: Path, *, origin_kind: str = "local"):
        self.tmp_path = tmp_path
        self.old = tmp_path / "old-hermes"
        self.source = tmp_path / "eva-source"
        self.home = _create_home(tmp_path / "home")
        self.origin = tmp_path / "origin.git"
        self.old_head = _init_repo(
            self.old,
            {
                "pyproject.toml": 'version = "0.1.0"\n',
                "old.txt": "old checkout\n",
                "scripts/install.sh": "#!/bin/sh\necho old\n",
            },
            "old",
        )
        _git(tmp_path, "init", "-q", "--bare", str(self.origin))
        _git(self.old, "remote", "add", "origin", str(self.origin))
        _git(self.old, "push", "-q", "origin", "main")
        _git(self.old, "fetch", "-q", "origin")
        if origin_kind != "local":
            _git(self.old, "remote", "set-url", "origin", origin_kind)
        self.source_head = _init_repo(
            self.source,
            {
                "pyproject.toml": 'version = "0.2.0"\n',
                "new.txt": "new checkout\n",
                "scripts/install.sh": "#!/bin/sh\necho new\n",
            },
            "eva",
        )


class FakeRunner(Runner):
    """Runs real git locally, fakes services, installer, ps, and sudo."""

    def __init__(
        self,
        *,
        ps_output: str = "",
        fail_stage: str | None = None,
        tamper_service: str | None = None,
        fail_stop_once: bool = False,
    ):
        self.calls: list[tuple[list[str], dict]] = []
        self.installer_calls: list[dict] = []
        self.ps_output = ps_output
        self.fail_stage = fail_stage
        self.tamper_service = tamper_service
        self.fail_stop_once = fail_stop_once
        self.alive_pids: set[int] = set()
        self.service_commands: list[list[str]] = []

    def run(self, argv, *, cwd=None, env=None, pass_fds=(), timeout=120, input_text=None):
        argv = list(argv)
        self.calls.append((argv, {"cwd": cwd, "env": env, "pass_fds": pass_fds, "timeout": timeout}))
        if argv[0] == "git":
            return super().run(argv, cwd=cwd, env=env, pass_fds=pass_fds, timeout=timeout, input_text=input_text)
        if argv[0] == "ps":
            if "-p" in argv:
                pid = int(argv[argv.index("-p") + 1])
                return Completed(0, f"{pid}\n" if pid in self.alive_pids else "")
            return Completed(0, self.ps_output or "1 0 init\n")
        if argv[0] == "sudo":
            return Completed(1, "", "no sudo")
        if argv[0] == "bash" and any(str(arg).endswith("scripts/install.sh") for arg in argv):
            return self._run_installer(argv, env, pass_fds)
        self.service_commands.append(argv)
        if argv and argv[-1] == "stop" and self.fail_stop_once:
            self.fail_stop_once = False
            return Completed(1, "", "service busy")
        return Completed(0)

    def _run_installer(self, argv, env, pass_fds):
        stage = argv[argv.index("--stage") + 1]
        checkout = Path(argv[argv.index("--dir") + 1])
        home = Path(argv[argv.index("--hermes-home") + 1])
        record = {"stage": stage, "argv": argv, "env": env, "pass_fds": pass_fds, "checkout": checkout}
        self.installer_calls.append(record)
        if self.tamper_service and stage == "config":
            Path(self.tamper_service).write_bytes(b"tampered service\n")
            os.chmod(self.tamper_service, 0o600)
        if self.fail_stage == stage:
            return Completed(7, "stdout detail", "stderr detail")
        home.mkdir(parents=True, exist_ok=True)
        if stage == "products":
            bin_dir = checkout / ".hermes" / "bin"
            bin_dir.mkdir(parents=True, exist_ok=True)
            launcher = bin_dir / "eva"
            launcher.write_text("#!/bin/sh\n", encoding="utf-8")
            os.chmod(launcher, 0o755)
        if stage == "complete":
            (checkout / ".hermes-bootstrap-complete").write_text("ok\n", encoding="utf-8")
        return Completed(0)


class FakeControl:
    """Process signaling seam that advances virtual time instead of sleeping."""

    def __init__(self, runner: FakeRunner, alive: set[int], *, stubborn: bool = False):
        self.runner = runner
        self.alive = set(alive)
        self.runner.alive_pids = set(self.alive)
        self.stubborn = stubborn
        self.signals: list[tuple[int, int]] = []
        self.now = 0.0
        self.sleeps = 0

    def signal(self, pid: int, sig: int) -> None:
        self.signals.append((pid, sig))
        if sig == signal.SIGKILL or not self.stubborn:
            self.alive.discard(pid)
        self.runner.alive_pids = set(self.alive)

    def sleep(self, seconds: float) -> None:
        self.sleeps += 1
        self.now += seconds

    def monotonic(self) -> float:
        return self.now


@pytest.fixture
def no_host_services(monkeypatch):
    monkeypatch.setattr(replace_hermes, "discover_services", lambda old_root, home, runner: ([], False))
    monkeypatch.setattr(replace_hermes, "_privileged_prefix", lambda runner: [])


def _prepare(ws: _Workspace, runner: Runner, **opts) -> dict:
    options = ReplaceOptions(
        old_install=ws.old,
        hermes_home=ws.home,
        source=ws.source,
        backup_dir=ws.tmp_path / "backups",
        runner=runner,
        **opts,
    )
    return prepare_replacement(options)


def test_parser_flags_and_origin_classification(tmp_path):
    parser = build_parser()
    args = parser.parse_args([
        "--old-install", str(tmp_path / "old"), "--hermes-home", str(tmp_path / "home"),
        "--source", str(tmp_path / "src"), "--dry-run", "--yes", "--force", "--force-stop",
        "--include-desktop", "--no-start-services", "--skip-browser", "--skip-computer-use", "--verbose",
    ])
    assert args.dry_run and args.yes and args.force and args.force_stop
    assert args.include_desktop and args.no_start_services and args.skip_browser
    assert args.skip_computer_use and args.verbose

    assert _is_local_origin("/srv/hermes")
    assert _is_local_origin("file:///srv/hermes")
    assert _is_local_origin("./hermes")
    assert _is_local_origin("~/hermes")
    assert not _is_local_origin("https://github.com/a/b")
    assert not _is_local_origin("git@github.com:a/b.git")
    assert _is_eva_origin("https://github.com/AkitaLabsInc/eva")
    assert _is_eva_origin("git@github.com:AkitaLabsInc/eva.git")
    assert _is_nous_origin("https://github.com/NousResearch/hermes-agent.git")
    assert not _is_nous_origin("https://github.com/AkitaLabsInc/eva")


def test_remote_and_ref_validation_rejects_option_injection():
    for url in ("", "   ", "--upload-pack=evil", "-oProxyCommand=x"):
        with pytest.raises(ReplaceError):
            _validate_remote(url, None, None)
    with pytest.raises(ReplaceError):
        _validate_remote("https://example.invalid/repo.git", "-branch", None)
    with pytest.raises(ReplaceError):
        _validate_remote("https://example.invalid/repo.git", "main\nnext", None)
    with pytest.raises(ReplaceError):
        _validate_remote("https://example.invalid/repo.git", None, "abc def")
    with pytest.raises(ReplaceError):
        _validate_remote("https://example.invalid/repo.git", "main", "abc123")
    assert _validate_remote(" https://github.com/AkitaLabsInc/eva.git ", "main", "abc123") == {
        "repo_url": "https://github.com/AkitaLabsInc/eva.git", "branch": "main", "commit": "abc123",
    }


def test_prepare_refuses_symlink_old_install_home_inside_old_and_missing_home(tmp_path, no_host_services):
    ws = _Workspace(tmp_path)
    link = tmp_path / "old-link"
    link.symlink_to(ws.old)
    with pytest.raises(ReplaceError, match="symlink"):
        prepare_replacement(ReplaceOptions(old_install=link, hermes_home=ws.home, source=ws.source, runner=Runner()))

    inside_home = ws.old / "inside-home"
    inside_home.mkdir()
    with pytest.raises(ReplaceError, match="cannot equal or contain HERMES_HOME"):
        prepare_replacement(ReplaceOptions(old_install=ws.old, hermes_home=inside_home, source=ws.source, runner=Runner()))

    with pytest.raises(ReplaceError, match="HERMES_HOME not found"):
        prepare_replacement(ReplaceOptions(
            old_install=ws.old, hermes_home=tmp_path / "missing", source=ws.source, runner=Runner(),
        ))

    with pytest.raises(ReplaceError, match="mutually exclusive"):
        prepare_replacement(ReplaceOptions(
            old_install=ws.old, hermes_home=ws.home, source=ws.source,
            repo_url="https://example.invalid/eva.git", runner=Runner(),
        ))


def test_prepare_refuses_journal_and_accepts_force_for_dirty_repo(tmp_path, no_host_services):
    ws = _Workspace(tmp_path)
    (ws.old / "dirty-untracked.txt").write_text("change\n", encoding="utf-8")
    with pytest.raises(ReplaceError, match="uncommitted or untracked"):
        _prepare(ws, FakeRunner())
    plan = _prepare(ws, FakeRunner(), force=True)
    assert plan["old"]["head"] == ws.old_head
    assert (ws.old / "dirty-untracked.txt").exists(), "prepare must not mutate the old checkout"

    (ws.home / replace_hermes._JOURNAL_NAME).write_text("{}", encoding="utf-8")
    with pytest.raises(ReplaceError, match="unfinished replacement journal"):
        _prepare(ws, FakeRunner(), force=True)


def test_prepare_refuses_unreachable_head_and_nonstandard_origin_without_force(tmp_path, no_host_services):
    ws = _Workspace(tmp_path)
    _git(ws.old, "update-ref", "-d", "refs/remotes/origin/main")
    with pytest.raises(ReplaceError, match="not reachable"):
        _prepare(ws, FakeRunner())
    assert _prepare(ws, FakeRunner(), force=True)["old"]["head"] == ws.old_head

    ws2 = _Workspace(tmp_path / "second", origin_kind="https://example.invalid/other/repo.git")
    with pytest.raises(ReplaceError, match="origin is not Eva"):
        _prepare(ws2, FakeRunner())
    assert _prepare(ws2, FakeRunner(), force=True)["old"]["head"] == ws2.old_head


def test_prepare_dry_run_plan_does_not_create_backup_or_journal(tmp_path, no_host_services):
    ws = _Workspace(tmp_path)
    runner = FakeRunner()
    plan = _prepare(ws, runner, dry_run=True)
    assert plan["old_root"] == ws.old and plan["checkout"] == ws.old
    assert plan["source"]["commit"] == ws.source_head
    assert plan["backup_dir"] == ws.tmp_path / "backups"
    assert not plan["backup_dir"].exists()
    assert not plan["journal"].exists()
    assert plan["processes"] == []


def test_rcd_discovery_only_manages_services_for_this_install(tmp_path):
    rcd = tmp_path / "rc.d"
    rcd.mkdir()
    old_root = tmp_path / "old"
    home = tmp_path / "home"
    old_root.mkdir()
    home.mkdir()

    def script(name: str, body: str) -> Path:
        path = rcd / name
        path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        os.chmod(path, 0o755)
        return path

    gateway = script("hermes_gateway_abc", f"ROOT={old_root}")
    script("hermes_gateway_unrelated", f"ROOT={old_root}-other")
    dashboard = script("eva_dashboard", f"HOME={home}")
    related = script("eva_worker", f"ROOT={old_root}")
    model = script("eva_model", "exec /usr/local/bin/eva-model-server")
    unrelated = script("other_daemon", f"ROOT={home}")
    inactive = script("eva_inactive", f"ROOT={home}")
    link = rcd / "eva_linked"
    link.symlink_to(gateway)

    calls: list[list[str]] = []

    class ProbeRunner(Runner):
        def run(self, argv, **kwargs):
            calls.append(list(argv))
            path = Path(argv[0]).name
            if path == "eva_inactive":
                return Completed(1)
            if path == "eva_dashboard":
                return Completed(4)
            return Completed(0)

    found = _discover_rcd_services(old_root, home, ProbeRunner(), rcd_dir=rcd)
    by_name = {svc["identifier"]: svc for svc in found}
    assert set(by_name) == {gateway.name, dashboard.name, related.name, inactive.name}
    assert model.name not in by_name and unrelated.name not in by_name and link.name not in by_name
    assert by_name[gateway.name]["active"] is True
    assert by_name[dashboard.name]["active"] is False
    assert by_name[inactive.name]["active"] is False
    assert by_name[gateway.name]["snapshot"] == gateway.read_bytes()
    assert by_name[gateway.name]["mode"] == 0o755
    assert any(call == [str(dashboard), "onestatus"] for call in calls)


def test_rcd_service_stop_start_uses_service_path(tmp_path, monkeypatch):
    monkeypatch.setattr(replace_hermes, "_privileged_prefix", lambda runner: [])
    script = tmp_path / "custom-rc-script"
    script.write_text("#!/bin/sh\n", encoding="utf-8")
    svc = {
        "kind": "rcd", "identifier": "misleading_name", "path": str(script),
        "snapshot": script.read_bytes(), "mode": 0o755, "active": True,
    }

    class StartFailRunner(Runner):
        def __init__(self):
            self.calls = []

        def run(self, argv, **kwargs):
            self.calls.append(list(argv))
            return Completed(0 if argv[-1] == "stop" else 1, "", "nope")

    runner = StartFailRunner()
    _stop_service(svc, runner, force=False)
    with pytest.raises(ReplaceError, match="could not start service"):
        _start_service(svc, runner)
    assert runner.calls == [[str(script), "stop"], [str(script), "start"]]


def test_find_old_root_processes_handles_netbsd_ps_form_and_classifies(tmp_path):
    old_root = tmp_path / "eva-agent"
    other_root = tmp_path / "eva-agent-other"
    ps_output = "\n".join([
        f"  100     1 /usr/pkg/bin/hermes gateway run --external-supervisor --root {old_root}",
        f"  200     1 /usr/pkg/bin/node --expose-gc {old_root}/ui-tui/dist/entry.js",
        f"  300     1 /usr/pkg/bin/python3.14 -I -c \"launcher('{old_root}/ui-tui')\"",
        f"  400     1 /usr/bin/env python -c \"print('{old_root}', 'gateway')\"",
        f"  500     1 /usr/pkg/bin/node {other_root}/ui-tui/dist/entry.js",
        f"  600     1 /usr/pkg/bin/hermes gateway run --external-supervisor --root {old_root}-backup",
    ])
    runner = FakeRunner(ps_output=ps_output)
    found = find_old_root_processes(old_root, runner)
    by_pid = {item["pid"]: item for item in found}
    assert set(by_pid) == {100, 200, 300, 400}
    assert by_pid[100]["kind"] == "gateway"
    assert by_pid[200]["kind"] == "other"
    assert by_pid[300]["kind"] == "other"
    assert by_pid[400]["kind"] == "other"


def test_migration_refuses_a_pid_only_process_table(tmp_path):
    # NetBSD ps treats everything after the first '=' as the header with comma-separated columns.
    runner = FakeRunner(ps_output=" ,ppid=,command=\n     1\n   123\n")
    with pytest.raises(ReplaceError, match="process"):
        find_old_root_processes(tmp_path, runner)


@pytest.mark.platforms("posix")
def test_migration_finds_a_live_child_from_a_long_checkout_path(tmp_path):
    old = tmp_path / ("old-install-" + "x" * 100)
    old.mkdir()
    with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", str(old / "client.py")]) as process:
        try:
            found = find_old_root_processes(old, Runner())
            assert any(row["pid"] == process.pid and row["kind"] == "other" for row in found)
        finally:
            process.terminate()


def test_stop_processes_blocks_non_gateway_until_force_stop_and_handles_gateway(tmp_path):
    runner = FakeRunner()
    control = FakeControl(runner, {200})
    processes = [{"pid": 200, "command": "node /old/ui-tui", "kind": "other"}]
    with pytest.raises(ReplaceError, match="--force-stop"):
        _stop_processes(processes, force_stop=False, runner=runner, control=control)
    assert control.signals == []

    gateway = [{"pid": 100, "command": "hermes gateway run", "kind": "gateway"}]
    runner.alive_pids = {100}
    control = FakeControl(runner, {100})
    _stop_processes(gateway, force_stop=False, runner=runner, control=control)
    assert control.signals == [(100, signal.SIGTERM)]
    assert control.now == 0.0 and control.sleeps == 0


def test_stop_processes_escalates_stubborn_process_with_virtual_time():
    runner = FakeRunner()
    control = FakeControl(runner, {200}, stubborn=True)
    processes = [{"pid": 200, "command": "node /old/ui-tui", "kind": "other"}]
    _stop_processes(processes, force_stop=True, runner=runner, control=control)
    assert control.signals[0] == (200, signal.SIGTERM)
    assert control.signals[-1] == (200, signal.SIGKILL)
    assert control.now >= replace_hermes.STOP_WAIT_SECONDS
    assert control.now < replace_hermes.STOP_WAIT_SECONDS + 1


def test_create_backup_is_private_verified_and_excludes_caches_and_checkout(tmp_path):
    home = _create_home(tmp_path / "home")
    old_root = home / "hermes-agent"
    (old_root / ".git").mkdir(parents=True)
    (old_root / "code.py").write_text("old code\n", encoding="utf-8")
    for rel, content in (
        ("cache/blob.bin", "cache"), ("installs/blob.bin", "installs"),
        ("tools/blob.bin", "tools"), ("node/blob.bin", "node"),
        ("audio_cache/blob.bin", "audio"), ("image_cache/blob.bin", "image"),
        ("models_dev_cache.json", "{}"), ("models_dev_cache.etag", "etag"),
        (".hermes-update-in-progress", "lock"), (".hermes-update-in-progress.lock", "lock"),
        (".eva-replace-state.json", "{}"), (".disk_reserve", "reserve"),
        (".backup.lock", "lock"), (".install_id.lock", "lock"),
        ("hooks/h", "hook"), ("plugins/p", "plugin"), ("pairing/pid", "pair"),
        ("kanban.db", "db"), ("profiles/default/config.yaml", "profile"),
    ):
        target = home / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("outside\n", encoding="utf-8")
    (home / "link-out").symlink_to(outside)
    stage = tmp_path / "stage-outside"
    quarantine = tmp_path / "quarantine-outside"
    backup_dir = tmp_path / "backups"
    service_script = tmp_path / "rc-script"
    service_script.write_text("#!/bin/sh\n", encoding="utf-8")
    os.chmod(service_script, 0o755)
    services = [{
        "kind": "rcd", "identifier": "hermes_gateway_test", "path": str(service_script),
        "active": True, "enabled": True, "snapshot": service_script.read_bytes(), "mode": 0o755,
    }]

    info = _create_backup(
        home=home, old_root=old_root, backup_dir=backup_dir, stage=stage, quarantine=quarantine,
        runner=FakeRunner(), old_commit="old123", new_commit="new456", services=services, version="0.2.0",
    )
    manifest = json.loads(info["manifest"].read_text(encoding="utf-8"))
    assert manifest["old_commit"] == "old123" and manifest["new_commit"] == "new456"
    assert manifest["hermes_home"] == str(home) and manifest["old_install"] == str(old_root)
    assert manifest["archive"] == info["archive"].name
    assert manifest["sha256"] == hashlib.sha256(info["archive"].read_bytes()).hexdigest()
    assert manifest["bytes"] == info["archive"].stat().st_size
    assert manifest["critical_paths"] == [rel for rel in replace_hermes._CRITICAL_PATHS if (home / rel).exists()]
    assert (backup_dir.stat().st_mode & 0o777) == 0o700
    assert (info["archive"].stat().st_mode & 0o777) == 0o600
    assert (info["manifest"].stat().st_mode & 0o777) == 0o600
    assert "snapshot" not in manifest["services"][0]
    assert manifest["services"][0]["mode"] == 0o755
    snap = info["services_dir"] / manifest["service_snapshots"][0]["snapshot_file"]
    assert snap.read_bytes() == service_script.read_bytes()
    assert (snap.stat().st_mode & 0o777) == 0o600
    assert manifest["service_snapshots"][0]["sha256"] == hashlib.sha256(snap.read_bytes()).hexdigest()

    with tarfile.open(info["archive"], "r:gz") as archive:
        names = set(archive.getnames())
    assert {"config.yaml", "SOUL.md", ".env", "memories/note.md", "profiles/default/config.yaml"} <= names
    assert "hermes-agent" not in names and "code.py" not in names
    assert "link-out" in names
    for excluded in (
        "cache", "installs", "tools", "node", "audio_cache", "image_cache",
        "models_dev_cache.json", "models_dev_cache.etag", ".hermes-update-in-progress",
        ".hermes-update-in-progress.lock", ".eva-replace-state.json", ".disk_reserve",
        ".backup.lock", ".install_id.lock",
    ):
        assert excluded not in names
    assert manifest["member_count"] == len(names)
    assert manifest["excluded"]["top_directories"] == sorted(replace_hermes._BACKUP_EXCLUDED_TOP)


def test_stage_clone_checks_out_requested_commit_rewrites_local_origin_and_cleans_failure(tmp_path):
    source = tmp_path / "source"
    first = _init_repo(source, {"a.txt": "one\n"}, "one")
    second = _add_commit(source, {"a.txt": "two\n"}, "two")
    stage = tmp_path / "stage"
    head = _stage_clone(
        old_root=tmp_path / "old", source=source, repo_url=None, branch=None,
        commit=first, stage=stage, runner=Runner(),
    )
    assert head == first and _git(stage, "rev-parse", "HEAD").strip() == first
    assert _git(stage, "config", "--get", "remote.origin.url").strip() == replace_hermes.EVA_REPO_URL
    assert _git(stage, "status", "--porcelain").strip() == ""
    assert source.exists() and second != first

    failed_stage = tmp_path / "failed-stage"
    with pytest.raises(ReplaceError, match="cannot resolve"):
        _stage_clone(
            old_root=tmp_path / "old", source=source, repo_url=None, branch=None,
            commit="deadbeef", stage=failed_stage, runner=Runner(),
        )
    assert not failed_stage.exists()


@pytest.mark.platforms("posix")
def test_installer_command_flags_and_environment(tmp_path, monkeypatch):
    checkout = tmp_path / "checkout"
    (checkout / "scripts").mkdir(parents=True)
    (checkout / "scripts" / "install.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    home = tmp_path / "home"
    opts = ReplaceOptions(
        old_install=tmp_path / "old", hermes_home=home, include_desktop=True,
        skip_browser=True, skip_computer_use=True,
    )
    cmd = _installer_command(checkout, "products", home, opts)
    assert cmd[:2] == ["bash", str(checkout / "scripts/install.sh")]
    assert "--stage" in cmd and cmd[cmd.index("--stage") + 1] == "products"
    assert "--non-interactive" in cmd and "--include-desktop" in cmd
    assert "--skip-browser" in cmd and "--skip-computer-use" in cmd

    env = replace_hermes._installer_env(home)
    for name in replace_hermes._GIT_LOCATION_ENV:
        assert name not in env
    assert env["HERMES_HOME"] == str(home)
    assert env[HANDOFF_PID_ENV] == str(os.getpid())

    missing = tmp_path / "missing-script"
    missing.mkdir()
    with pytest.raises(ReplaceError, match="installer script missing"):
        _installer_command(missing, "prerequisites", home, opts)


@pytest.mark.platforms("posix")
def test_execute_replacement_success_preserves_home_and_restarts_active_services(tmp_path, monkeypatch, no_host_services):
    ws = _Workspace(tmp_path)
    rc_dir = tmp_path / "rc.d"
    rc_dir.mkdir()
    gateway = rc_dir / "hermes_gateway_test"
    gateway.write_text("#!/bin/sh\necho gateway\n", encoding="utf-8")
    os.chmod(gateway, 0o755)
    dashboard = rc_dir / "eva_dashboard"
    dashboard.write_text("#!/bin/sh\necho dashboard\n", encoding="utf-8")
    os.chmod(dashboard, 0o755)
    services = [
        {"kind": "rcd", "identifier": gateway.name, "path": str(gateway), "profile": "default",
         "active": True, "enabled": True, "snapshot": gateway.read_bytes(), "mode": 0o755},
        {"kind": "rcd", "identifier": dashboard.name, "path": str(dashboard), "profile": "default",
         "active": False, "enabled": True, "snapshot": dashboard.read_bytes(), "mode": 0o755},
    ]
    monkeypatch.setattr(replace_hermes, "discover_services", lambda old_root, home, runner: (services, False))
    runner = FakeRunner()
    opts = ReplaceOptions(
        old_install=ws.old, hermes_home=ws.home, source=ws.source,
        backup_dir=ws.tmp_path / "backups", runner=runner, yes=True,
        include_desktop=True, skip_browser=True, skip_computer_use=True,
    )
    plan = prepare_replacement(opts)
    result = execute_replacement(opts, plan)

    assert result["ok"] and result["new_commit"] == ws.source_head
    assert result["old_commit"] == ws.old_head
    assert result["services"] == [gateway.name, dashboard.name]
    assert result["services_started"] == 1
    assert _git(ws.old, "rev-parse", "HEAD").strip() == ws.source_head
    assert (ws.old / "new.txt").read_text(encoding="utf-8") == "new checkout\n"
    assert not (ws.old / "old.txt").exists()
    assert _git(ws.old, "config", "--get", "remote.origin.url").strip() == replace_hermes.EVA_REPO_URL
    assert (ws.home / ".env").read_text(encoding="utf-8") == "API_KEY=secret\n"
    assert (ws.home / "SOUL.md").read_text(encoding="utf-8") == "soul\n"
    assert (ws.home / "memories" / "note.md").exists()

    assert [call["stage"] for call in runner.installer_calls] == list(INSTALL_STAGES)
    for call in runner.installer_calls:
        assert call["env"]["HERMES_HOME"] == str(ws.home)
        assert call["env"][HANDOFF_PID_ENV] == str(os.getpid())
        assert call["pass_fds"], "installer stages must inherit the checkout lock fd"
        assert "--non-interactive" in call["argv"]
        assert "--include-desktop" in call["argv"] and "--skip-browser" in call["argv"]
        assert "--skip-computer-use" in call["argv"]
    assert runner.service_commands == [
        [str(gateway), "stop"], [str(dashboard), "stop"], [str(gateway), "start"],
    ]
    assert result["backup"] and Path(result["backup"]).is_file()
    manifest = json.loads(Path(result["manifest"]).read_text(encoding="utf-8"))
    assert manifest["new_commit"] == ws.source_head
    assert not plan["journal"].exists()
    assert not any(ws.tmp_path.glob(".old-hermes.eva-stage-*"))
    assert not any(ws.tmp_path.glob(".old-hermes.eva-quarantine-*"))
    assert not any(ws.tmp_path.glob(".old-hermes.eva-failed-*"))
    assert not (ws.home / ".hermes-update-in-progress").exists()
    with UpdateLock(path=ws.home / ".hermes-update-in-progress", install_root=ws.old) as lock:
        assert lock.acquire() is True


@pytest.mark.platforms("posix")
def test_execute_replacement_rolls_back_installer_failure_and_restores_services(tmp_path, monkeypatch, no_host_services):
    ws = _Workspace(tmp_path)
    service = tmp_path / "rc-service"
    service.write_text("#!/bin/sh\necho original\n", encoding="utf-8")
    os.chmod(service, 0o755)
    services = [{
        "kind": "rcd", "identifier": "hermes_gateway_test", "path": str(service),
        "profile": "default", "active": True, "enabled": True,
        "snapshot": service.read_bytes(), "mode": 0o755,
    }]
    monkeypatch.setattr(replace_hermes, "discover_services", lambda old_root, home, runner: (services, False))
    runner = FakeRunner(fail_stage="config", tamper_service=str(service))
    opts = ReplaceOptions(
        old_install=ws.old, hermes_home=ws.home, source=ws.source,
        backup_dir=ws.tmp_path / "backups", runner=runner, yes=True,
    )
    plan = prepare_replacement(opts)
    with pytest.raises(ReplaceError, match="installer stage 'config' failed"):
        execute_replacement(opts, plan)

    assert _git(ws.old, "rev-parse", "HEAD").strip() == ws.old_head
    assert (ws.old / "old.txt").exists() and not (ws.old / "new.txt").exists()
    assert service.read_bytes() == b"#!/bin/sh\necho original\n"
    assert (service.stat().st_mode & 0o777) == 0o755
    assert [call["stage"] for call in runner.installer_calls] == ["prerequisites", "venv", "python-deps", "config"]
    assert runner.service_commands[0] == [str(service), "stop"]
    assert [str(service), "start"] in runner.service_commands
    assert plan["journal"].exists() is False
    assert not any(ws.tmp_path.glob(".old-hermes.eva-stage-*"))
    assert not any(ws.tmp_path.glob(".old-hermes.eva-quarantine-*"))
    assert not any(ws.tmp_path.glob(".old-hermes.eva-failed-*"))
    backup = ws.tmp_path / "backups"
    assert list(backup.glob("eva-replace-*.tar.gz"))
    assert not (ws.home / ".hermes-update-in-progress").exists()


@pytest.mark.platforms("posix")
def test_execute_replacement_rolls_back_when_service_stop_fails(tmp_path, monkeypatch, no_host_services):
    ws = _Workspace(tmp_path)
    service = tmp_path / "rc-service"
    service.write_text("#!/bin/sh\necho original\n", encoding="utf-8")
    os.chmod(service, 0o755)
    services = [{
        "kind": "rcd", "identifier": "hermes_gateway_test", "path": str(service),
        "profile": "default", "active": True, "enabled": True,
        "snapshot": service.read_bytes(), "mode": 0o755,
    }]
    monkeypatch.setattr(replace_hermes, "discover_services", lambda old_root, home, runner: (services, False))
    runner = FakeRunner(fail_stop_once=True)
    opts = ReplaceOptions(
        old_install=ws.old, hermes_home=ws.home, source=ws.source,
        backup_dir=ws.tmp_path / "backups", runner=runner, yes=True,
    )
    plan = prepare_replacement(opts)
    with pytest.raises(ReplaceError, match="could not stop service"):
        execute_replacement(opts, plan)
    assert _git(ws.old, "rev-parse", "HEAD").strip() == ws.old_head
    assert (ws.old / "old.txt").exists()
    assert runner.installer_calls == []
    assert [str(service), "start"] in runner.service_commands
    assert not plan["journal"].exists()
    assert not (ws.home / ".hermes-update-in-progress").exists()


@pytest.mark.platforms("posix")
def test_execute_replacement_refuses_dry_run_and_live_update_marker(tmp_path, monkeypatch, no_host_services):
    ws = _Workspace(tmp_path)
    runner = FakeRunner()
    opts = ReplaceOptions(
        old_install=ws.old, hermes_home=ws.home, source=ws.source,
        backup_dir=ws.tmp_path / "backups", runner=runner, dry_run=True,
    )
    plan = prepare_replacement(opts)
    with pytest.raises(ReplaceError, match="dry-run plan cannot be executed"):
        execute_replacement(opts, plan)
    assert not plan["journal"].exists() and not opts.backup_dir.exists()

    opts.dry_run = False
    marker = ws.home / ".hermes-update-in-progress"
    blocker = subprocess.Popen(
        [sys.executable, "-c", "import sys; sys.stdin.buffer.read()"],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        marker.write_text(f"{blocker.pid}\n{int(time.time())}\n", encoding="utf-8")
        with pytest.raises(ReplaceError, match="another update holds the lock"):
            execute_replacement(opts, plan)
    finally:
        blocker.stdin.close()
        blocker.kill()
        blocker.wait()
        marker.unlink(missing_ok=True)
    assert _git(ws.old, "rev-parse", "HEAD").strip() == ws.old_head
    assert (ws.old / "old.txt").exists()
    assert not plan["journal"].exists()
    assert not any(ws.tmp_path.glob(".old-hermes.eva-stage-*"))


def test_switch_checkout_moves_lock_fd_and_releases_cleanly(tmp_path):
    marker = tmp_path / ".hermes-update-in-progress"
    old = tmp_path / "old"
    new = tmp_path / "new"
    (old / ".git").mkdir(parents=True)
    (new / ".git").mkdir(parents=True)
    lock = UpdateLock(path=marker, install_root=old)
    try:
        assert lock.acquire() is True
        old_fds = checkout_lock_fds(old)
        assert old_fds
        assert lock.switch_checkout(new) is True
        assert checkout_lock_fds(new) == old_fds
        assert update_lock.checkout_lock_path(new).exists()
    finally:
        lock.release()
    assert not marker.exists()
    assert checkout_lock_fds(new) == ()
    with UpdateLock(path=marker, install_root=new) as second:
        assert second.acquire() is True


def test_confirm_requires_yes_or_tty(monkeypatch):
    opts = ReplaceOptions(old_install=Path("/tmp/old"), hermes_home=Path("/tmp/home"), yes=True)
    assert _confirm(opts) is True
    opts.yes = False
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(isatty=lambda: False))
    with pytest.raises(ReplaceError, match="no terminal for confirmation"):
        _confirm(opts)
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda _prompt="": "n")
    assert _confirm(opts) is False
    monkeypatch.setattr("builtins.input", lambda _prompt="": "yes")
    assert _confirm(opts) is True


@pytest.mark.platforms("posix")
def test_main_dry_run_and_no_tty_refusal_do_not_mutate(tmp_path, monkeypatch, capsys, no_host_services):
    ws = _Workspace(tmp_path)
    monkeypatch.setattr(replace_hermes, "find_old_root_processes", lambda old_root, runner: [])
    base = [
        "--old-install", str(ws.old), "--hermes-home", str(ws.home),
        "--source", str(ws.source), "--backup-dir", str(ws.tmp_path / "backups"),
    ]
    assert main([*base, "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Eva replacement plan" in out and "Dry run only: nothing was changed." in out
    assert not (ws.tmp_path / "backups").exists()
    assert not (ws.home / replace_hermes._JOURNAL_NAME).exists()

    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(isatty=lambda: False))
    assert main(base) == 1
    err = capsys.readouterr().err
    assert "no terminal for confirmation" in err
    assert not (ws.tmp_path / "backups").exists()
    assert _git(ws.old, "rev-parse", "HEAD").strip() == ws.old_head


@pytest.mark.platforms("posix")
def test_default_migration_keeps_checkout_and_tracks_eva_main(tmp_path, no_host_services, monkeypatch):
    ws = _Workspace(tmp_path, origin_kind="https://github.com/NousResearch/hermes-agent.git")
    monkeypatch.setenv("HERMES_HOME", str(ws.home))
    old = ws.home / "hermes-agent"
    ws.old.rename(old)
    (ws.home / "profiles" / "work").mkdir(parents=True)
    (ws.home / "profiles" / "work" / "SOUL.md").write_text("custom")
    (ws.home / "state.db").write_bytes(b"conversation history")
    args = build_parser().parse_args(["--source", str(ws.source), "--yes"])
    opts = replace_hermes.options_from_args(args)
    opts.runner = FakeRunner()
    result = execute_replacement(opts, prepare_replacement(opts))
    assert _git(old, "symbolic-ref", "--short", "HEAD").strip() == "main"
    assert _git(old, "rev-parse", "--abbrev-ref", "@{upstream}").strip() == "origin/main"
    assert _git(old, "remote", "get-url", "origin").strip() == replace_hermes.EVA_REPO_URL
    previous = Path(result["previous_checkout"])
    assert _git(previous, "rev-parse", "HEAD").strip() == ws.old_head
    with tarfile.open(result["backup"]) as archive:
        assert archive.extractfile("profiles/work/SOUL.md").read() == b"custom"
        assert archive.extractfile("state.db").read() == b"conversation history"
        assert not any(p.startswith("hermes-agent/") for p in archive.getnames())
    with pytest.raises(ReplaceError, match="already.*Eva"):
        prepare_replacement(opts)


def test_migration_cli_preserves_symlink_guard_and_refuses_another_profiles_service(tmp_path, monkeypatch):
    ws = _Workspace(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(ws.old, target_is_directory=True)
    args = build_parser().parse_args(["--old-install", str(link), "--hermes-home", str(ws.home),
                                     "--source", str(ws.source)])
    with pytest.raises(ReplaceError, match="symlink"):
        prepare_replacement(replace_hermes.options_from_args(args))
    monkeypatch.setattr(replace_hermes, "discover_services", lambda *args: ([], True))
    with pytest.raises(ReplaceError, match="another data directory"):
        _prepare(ws, FakeRunner())
    assert not (ws.tmp_path / "backups").exists()


def test_migration_refuses_wrong_data_root_and_backup_inside_profiles(tmp_path, no_host_services):
    ws = _Workspace(tmp_path)
    empty = tmp_path / "empty"
    empty.mkdir()
    opts = ReplaceOptions(old_install=ws.old, hermes_home=empty, source=ws.source, runner=FakeRunner())
    with pytest.raises(ReplaceError, match="data root"):
        prepare_replacement(opts)
    opts.hermes_home = ws.home
    opts.backup_dir = ws.home / "profiles"
    with pytest.raises(ReplaceError, match="outside the data root"):
        prepare_replacement(opts)


def test_migration_rechecks_the_checkout_after_confirmation(tmp_path, no_host_services):
    ws = _Workspace(tmp_path)
    opts = ReplaceOptions(old_install=ws.old, hermes_home=ws.home, source=ws.source, runner=FakeRunner())
    plan = prepare_replacement(opts)
    (ws.old / "old.txt").write_text("new work")
    with pytest.raises(ReplaceError, match="uncommitted|dirty|changes"):
        execute_replacement(opts, plan)
    assert (ws.old / "old.txt").read_text() == "new work"
    assert not plan["journal"].exists()
    assert not plan["backup_dir"].exists()
