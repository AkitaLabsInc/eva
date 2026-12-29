"""VPN tooling for Eva as host steward: WireGuard and Tailscale detection, install, status and control.

Stdlib-only and side-effect-free at import. Every mutating operation runs argv arrays (never a shell),
validates interface/config/hostname inputs, and keeps secrets out of argv, output and logs. Package
managers install the latest available packages; when a provider has no package (or the install fails),
Eva falls back to building the Go module (``@latest``) when the Go toolchain is available.
"""

from __future__ import annotations

import configparser
import contextlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, Mapping, Sequence

PROVIDERS = ("wireguard", "tailscale")
_INTERFACE_RE = re.compile(r"^[A-Za-z0-9_=+.-]{1,15}$")
_HOSTNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_MAX_OUTPUT = 400
_MAX_STATUS_BYTES = 512 * 1024
# NetBSD has no `wg` cloner: wireguard-go owns a tun(4) device named tunN, addressed before it starts.
_NETBSD_TUN_RE = re.compile(r"^tun\d{1,3}$")
_NETBSD_TUN_LIMIT = 16
_NETBSD_WG_MTU = "1420"
_NETBSD_WG_WAIT_POLLS = 10
_NETBSD_WG_WAIT_INTERVAL = 0.5

# package manager -> (install argv prefix, {provider: packages})
_PACKAGE_MANAGERS: dict[str, tuple[tuple[str, ...], dict[str, tuple[str, ...]]]] = {
    "pkgin": (("pkgin", "-y", "install"), {
        "wireguard": ("wireguard-tools", "wireguard-go"),
        "tailscale": ("tailscale",),
    }),
    "pkg": (("pkg", "install", "-y"), {
        "wireguard": ("wireguard-tools", "wireguard-go"),
        "tailscale": ("tailscale",),
    }),
    "pkg_add": (("pkg_add",), {
        "wireguard": ("wireguard-tools", "wireguard-go"),
        "tailscale": ("tailscale",),
    }),
    "apt-get": (("apt-get", "install", "-y"), {
        "wireguard": ("wireguard-tools",),
        "tailscale": ("tailscale",),
    }),
    "dnf": (("dnf", "install", "-y"), {
        "wireguard": ("wireguard-tools",),
        "tailscale": ("tailscale",),
    }),
    "zypper": (("zypper", "--non-interactive", "install"), {
        "wireguard": ("wireguard-tools",),
        "tailscale": ("tailscale",),
    }),
    "apk": (("apk", "add"), {
        "wireguard": ("wireguard-tools", "wireguard-go"),
        "tailscale": ("tailscale",),
    }),
    "pacman": (("pacman", "-S", "--noconfirm", "--needed"), {
        "wireguard": ("wireguard-tools",),
        "tailscale": ("tailscale",),
    }),
    "brew": (("brew", "install"), {
        "wireguard": ("wireguard-tools",),
        "tailscale": ("tailscale",),
    }),
    "winget": (("winget", "install", "--accept-source-agreements", "--accept-package-agreements", "--silent"), {
        "wireguard": ("WireGuard.WireGuard",),
        "tailscale": ("tailscale.tailscale",),
    }),
    "choco": (("choco", "install", "-y"), {
        "wireguard": ("wireguard",),
        "tailscale": ("tailscale",),
    }),
}

# package manager -> optional pre-install refresh argv (keeps "latest version" real on apt/pkgin).
_REFRESH_COMMANDS: dict[str, tuple[str, ...]] = {
    "apt-get": ("apt-get", "update"),
    "pkgin": ("pkgin", "update"),
}

_GO_MODULES: dict[str, tuple[tuple[str, str], ...]] = {
    "wireguard": (("wireguard-go", "golang.zx2c4.com/wireguard/cmd/wireguard-go"),),
    "tailscale": (
        ("tailscaled", "tailscale.com/cmd/tailscaled"),
        ("tailscale", "tailscale.com/cmd/tailscale"),
    ),
}


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""


@dataclass(frozen=True)
class CommandRunner:
    """Map argv to a ``CommandResult``; injectable for tests."""

    fn: Callable[..., CommandResult]

    def __call__(
        self,
        argv: Sequence[str],
        *,
        timeout: float = 60,
        env: Mapping[str, str] | None = None,
        input_text: str | None = None,
    ) -> CommandResult:
        return self.fn(list(argv), timeout=timeout, env=env, input_text=input_text)


def default_runner(
    argv: Sequence[str],
    *,
    timeout: float = 60,
    env: Mapping[str, str] | None = None,
    input_text: str | None = None,
) -> CommandResult:
    merged_env = None
    if env:
        merged_env = dict(os.environ)
        merged_env.update(env)
    try:
        proc = subprocess.run(
            list(argv),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            input=input_text,
            env=merged_env,
            stdin=None if input_text is not None else subprocess.DEVNULL,
            check=False,
        )
        return CommandResult(proc.returncode, proc.stdout or "", proc.stderr or "")
    except FileNotFoundError as exc:
        return CommandResult(127, "", str(exc))
    except subprocess.TimeoutExpired as exc:
        return CommandResult(124, "", f"timed out after {timeout:g}s: {exc}")


def _run(
    argv: Sequence[str],
    *,
    runner: CommandRunner | Callable[..., CommandResult] | None = None,
    timeout: float = 60,
    env: Mapping[str, str] | None = None,
    input_text: str | None = None,
) -> CommandResult:
    if runner is None:
        return default_runner(argv, timeout=timeout, env=env, input_text=input_text)
    return runner(argv, timeout=timeout, env=env, input_text=input_text)  # type: ignore[call-arg]


def _clean(value: str | None, limit: int = _MAX_OUTPUT) -> str:
    text = "".join(ch for ch in str(value or "") if ch >= " " or ch in "\n\t")
    text = text.strip()
    return text[:limit]


def _validate_interface(interface: str) -> str:
    if not _INTERFACE_RE.fullmatch(str(interface or "")):
        raise ValueError("invalid WireGuard interface name")
    return interface


def _validate_hostname(hostname: str) -> str:
    if not _HOSTNAME_RE.fullmatch(str(hostname or "")):
        raise ValueError("invalid Tailscale hostname")
    return hostname


def _privilege_prefix(
    *,
    runner: Callable[..., CommandResult] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    euid: int | None = None,
    dry_run: bool = False,
) -> tuple[str, ...] | None:
    """Return an argv prefix for privileged operations, or None when escalation is unavailable."""
    if os.name == "nt":
        return ()
    if euid is None:
        euid = os.geteuid() if hasattr(os, "geteuid") else 1
    if euid == 0:
        return ()
    sudo = which("sudo")
    if not sudo:
        return None
    if dry_run:
        return ("sudo", "-n")
    probe = _run((sudo, "-n", "true"), runner=runner, timeout=5)
    return ("sudo", "-n") if probe.returncode == 0 else None


def _go_bin_dir(euid: int | None) -> Path:
    if euid == 0:
        return Path("/usr/local/bin")
    return Path.home() / ".local" / "bin"


def _go_install(
    provider: str,
    *,
    runner: Callable[..., CommandResult] | None,
    which: Callable[[str], str | None],
    euid: int | None,
    dry_run: bool,
) -> list[str]:
    """Install a provider's Go modules to the system or user bin dir; returns human log lines."""
    lines: list[str] = []
    go = which("go")
    if not go:
        lines.append(f"{provider}: Go toolchain unavailable for module build")
        return lines
    bin_dir = _go_bin_dir(euid)
    for binary, module in _GO_MODULES.get(provider, ()):
        command = ["env", f"GOBIN={bin_dir}", go, "install", f"{module}@latest"]
        if dry_run:
            lines.append("would run: " + " ".join(command))
            continue
        result = _run(command, runner=runner, timeout=600)
        if result.returncode != 0:
            lines.append(f"{provider}: module build failed for {binary}: {_clean(result.stderr or result.stdout)}")
            return lines
        lines.append(f"{provider}: built {binary} -> {bin_dir / binary}")
    return lines


def detect_package_manager(which: Callable[[str], str | None] = shutil.which) -> str | None:
    for manager in ("pkgin", "pkg", "pkg_add", "apt-get", "dnf", "zypper", "apk", "pacman", "brew", "winget", "choco"):
        if which(manager):
            return manager
    return None


def install_tools(
    providers: Sequence[str] = PROVIDERS,
    *,
    runner: Callable[..., CommandResult] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    euid: int | None = None,
    dry_run: bool = False,
    compile_fallback: bool = True,
) -> dict:
    """Install the latest WireGuard and/or Tailscale tooling.

    Uses the host's package manager first, then compiles Go modules (``@latest``) when a provider has
    no package or the package manager is unavailable. Never raises for a missing/unsupported host;
    reports per-provider status and sanitized command output.
    """
    selected = list(PROVIDERS) if "all" in providers else list(dict.fromkeys(providers))
    for provider in selected:
        if provider not in PROVIDERS:
            raise ValueError(f"unknown VPN provider: {provider}")
    manager = detect_package_manager(which)
    results: dict[str, dict] = {}
    for provider in selected:
        entry: dict = {"ok": False, "manager": manager, "compiled": False, "commands": [], "messages": []}
        results[provider] = entry
        if manager and manager in _PACKAGE_MANAGERS:
            prefix, packages = _PACKAGE_MANAGERS[manager]
            priv = _privilege_prefix(runner=runner, which=which, euid=euid, dry_run=dry_run)
            if priv is None:
                entry["messages"].append("root or passwordless sudo is required to install packages")
            else:
                refresh = _REFRESH_COMMANDS.get(manager)
                commands = []
                if refresh:
                    commands.append([*priv, *refresh])
                commands.append([*priv, *prefix, *packages[provider]])
                entry["commands"] = [" ".join(cmd) for cmd in commands]
                if dry_run:
                    entry["ok"] = True
                    entry["messages"].append("dry run: package install not executed")
                else:
                    ok = True
                    for cmd in commands:
                        result = _run(cmd, runner=runner, timeout=300)
                        if result.returncode != 0:
                            ok = False
                            entry["messages"].append(_clean(result.stderr or result.stdout) or f"{cmd[0]} failed")
                            break
                    if ok:
                        entry["ok"] = True
                        entry["messages"].append(f"installed with {manager}")
        if not entry["ok"] and compile_fallback:
            lines = _go_install(provider, runner=runner, which=which, euid=euid, dry_run=dry_run)
            entry["messages"].extend(lines)
            entry["commands"].extend(line.removeprefix("would run: ") for line in lines if line.startswith("would run:"))
            entry["compiled"] = any("built " in line for line in lines)
            if (dry_run and any("would run:" in line for line in lines)) or entry["compiled"]:
                entry["ok"] = True
            elif not entry["messages"]:
                entry["messages"].append("no package manager or Go toolchain available")
        if not entry["ok"] and manager is None and not any("Go" in m for m in entry["messages"]):
            entry["messages"].append("no supported package manager found; install wireguard-tools/tailscale manually")
        entry["messages"] = [_clean(m, 240) for m in entry["messages"]]
    return {"manager": manager, "providers": results}


def _safe_json(text: str) -> dict | None:
    if len(text) > _MAX_STATUS_BYTES:
        return None
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _wireguard_interfaces(
    which: Callable[[str], str | None],
    runner: Callable[..., CommandResult] | None,
) -> tuple[list[str], str | None]:
    wg = which("wg")
    if not wg:
        return [], None
    result = _run((wg, "show", "interfaces"), runner=runner, timeout=10)
    if result.returncode == 0:
        return [_validate_interface(name) for name in result.stdout.split() if _INTERFACE_RE.fullmatch(name)], None
    dump = _run((wg, "show", "all", "dump"), runner=runner, timeout=10)
    if dump.returncode != 0:
        return [], _clean(dump.stderr or result.stderr, 160) or "wg query failed"
    names: list[str] = []
    for line in dump.stdout.splitlines():
        name = line.split("\t", 1)[0].strip()
        if _INTERFACE_RE.fullmatch(name) and name not in names:
            names.append(name)
    return names, None


def _tailscale_status(
    which: Callable[[str], str | None],
    runner: Callable[..., CommandResult] | None,
) -> dict:
    binary = which("tailscale")
    info: dict = {
        "installed": bool(binary),
        "backend_state": "unavailable",
        "online": False,
        "hostname": "",
        "dns_name": "",
        "ips": [],
        "version": "",
    }
    if not binary:
        return info
    version = _run((binary, "version"), runner=runner, timeout=5)
    if version.returncode == 0 and version.stdout.strip():
        info["version"] = _clean(version.stdout.splitlines()[0], 80)
    result = _run((binary, "status", "--json"), runner=runner, timeout=10)
    if result.returncode != 0:
        info["backend_state"] = "stopped"
        info["error"] = _clean(result.stderr or result.stdout, 160) or "tailscale status failed"
        return info
    data = _safe_json(result.stdout)
    if data is None:
        info["backend_state"] = "unparseable"
        info["error"] = "tailscale status returned invalid JSON"
        return info
    info["backend_state"] = _clean(str(data.get("BackendState") or "unknown"), 40)
    self_node = data.get("Self") if isinstance(data.get("Self"), dict) else {}
    info["online"] = bool(self_node.get("Online"))
    info["hostname"] = _clean(str(self_node.get("HostName") or ""), 120)
    info["dns_name"] = _clean(str(self_node.get("DNSName") or ""), 200)
    ips = self_node.get("TailscaleIPs")
    if isinstance(ips, list):
        info["ips"] = [_clean(str(ip), 64) for ip in ips[:8] if isinstance(ip, str)]
    return info


def collect_status(
    *,
    runner: Callable[..., CommandResult] | None = None,
    which: Callable[[str], str | None] = shutil.which,
) -> dict:
    """Read-only host VPN status; never includes private keys or auth keys."""
    wg_bins = {name: bool(which(name)) for name in ("wg", "wg-quick", "wireguard-go")}
    interfaces, wg_error = _wireguard_interfaces(which, runner)
    wireguard: dict = {
        "installed": any(wg_bins.values()),
        "tools": wg_bins,
        "interfaces": interfaces,
        "interface_count": len(interfaces),
    }
    if wg_error:
        wireguard["error"] = wg_error
    return {"wireguard": wireguard, "tailscale": _tailscale_status(which, runner)}


def _read_wireguard_config(path: Path) -> dict:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read(path, encoding="utf-8")
    except (OSError, configparser.Error) as exc:
        raise ValueError(f"cannot read WireGuard config: {_clean(str(exc), 160)}") from exc
    if not parser.has_section("Interface"):
        raise ValueError("WireGuard config is missing [Interface]")
    interface = {k.lower(): v for k, v in parser.items("Interface")}
    addresses = [part.strip() for part in re.split(r"[,\s]+", interface.get("address", "")) if part.strip()]
    return {"interface": interface, "addresses": addresses, "peer_count": sum(1 for s in parser.sections() if s.lower() == "peer")}


def _strip_address_lines(path: Path) -> str:
    """Config text for ``wg setconf`` with Address lines removed (kept out of kernel config)."""
    lines = []
    skip = False
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            skip = False
        if stripped.lower().startswith("address") and "=" in line and not skip:
            continue
        lines.append(line)
    return "\n".join(lines) + "\n"


def _has_loose_permissions(path: Path) -> bool:
    if os.name == "nt":
        return False
    try:
        return bool(path.stat().st_mode & 0o077)
    except OSError:
        return False


@contextlib.contextmanager
def _stripped_config_file(cfg: Path, *, dry_run: bool) -> Iterator[str]:
    """Yield a 0600 temp copy of ``cfg`` without Address lines, for ``wg setconf``."""
    if dry_run:
        yield "<temporary config>"
        return
    fd, name = tempfile.mkstemp(prefix="eva-wg-", suffix=".conf")
    temp_path = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(_strip_address_lines(cfg))
        yield str(temp_path)
    finally:
        try:
            temp_path.unlink()
        except OSError:
            pass


def _wireguard_go_daemons(runner: Callable[..., CommandResult] | None) -> list[tuple[int, str]]:
    """``(pid, tun)`` for each running ``wireguard-go`` daemon; empty when ``ps`` cannot tell."""
    proc = _run(("ps", "-ax", "-o", "pid,command"), runner=runner, timeout=10)
    if proc.returncode != 0:
        return []
    daemons: list[tuple[int, str]] = []
    for line in proc.stdout.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) != 2 or not parts[0].isdigit():
            continue
        argv = parts[1].split()
        if not argv or Path(argv[0]).name != "wireguard-go":
            continue
        tun = next((token for token in argv[1:] if not token.startswith("-")), "")
        daemons.append((int(parts[0]), tun))
    return daemons


def _netbsd_tun_addresses(runner: Callable[..., CommandResult] | None) -> dict[str, set[str]]:
    """Map each NetBSD interface to its addresses from read-only ``ifconfig -a``."""
    proc = _run(("ifconfig", "-a"), runner=runner, timeout=10)
    if proc.returncode != 0:
        return {}
    addresses: dict[str, set[str]] = {}
    current = ""
    for line in proc.stdout.splitlines():
        if line[:1].strip():
            current = line.split(":", 1)[0].strip()
            addresses.setdefault(current, set())
            continue
        fields = line.split()
        if current and len(fields) >= 2 and fields[0] in ("inet", "inet6"):
            addresses[current].add(fields[1].split("/", 1)[0].split("->", 1)[0])
    return addresses


def _config_addresses(cfg: Path) -> set[str]:
    try:
        return {addr.split("/", 1)[0] for addr in _read_wireguard_config(cfg)["addresses"]}
    except ValueError:
        return set()


def _netbsd_down_target(
    interface: str,
    cfg: Path,
    runner: Callable[..., CommandResult] | None,
    daemons: Sequence[tuple[int, str]],
) -> str:
    """Resolve which tun device a ``wireguard_down`` call means."""
    if _NETBSD_TUN_RE.fullmatch(interface):
        return interface
    addresses = _config_addresses(cfg) if cfg.is_file() else set()
    if addresses:
        for name, found in _netbsd_tun_addresses(runner).items():
            if addresses & found:
                return name
    return daemons[0][1] if len(daemons) == 1 else ""


def _netbsd_wireguard_up(
    *,
    interface: str,
    cfg: Path,
    parsed: dict,
    wg: str,
    priv: tuple[str, ...],
    result: dict,
    runner: Callable[..., CommandResult] | None,
    which: Callable[[str], str | None],
    dry_run: bool,
) -> dict:
    """Bring up one WireGuard link on NetBSD: address a tun(4) device, then hand it to wireguard-go."""
    wireguard_go = which("wireguard-go")
    if not wireguard_go:
        result["messages"].append("wireguard-go is needed for WireGuard on NetBSD (no wg(4) cloner): pkgin install wireguard-go")
        return result
    if not parsed["addresses"]:
        result["messages"].append("WireGuard config needs an Address: a NetBSD tun device carries no traffic until addressed")
        return result
    candidates = [interface] if _NETBSD_TUN_RE.fullmatch(interface) else [
        f"tun{index}" for index in range(_NETBSD_TUN_LIMIT)
    ]
    tun = candidates[0]
    if dry_run:
        result["commands"].append(" ".join([*priv, "ifconfig", tun, "create"]))
        result["messages"].append("NetBSD names WireGuard links tunN; bring-up takes the first free device")
    else:
        tun = ""
        not_free = ""
        for candidate in candidates:
            create = [*priv, "ifconfig", candidate, "create"]
            result["commands"].append(" ".join(create))
            proc = _run(create, runner=runner, timeout=30)
            if proc.returncode == 0:
                tun = candidate
                break
            not_free = _clean(proc.stderr or proc.stdout, 160)
        if not tun:
            result["messages"].append(not_free or "no free tun device: every tun candidate is in use")
            return result
    commands: list[list[str]] = [[*priv, "ifconfig", tun, "mtu", _NETBSD_WG_MTU]]
    for index, addr in enumerate(parsed["addresses"]):
        family = "inet6" if ":" in addr else "inet"
        argv = [*priv, "ifconfig", tun, family, addr]
        if index == 0:
            argv.append("up")
        commands.append(argv)
    commands.append([*priv, wireguard_go, tun])
    with _stripped_config_file(cfg, dry_run=dry_run) as setconf_source:
        commands.append([*priv, wg, "setconf", tun, setconf_source])
        result["commands"].extend(" ".join(cmd) for cmd in commands)
        if dry_run:
            result["ok"] = True
            return result
        for cmd in commands:
            proc = _run(cmd, runner=runner, timeout=60)
            if proc.returncode != 0:
                result["messages"].append(_clean(proc.stderr or proc.stdout) or f"{cmd[0]} failed")
                return result
    result["ok"] = True
    return result


def _netbsd_wireguard_down(
    *,
    interface: str,
    cfg: Path,
    priv: tuple[str, ...],
    result: dict,
    runner: Callable[..., CommandResult] | None,
    dry_run: bool,
) -> dict:
    """Stop wireguard-go before destroying its tun: destroying a held tun panics NetBSD."""
    daemons = _wireguard_go_daemons(runner)
    tun = _netbsd_down_target(interface, cfg, runner, daemons)
    if not tun:
        result["messages"].append(f"no WireGuard link found for {interface}")
        return result
    pids = [pid for pid, name in daemons if name == tun]
    kill_error = ""
    commands = [[*priv, "kill", "-TERM", str(pid)] for pid in pids]
    commands.append([*priv, "ifconfig", tun, "destroy"])
    result["commands"].extend(" ".join(cmd) for cmd in commands)
    if dry_run:
        result["ok"] = True
        return result
    for pid in pids:
        proc = _run([*priv, "kill", "-TERM", str(pid)], runner=runner, timeout=15)
        if proc.returncode != 0:
            kill_error = _clean(proc.stderr or proc.stdout, 160)
    for poll in range(_NETBSD_WG_WAIT_POLLS):
        if not any(name == tun for _pid, name in _wireguard_go_daemons(runner)):
            break
        if poll + 1 == _NETBSD_WG_WAIT_POLLS:
            detail = f" ({kill_error})" if kill_error else ""
            result["messages"].append(
                f"wireguard-go on {tun} did not exit{detail}; leaving the device up rather than destroying it"
            )
            return result
        time.sleep(_NETBSD_WG_WAIT_INTERVAL)
    proc = _run([*priv, "ifconfig", tun, "destroy"], runner=runner, timeout=30)
    result["ok"] = proc.returncode == 0
    if not result["ok"]:
        result["messages"].append(_clean(proc.stderr or proc.stdout) or "WireGuard teardown failed")
    return result


def wireguard_up(
    *,
    interface: str = "wg0",
    config: str = "",
    runner: Callable[..., CommandResult] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    euid: int | None = None,
    dry_run: bool = False,
) -> dict:
    _validate_interface(interface)
    cfg = Path(config).expanduser() if config else Path("/etc/wireguard") / f"{interface}.conf"
    result: dict = {"ok": False, "provider": "wireguard", "interface": interface, "config": str(cfg), "commands": [], "messages": []}
    if not cfg.is_file():
        result["messages"].append(f"WireGuard config not found: {cfg}")
        return result
    if _has_loose_permissions(cfg):
        result["messages"].append("warning: config file is group/world readable; chmod 600 it to protect private keys")
    priv = _privilege_prefix(runner=runner, which=which, euid=euid, dry_run=dry_run)
    if priv is None:
        result["messages"].append("root or passwordless sudo is required to bring up WireGuard")
        return result
    wg_quick = which("wg-quick")
    if wg_quick:
        cmd = [*priv, wg_quick, "up", str(cfg)]
        result["commands"].append(" ".join(cmd))
        if dry_run:
            result["ok"] = True
            return result
        proc = _run(cmd, runner=runner, timeout=60)
        result["ok"] = proc.returncode == 0
        if not result["ok"]:
            result["messages"].append(_clean(proc.stderr or proc.stdout) or "wg-quick up failed")
        return result
    wg = which("wg")
    if not wg:
        result["messages"].append("wireguard-tools (wg/wg-quick) is not installed")
        return result
    try:
        parsed = _read_wireguard_config(cfg)
    except ValueError as exc:
        result["messages"].append(str(exc))
        return result
    if sys_platform() == "netbsd":
        return _netbsd_wireguard_up(
            interface=interface, cfg=cfg, parsed=parsed, wg=wg, priv=priv, result=result,
            runner=runner, which=which, dry_run=dry_run,
        )
    with _stripped_config_file(cfg, dry_run=dry_run) as setconf_source:
        commands: list[list[str]] = []
        if sys_platform() in ("freebsd", "openbsd"):
            commands.append([*priv, "ifconfig", interface, "create"])
            commands.append([*priv, wg, "setconf", interface, setconf_source])
            for addr in parsed["addresses"]:
                family = "inet6" if ":" in addr else "inet"
                commands.append([*priv, "ifconfig", interface, family, addr, "up"])
        elif sys_platform() == "linux":
            commands.append([*priv, "ip", "link", "add", "dev", interface, "type", "wireguard"])
            commands.append([*priv, wg, "setconf", interface, setconf_source])
            for addr in parsed["addresses"]:
                commands.append([*priv, "ip", "address", "add", addr, "dev", interface])
            commands.append([*priv, "ip", "link", "set", interface, "up"])
        else:
            result["messages"].append("native WireGuard setup needs wg-quick on this platform")
            return result
        result["commands"].extend(" ".join(cmd) for cmd in commands)
        if dry_run:
            result["ok"] = True
            return result
        for cmd in commands:
            proc = _run(cmd, runner=runner, timeout=60)
            if proc.returncode != 0:
                result["messages"].append(_clean(proc.stderr or proc.stdout) or f"{cmd[0]} failed")
                return result
        result["ok"] = True
        return result


def wireguard_down(
    *,
    interface: str = "wg0",
    config: str = "",
    runner: Callable[..., CommandResult] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    euid: int | None = None,
    dry_run: bool = False,
) -> dict:
    _validate_interface(interface)
    cfg = Path(config).expanduser() if config else Path("/etc/wireguard") / f"{interface}.conf"
    result: dict = {"ok": False, "provider": "wireguard", "interface": interface, "commands": [], "messages": []}
    priv = _privilege_prefix(runner=runner, which=which, euid=euid, dry_run=dry_run)
    if priv is None:
        result["messages"].append("root or passwordless sudo is required to stop WireGuard")
        return result
    wg_quick = which("wg-quick")
    if wg_quick and cfg.is_file():
        cmd = [*priv, wg_quick, "down", str(cfg)]
    elif sys_platform() == "netbsd":
        return _netbsd_wireguard_down(
            interface=interface, cfg=cfg, priv=priv, result=result, runner=runner, dry_run=dry_run,
        )
    elif sys_platform() in ("freebsd", "openbsd"):
        cmd = [*priv, "ifconfig", interface, "destroy"]
    elif sys_platform() == "linux":
        cmd = [*priv, "ip", "link", "del", "dev", interface]
    else:
        result["messages"].append("no supported way to tear down this WireGuard interface")
        return result
    result["commands"].append(" ".join(cmd))
    if dry_run:
        result["ok"] = True
        return result
    proc = _run(cmd, runner=runner, timeout=60)
    result["ok"] = proc.returncode == 0
    if not result["ok"]:
        result["messages"].append(_clean(proc.stderr or proc.stdout) or "WireGuard teardown failed")
    return result


def _ensure_tailscaled(
    *,
    runner: Callable[..., CommandResult] | None,
    which: Callable[[str], str | None],
    euid: int | None,
    dry_run: bool,
) -> list[str]:
    binary = which("tailscale")
    if not binary:
        return ["tailscale is not installed"]
    probe = _run((binary, "status", "--json"), runner=runner, timeout=8)
    if probe.returncode == 0:
        return []
    priv = _privilege_prefix(runner=runner, which=which, euid=euid, dry_run=dry_run)
    commands: list[tuple[str, ...]] = []
    platform = sys_platform()
    if platform == "linux" and which("systemctl"):
        commands.append((*((priv or ())), "systemctl", "start", "tailscaled"))
    elif platform in ("netbsd", "freebsd", "openbsd"):
        if Path("/etc/rc.d/tailscaled").exists() or which("service"):
            commands.append((*((priv or ())), "service", "tailscaled", "start"))
    if not commands:
        return ["tailscaled is not running; start the Tailscale service on this host"]
    if priv is None:
        return ["root or passwordless sudo is required to start tailscaled"]
    if dry_run:
        return ["would run: " + " ".join(cmd) for cmd in commands]
    notes = []
    for cmd in commands:
        proc = _run(cmd, runner=runner, timeout=45)
        if proc.returncode != 0:
            notes.append(_clean(proc.stderr or proc.stdout) or "could not start tailscaled")
    return notes


def tailscale_up(
    *,
    hostname: str = "",
    accept_routes: bool = False,
    runner: Callable[..., CommandResult] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    euid: int | None = None,
    dry_run: bool = False,
    auth_key: str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict:
    result: dict = {"ok": False, "provider": "tailscale", "commands": [], "messages": []}
    binary = which("tailscale")
    if not binary:
        result["messages"].append("tailscale is not installed")
        return result
    if hostname:
        _validate_hostname(hostname)
    notes = _ensure_tailscaled(runner=runner, which=which, euid=euid, dry_run=dry_run)
    result["messages"].extend(notes)
    priv = _privilege_prefix(runner=runner, which=which, euid=euid, dry_run=dry_run)
    argv = [*(priv or ()), binary, "up"]
    if hostname:
        argv.append(f"--hostname={hostname}")
    if accept_routes:
        argv.append("--accept-routes")
    key = auth_key or (env or {}).get("TAILSCALE_AUTHKEY") or os.environ.get("TAILSCALE_AUTHKEY") or os.environ.get("TS_AUTHKEY")
    run_env: dict[str, str] = {}
    if key:
        run_env["TS_AUTHKEY"] = key
        if priv and priv[0].endswith("sudo"):
            # Keep the key out of argv while allowing sudo to pass it to tailscale.
            argv = [*priv, "--preserve-env=TS_AUTHKEY", *argv[len(priv):]]
    result["commands"].append(" ".join(argv) + (" [TS_AUTHKEY redacted]" if key else ""))
    if dry_run:
        result["ok"] = True
        return result
    proc = _run(argv, runner=runner, timeout=45, env=run_env or None)
    result["ok"] = proc.returncode == 0
    if not result["ok"]:
        result["messages"].append(_clean(proc.stderr or proc.stdout) or "tailscale up failed (login or daemon may be required)")
    return result


def tailscale_down(
    *,
    runner: Callable[..., CommandResult] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    euid: int | None = None,
    dry_run: bool = False,
) -> dict:
    result: dict = {"ok": False, "provider": "tailscale", "commands": [], "messages": []}
    binary = which("tailscale")
    if not binary:
        result["messages"].append("tailscale is not installed")
        return result
    priv = _privilege_prefix(runner=runner, which=which, euid=euid, dry_run=dry_run)
    argv = [*(priv or ()), binary, "down"]
    result["commands"].append(" ".join(argv))
    if dry_run:
        result["ok"] = True
        return result
    proc = _run(argv, runner=runner, timeout=30)
    result["ok"] = proc.returncode == 0
    if not result["ok"]:
        result["messages"].append(_clean(proc.stderr or proc.stdout) or "tailscale down failed")
    return result


def sys_platform() -> str:
    """Indirection so tests can exercise platform command selection without faking ``sys.platform``."""
    import sys

    return "netbsd" if sys.platform.startswith("netbsd") else sys.platform
