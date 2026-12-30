---
title: "EvaOS on NetBSD"
description: "Set up Eva on a dedicated NetBSD host, verify the boot path and monitor the hardware between conversations."
---

# EvaOS on NetBSD

EvaOS is Akita Labs’ integrated edition of Eva on stock NetBSD. Install it on a dedicated host or a virtual machine. NetBSD supplies the kernel, drivers, base system and operating system updates. Eva supplies the gateway, monitoring, incident history and optional recovery. There is no separate OS image to flash.

On Linux and FreeBSD, `eva host` reports live machine vitals. EvaOS also connects those readings to the NetBSD boot sequence, a two-minute sampling schedule and a local journal. If a service disappears while nobody is chatting, Eva can show when it stopped and whether a later check confirmed recovery.

## Choose your hardware

[Akita Labs Inc.](https://www.akitalabs.ca/) provides Eva on several hardware configurations, including **1U rackmount servers**. Size RAM around the models and simultaneous sessions you expect. Budget separate space for model files, the profile, backups, crash dumps and temporary copies used during analysis.

On a VM, the guest sees the devices exposed by the hypervisor. A server with supported sensor drivers can report temperatures and fan speeds. Missing sensors appear as unavailable. A missing reading tells you nothing about the physical server’s temperature.

## Start with a working gateway

On an existing EvaOS system, use the appliance profile and jump to [verification](#verify-the-installation). For a new machine, start with the [native NetBSD requirements](../getting-started/installation.md#freebsd-and-netbsd) and a trusted Eva checkout. Install the NetBSD `daemonize` package for the gateway. Prepare these paths before installing the monitor.

| Dedicated host layout | Purpose |
| --- | --- |
| `/srv` | Mounted data volume available before savecore and Eva start |
| `/srv/eva-agent` | Recommended location of the Akita Labs checkout |
| `/srv/eva-home` | Private, root-owned Eva profile containing the host journal |
| `/root/.local/bin/eva` | Working launcher for that checkout |
| `/srv/crash` | Private crash archive managed by the installer |

Select the profile before installing Eva or setting up the gateway. Use the [installation stages](../getting-started/installation.md#freebsd-and-netbsd) from the checkout. Keep the checkout, launcher, profile and parent directories root-owned and protected from other writers. On a **new dedicated root installation** run the following from the administrator shell.

```sh
export HERMES_HOME=/srv/eva-home
export PATH="/root/.local/bin:$PATH"
cd /srv/eva-agent
eva setup
eva config set security.root_access_acknowledged true
eva gateway install --system --run-as-user root --start-now
eva gateway service-status --json
```

The root role gives Eva full operating system access. The acknowledgement records this choice. It grants no permission by itself. For an existing appliance with a saved environment, load it first so the shell and the service select the same profile and dependencies. Keep a recovery login available. Decide who may use the gateway before connecting remote clients.

The optional [appliance baseline](../getting-started/installation.md#netbsd-appliance-baseline) is a separate image-building tool. Review its firewall, SSH and package changes separately. The monitor installer leaves these settings alone.

## Preview and install

From the checkout, review the intended service order, monitoring policy and root schedule.

```sh
sh scripts/netbsd_body.sh --plan
```

To examine generated files without touching the running system, use an empty staging directory. These commands also work from a POSIX development machine.

```sh
stage=$(mktemp -d)
sh scripts/netbsd_body.sh --root "$stage"
sh scripts/netbsd_body.sh --root "$stage" --check
```

Choose one policy. Use the **same options** for preview, installation and drift checks. Reinstalling without an option turns that feature off.

| Policy | Options | Behaviour |
| --- | --- | --- |
| Observe | none | Record the boot, samples, incidents and changes locally |
| Recover services | `--heal` | Allow a bounded start of an absent, enabled, eligible service |
| Send summaries | `--inbox` | Queue a tool-free summary through Eva’s scheduler using the selected model |
| Recover and report | `--heal --inbox` | Enable both features |

For local observation only, install with `sh scripts/netbsd_body.sh`. To enable both optional features, use the following sequence instead. Model calls for Inbox summaries may incur charges.

```sh
sh scripts/netbsd_body.sh --plan --heal --inbox
sh scripts/netbsd_body.sh --heal --inbox
sh scripts/netbsd_body.sh --check --heal --inbox
```

The installer writes `/etc/rc.d/eva_body` and two overrides in `/etc/rc.conf.d`, configures compressed savecore output and adds one entry to root’s crontab. It starts the monitor with a boot check. It leaves the running gateway and existing crash files in place. It refuses to replace an unmanaged service or override.

## Verify the installation

```sh
eva host check
eva host check --json
eva host --json
eva host history --limit 3 --json
```

`eva host check` is a read-only commissioning check for the dedicated layout. Exit status 0 means the checks passed. A report with `ready: false` exits 1. Inspect `checks` for the affected entries and advice. Each entry has a status of `ok`, `attention` or `unavailable`. A required check that cannot be read prevents a ready result. A regular NetBSD workstation can use `eva host` without meeting the appliance requirements.

| Check | Evidence |
| --- | --- |
| Installation | Selected profile, mounted volume, launcher, managed overrides and monitor marker |
| Startup and scheduling | [rcorder](https://man.netbsd.org/rcorder.8) places Eva after LOGIN, savecore and installed workers, ahead of cron. Cron runs and the managed entry occurs once. |
| Runtime | Current profile’s gateway, enabled workers, applicable local HTTP endpoints, NPF filtering and Pulse when enabled |
| Continuity | A sample from this boot less than six minutes old, no outstanding body incidents and no observed hardware threshold crossings |
| Crash preservation | [Dump device](https://man.netbsd.org/swapctl.8), panic setting, [savecore](https://man.netbsd.org/savecore.8) policy and a private archive with free space above its reserve |

Repeat the history check after two scheduled samples. Confirm timestamps advance. The normal two-minute freshness indicator is stricter than the six-minute commissioning grace period. A passing archive check does not guarantee a complete dump will fit. Review available space against the expected dump size before relying on it.

## Read the hardware

The same hardware report appears under `hardware` in the check, `body.hardware` in the live report and `samples[].hardware` in new journal samples. Older samples remain readable.

| Field | Source and interpretation |
| --- | --- |
| `disks` | `hw.disknames` from NetBSD sysctl. The journal records device additions and removals, including wedges. A device name alone cannot identify a failed drive. |
| `links` | [ifconfig](https://man.netbsd.org/ifconfig.8) carrier changes for enabled broadcast interfaces. The report omits addresses. An active link alone cannot verify Internet access. |
| `files` | [pstat](https://man.netbsd.org/pstat.8) reports the system-wide open file count and limit. |
| `inodes_pct` | Free and total filesystem inodes on `/` and `/srv`, converted to percent used. A filesystem can run out of inodes with free space left. |
| `environment` | [envstat](https://man.netbsd.org/envstat.8) supplies valid temperatures in Celsius and fan speeds in RPM by driver and sensor index. |

The monitor records link changes locally. File table, inode and temperature alerts use [separate opening and clearing thresholds](./netbsd-body.md#what-triggers-a-response). A missing sensor cannot close an alert. A later valid reading from the same sensor can. The monitor never changes fan speeds, remounts filesystems or alters network settings.

## Recover or roll back

- **Pause for maintenance.** Run `/etc/rc.d/eva_body stop`. Cron leaves the monitor idle until `/etc/rc.d/eva_body start`. Coordinate any gateway restart separately.
- **Restore settings.** Before changing an existing installation or root schedule, the installer copies prior managed files and the root crontab into a private, dated directory under `/var/backups/evaos`. Compare the saved files to the current versions. Restore only the affected files with their original ownership and modes. Merge the previous job from `root.crontab` with `crontab -e` so unrelated schedule changes survive. Keep the backup private.
- **Retire the monitor.** Follow the [service removal steps](./netbsd-body.md#install-on-the-appliance). Review savecore separately and keep the archive. Avoid deleting a dump before analysis.
- **Verify the result.** After a policy change, run the installer’s `--check` with the selected options and repeat `eva host check`. Review the next scheduled sample. Use the [journal and crash guide](./netbsd-body.md) for recovery limits, offline analysis and workstation sync.
