"""Summarise EvaOS installation and liveness checks without starting a service or recording a sample."""
from __future__ import annotations

from hermes_cli.body import monitor

_CHECKS = {
    "profile": "Select the dedicated /srv/eva-home profile.",
    "storage": "Check that /srv is a mounted volume.",
    "launcher": "Check the appliance launcher at /root/.local/bin/eva.",
    "monitor": "Review the managed /etc/rc.conf.d/eva_body settings.",
    "order": "Check rcorder for savecore, LOGIN and Eva workers before eva_body, then cron.",
    "cron": "Check /etc/rc.d/cron status.",
    "schedule": "Check root's crontab for exactly one managed two-minute sample.",
    "sampling": "Check /etc/rc.d/eva_body status and the run marker.",
    "dump_device": "Verify the crash dump device with swapctl -z.",
    "dump_on_panic": "Inspect sysctl kern.dump_on_panic.",
    "savecore": "Check the managed savecore settings for /srv/crash.",
    "archive": "Check ownership, mode 0700 and free space above /srv/crash/minfree.",
    "freshness": "Look for a sample from this boot less than six minutes old.",
    "watchdog": "Check /etc/rc.d/eva_body status. Preview eva host setup if the watchdog is missing.",
    "gateway": "Inspect eva gateway status for this profile.",
    "workers": "Check each enabled Eva worker with eva host.",
    "listeners": "Inspect the enabled dashboard and web workspace on loopback.",
    "filtering": "Review NPF status with npfctl show.",
    "blocklist_hook": "Check the live blocklistd ruleset with npfctl show.",
    "firewall_policy": "Compare npfctl validate /etc/npf.conf with the loaded rules.",
    "pulse": "Check the enabled Pulse service and its local vitals endpoint.",
    "pressure": "Inspect temperatures, inode use and the open file table with eva host.",
    "journaling": "Enable FFS metadata journaling on / and /srv: add log to the fstab options and run mount -u -o rw,log PATH.",
    "incidents": "Review outstanding alerts with eva host history.",
}


def report(body: dict, gateway: str, probes: dict, installation: dict) -> dict:
    services = body["services"]
    worker = services.get(gateway, {})
    age = body.get("sample_age_seconds")
    boot = body.get("boot")
    current = boot is not None and (body.get("last_sample") or {}).get("boot") == boot
    readings = monitor.hardware_readings(body["hardware"])
    pressure = [value < threshold for value, threshold, _ in readings.values() if value is not None]
    unlogged = monitor.unlogged_mounts(body["hardware"])
    journaling = None if unlogged is None else not unlogged
    results = {
        **installation,
        "freshness": current and age is not None and 0 <= age < 360,
        "gateway": worker.get("enabled") is True and worker.get("status") == "running",
        "workers": all(row.get("enabled") is False or
                       (row.get("enabled") is True and row.get("status") == "running")
                       for row in services.values()),
        "filtering": body["npf"]["state"] == "active",
        "pressure": all(pressure) if pressure else None,
        "journaling": journaling,
        "incidents": not body["active"],
    }
    if guard := body["npf"].get("guard"):
        results.update(blocklist_hook=guard["hook"], firewall_policy=guard["policy_match"])
    if probes:
        results["listeners"] = all(probes.values())
    if services.get("pulse", {}).get("enabled") is True:
        results["pulse"] = body.get("pulse") is not None
    if "watch" in body:
        watch = body["watch"]
        results["watchdog"] = (watch.get("status") == "fresh" and watch.get("cpu_pct") is not None
                               and watch.get("memory_pct") is not None and not watch.get("active"))
    checks = {key: {"status": {True: "ok", False: "attention", None: "unavailable"}[value],
                    "advice": None if value else _CHECKS[key]} for key, value in results.items()}
    return {"ready": all(results.values()), "checks": checks, "hardware": body["hardware"],
            "attention": [key for key, value in results.items() if value is False],
            "unavailable": [key for key, value in results.items() if value is None],
            "sample_age_seconds": age, "active": sorted(body["active"])}


def hardware_lines(hardware: dict) -> list[str]:
    files = hardware.get("files")
    capacity = f"{files['used']} / {files['limit']} ({files['percent']}%)" if files else "unavailable"
    sensors = hardware.get("environment") or {}
    temps = list(sensors.get("temperature_c", {}).values())
    fans = list(sensors.get("fans_rpm", {}).values())
    links = ", ".join(f"{name} {status}" for name, status in (hardware.get("links") or {}).items())
    inodes = ", ".join(f"{path} {use}%" for path, use in hardware.get("inodes_pct", {}).items() if use is not None)
    environment = [
        "  Hottest sensor   " + (f"{max(temps):g} C" if temps else "unavailable"),
        "  Fans             " + (", ".join(f"{rpm:g} RPM" for rpm in fans) or "unavailable"),
    ]
    if hardware.get("environment_status") == "no_drivers":
        environment = ["  Environment      No drivers registered for temperature or fan readings"]
    return [
        f"  Disks            {', '.join(hardware.get('disks') or []) or 'unavailable'}",
        f"  Inodes used      {inodes or 'unavailable'}",
        f"  Open files       {capacity}",
        f"  Links            {links or 'unavailable'}",
        *environment,
    ]


def render(result: dict) -> list[str]:
    label = "ready" if result["ready"] else "needs attention"
    lines = [f"◆ EvaOS on NetBSD — {label}"]
    for key, check in result["checks"].items():
        detail = f"  {check['advice']}" if check["advice"] else ""
        lines.append(f"  {key:<16} {check['status']}{detail}")
    return [*lines, "", "◆ Hardware", *hardware_lines(result["hardware"])]
