"""Profile-scoped FreeBSD and NetBSD rc.d gateway services."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import shlex
import stat
import subprocess
import tempfile

from hermes_constants import get_hermes_home
from hermes_platform.host.facts import is_root, os_family
from hermes_platform.resolver.bsd import service_daemon, service_directory, service_path

INSTALL_HINT = ("For rc.d startup, have an administrator run eva gateway install "
                "--run-as-user USER with this profile's HERMES_HOME.")

_SERVICE_PREFIX = "eva_gateway_"
_LEGACY_SERVICE_PREFIX = "hermes_gateway_"


class ServiceError(RuntimeError):
    """A service operation that cannot safely proceed."""


def _managed(body: str, *, brand: str = "Eva") -> str:
    digest = hashlib.sha256(body.encode()).hexdigest()
    return f"#!/bin/sh\n# {brand} gateway rc.d {digest}\n{body}"


def _read(path: Path) -> str | None:
    """Return the verified body so callers can compare settings across the rename."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022:
        data = path.read_text(encoding="utf-8-sig")
        body = data.partition("\n")[2].partition("\n")[2]
        if _managed(body) == data:
            return body
        # Both headers shipped under the old service name, including in rc.conf.d.
        if path.name.startswith(_LEGACY_SERVICE_PREFIX) and _managed(body, brand="Hermes") == data:
            return body
    raise ServiceError(f"Refusing to manage a foreign or edited file at {path}")


def _publish(path: Path, body: str, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as tmp:
        stage = Path(tmp.name)
        try:
            tmp.write(_managed(body))
            tmp.flush()
            stage.chmod(mode)
            stage.replace(path)
        finally:
            stage.unlink(missing_ok=True)


def _require_admin() -> None:
    if not is_root():
        raise ServiceError("rc.d service changes require an administrator. Run as root with the same HERMES_HOME.")


def _check_root_path(path: Path) -> None:
    for item in (path, *path.parents):
        info = item.stat()
        if info.st_uid != 0 or info.st_mode & 0o022:
            raise ServiceError(f"A root gateway requires a root-owned path protected from other writers: {item}")


# NetBSD's pkgsrc daemonize detaches but does not supervise. Keep one stable,
# rc.subr-verifiable process and forward shutdown to the child we started.
_NETBSD_SUPERVISOR = """
if [ "${1:-}" = supervise ]; then
    stopping=no
    trap 'stopping=yes; if [ -n "$child" ]; then kill -TERM "$child" 2>/dev/null; fi' TERM INT
    while [ "$stopping" = no ]; do
        gateway_run &
        child=$!
        wait "$child"
        result=$?
        if [ "$stopping" = yes ]; then
            wait "$child" 2>/dev/null
            exit 0
        fi
        child=
        [ "$result" = 78 ] && exit 78
        sleep 5
    done
    exit 0
fi
"""


@dataclass(frozen=True)
class Service:
    home: Path
    script: Path
    config: Path
    run_dir: Path = Path("/var/run")

    @property
    def name(self) -> str:
        return self.script.name

    @property
    def pidfile(self) -> Path:
        return self.run_dir / f"{self.name}.pid"

    def installed(self) -> bool:
        return _read(self.script) is not None

    def enabled(self) -> bool:
        return self.installed() and _read(self.config) == f"{self.name}_enable=YES\n"

    def running(self, timeout: float = 5) -> bool:
        return self.installed() and subprocess.run(
            [str(self.script), "onestatus"], timeout=timeout, capture_output=True, check=False,
        ).returncode == 0

    def render(self, launcher: Path, account: str, login_home: str) -> str:
        env = ["env", "-i", f"PATH={service_path()}", f"HOME={login_home}", f"USER={account}",
               f"LOGNAME={account}", "LANG=en_US.UTF-8", f"HERMES_HOME={self.home}"]
        if runtime := os.environ.get("HERMES_RUNTIME_DIR"):
            env.append(f"HERMES_RUNTIME_DIR={Path(runtime).resolve()}")
        argv = [*env, str(launcher), "gateway", "run", "--external-supervisor"]
        if any("\n" in arg or "\r" in arg for arg in argv):
            raise ServiceError("rc.d service arguments must be single-line values")
        daemon = str(service_daemon())
        pidfile = str(self.pidfile)
        if os_family() == "freebsd":
            setup = f"command={daemon}"
            config = 'load_rc_config "$name"'
            start = shlex.join([daemon, "-f", "-R", "5", "-P", pidfile, "-u", account, *argv])
            # daemon -P creates a root-only supervisor PID even with a wider umask.
            # rc.subr needs to read it for onestatus. Keep control with root.
            if account != "root":
                start += f''' || return $?
    chgrp "$(id -g {shlex.quote(account)})" "$pidfile" && chmod 0640 "$pidfile"'''
        else:
            setup = f"""gateway_run() {{ exec {shlex.join(argv)}; }}
{_NETBSD_SUPERVISOR}
command={self.script}
command_interpreter=/bin/sh"""
            # NetBSD's load_rc_config aborts the shell on a private rc.conf. Explicit
            # one* actions already set the enable flag, so owners can still query status.
            config = """case "$1" in
    one*) if [ -r /etc/rc.conf ]; then load_rc_config "$name"; fi ;;
    *) load_rc_config "$name" ;;
esac"""
            start = shlex.join([daemon, "-p", pidfile, "-u", account, str(self.script), "supervise"])
        return f"""# PROVIDE: {self.name}
# REQUIRE: LOGIN
# KEYWORD: shutdown

export PATH={service_path()}
{setup}
. /etc/rc.subr
name={self.name}
rcvar={self.name}_enable
pidfile={shlex.quote(pidfile)}
start_cmd=eva_start

eva_start() {{
    if [ -n "$rc_pid" ]; then
        echo "$name is already running"
        return 0
    fi
    cd / || return 1
    umask 077
    {start}
}}

{config}
run_rc_command "$1"
"""

    def install(self, root: Path, *, run_as_user: str | None = None, start: bool = False,
                enable: bool = True, force: bool = False) -> None:
        import pwd

        _require_admin()
        migrate_legacy_service(self.home)
        launcher = root / ".hermes/bin/hermes"
        if not os.access(launcher, os.X_OK):
            raise ServiceError(f"Complete the Eva source installation first. Missing launcher at {launcher}")
        if not os.access(service_daemon(), os.X_OK):
            raise ServiceError(f"Missing {service_daemon()}. Install the daemonize package on NetBSD.")
        owner = self.home.stat().st_uid
        try:
            user = pwd.getpwnam(run_as_user) if run_as_user else pwd.getpwuid(owner)
        except KeyError as exc:
            raise ServiceError("Unknown gateway service account") from exc
        if user.pw_uid != owner:
            raise ServiceError(f"The selected account must own HERMES_HOME ({self.home})")
        if owner == 0:
            if run_as_user != "root":
                raise ServiceError("A root gateway requires an explicit --run-as-user root and a dedicated root-owned home.")
            _check_root_path(self.home)
            _check_root_path(launcher)
            if launcher.resolve() != launcher:
                _check_root_path(launcher.resolve())
            if runtime := os.environ.get("HERMES_RUNTIME_DIR"):
                _check_root_path(Path(runtime).resolve())
        body = self.render(launcher, user.pw_name, user.pw_dir)
        previous = _read(self.script)
        _read(self.config)
        changed = previous is not None and previous != body
        if changed and not force:
            raise ServiceError("The installed gateway differs. Review the service, then use --force to replace it.")
        if changed and self.running():
            raise ServiceError("Stop the installed gateway before replacing it.")
        _publish(self.script, body, 0o755)
        self.set_enabled(enable)
        print(f"Installed {self.script} for {user.pw_name} (boot start {'on' if enable else 'off'})")
        if start:
            self.action("start")

    def set_enabled(self, enable: bool) -> None:
        _require_admin()
        _read(self.config)
        _publish(self.config, f"{self.name}_enable={'YES' if enable else 'NO'}\n", 0o644)

    def action(self, verb: str) -> None:
        if verb == "status":
            print(f"rc.d {self.name} (boot start {'on' if self.enabled() else 'off'})")
        else:
            _require_admin()
        if not self.installed():
            raise ServiceError("No rc.d gateway installed for this home. Run eva gateway install as administrator.")
        if verb == "uninstall":
            _read(self.config)
            if self.running():
                self.action("stop")
            self.config.unlink(missing_ok=True)
            self.script.unlink()
            print(f"Removed {self.script}")
            return
        if verb == "stop" and not self.running():
            return
        if verb not in {"start", "stop", "restart", "status"}:
            raise ValueError(verb)
        result = subprocess.run([str(self.script), "one" + verb], timeout=120, check=False)
        if result.returncode and verb != "status":
            raise ServiceError(f"rc.d {verb} failed for {self.name} (exit {result.returncode})")


def service(home: Path | None = None) -> Service:
    # The caller and service account can have different default homes. Bind
    # both invocations to the same absolute profile, including custom roots.
    home = (home or get_hermes_home()).resolve()
    name = _service_name(home)
    return Service(home, service_directory() / name, Path("/etc/rc.conf.d") / name)


def _service_name(home: Path, prefix: str = _SERVICE_PREFIX) -> str:
    return prefix + hashlib.sha256(os.fsencode(home)).hexdigest()[:16]


def _legacy_service(current: Service) -> Service:
    name = _service_name(current.home, _LEGACY_SERVICE_PREFIX)
    return Service(current.home, current.script.with_name(name), current.config.with_name(name),
                   run_dir=current.run_dir)


def installed_service(home: Path | None = None) -> Service:
    """The service to operate on: the Eva one, or a pre-rebrand install awaiting migration."""
    current = service(home)
    if current.installed():
        return current
    legacy = _legacy_service(current)
    return legacy if legacy.installed() else current


def _rename_rc_conf(path: Path, old: str, new: str) -> None:
    """Carry an ``<old>_enable=`` line in /etc/rc.conf over to the renamed service."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return
    if f"{old}_enable" in text:
        path.write_text(text.replace(f"{old}_enable", f"{new}_enable"), encoding="utf-8")


def _migrate_service(legacy: Service, current: Service) -> dict:
    """Move ``legacy``'s rc.d script, enable file and pid file onto ``current``'s name."""
    body = _read(legacy.script)
    if body is None:
        return {"ok": True, "renamed": False}
    enabled, was_running = legacy.enabled(), legacy.running()
    if was_running:
        legacy.action("stop")
    new_body = body.replace(legacy.name, current.name).replace("hermes_start", "eva_start")
    _publish(current.script, new_body, 0o755)
    legacy.script.unlink()
    if legacy.config.exists() and _read(legacy.config) is not None:
        legacy.config.unlink()
    _rename_rc_conf(Path("/etc/rc.conf"), legacy.name, current.name)
    if enabled:
        current.set_enabled(True)
    legacy.pidfile.unlink(missing_ok=True)
    if was_running:
        current.action("start")
    return {"ok": True, "renamed": True}


def migrate_legacy_service(home: Path | None = None) -> dict:
    """Rename a pre-rebrand ``hermes_gateway_<digest>`` rc.d service to ``eva_gateway_<digest>``.

    The name is user-visible in ``eva gateway status``, ``/etc/rc.d`` and ``rc.conf.d``,
    so an existing install is carried over instead of keeping the retired name. Writes to
    the system service directories, so an unprivileged caller is a no-op.
    """
    home = (home or get_hermes_home()).resolve()
    current = service(home)
    legacy = _legacy_service(current)
    if current.script.exists() or not legacy.script.exists():
        return {"ok": True, "renamed": False}
    if not is_root():
        return {"ok": True, "renamed": False, "deferred": "requires an administrator"}
    return _migrate_service(legacy, current)


def disable_boot_start() -> None:
    unit = installed_service()
    if unit.installed():
        unit.set_enabled(False)
