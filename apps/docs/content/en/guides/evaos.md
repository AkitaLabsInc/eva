---
title: "EvaOS on NetBSD"
description: "Set up Eva on a dedicated NetBSD host, verify the boot path and monitor the hardware between conversations."
---

# EvaOS on NetBSD

EvaOS is Akita Labs’ integrated edition of Eva on stock NetBSD. Install it on a dedicated host or a virtual machine. NetBSD supplies the kernel, drivers, base system and operating system updates. Eva supplies the gateway, monitoring, incident history and optional recovery. There is no separate OS image to flash.

On Linux and FreeBSD, `eva host` reports live machine vitals. EvaOS also connects those readings to the NetBSD boot sequence, a two-minute sampling schedule and a local journal. If a service disappears while nobody is chatting, Eva can show when it stopped and whether a later check confirmed recovery.

## Choose your hardware

[Akita Labs Inc.](https://www.akitalabs.ca/) provides Eva on several hardware configurations, including **1U rackmount servers**. Size RAM around the models and simultaneous sessions you expect. Budget separate space for model files, the profile, backups, crash dumps and temporary copies used during analysis.

On a VM, the guest sees the devices exposed by the hypervisor. A server with supported sensor drivers can report temperatures and fan speeds. If `envstat` reports no registered drivers, `eva host` explains why the readings are missing. A missing reading tells you nothing about the physical server’s temperature.

## Install from a USB drive

For a physical machine that has no operating system yet, install NetBSD from a USB stick first,
then provision EvaOS on the installed system.

1. Write the NetBSD 11.1 amd64 install image to a USB stick. This erases the stick.

   ```sh
   # Linux
   gunzip -c NetBSD-11.1-amd64-install.img.gz | sudo dd of=/dev/sdX bs=4M conv=fsync status=progress
   # macOS, with the raw device node
   gunzip -c NetBSD-11.1-amd64-install.img.gz | sudo dd of=/dev/rdiskN bs=4m
   ```

   `scripts/evaos_usb.sh --device /dev/sdX` does the same: it downloads the image from the
   release's `images/` directory, verifies its SHA512, refuses a mounted device, and writes it
   once `--yes` is passed (`--image PATH` uses a local copy instead).

2. Boot the target machine from the stick. In the guided `sysinst` installer choose the GPT
   disk label, the whole disk, and the `base`, `etc`, `comp` and `modules` sets. Set a root
   password and reboot.

3. On the installed system, as root, fetch and run the provisioning script:

   ```sh
   ftp -o /root/evaos_install.sh https://raw.githubusercontent.com/AkitaLabsInc/eva/main/scripts/evaos_install.sh
   sh /root/evaos_install.sh
   ```

   The script installs the native packages, clones Eva into `/srv/eva-agent`, installs with
   `HERMES_HOME=/srv/eva-home`, applies the standalone host profile, installs the gateway
   system service and the EvaOS monitor, and runs `eva host check`. `--dry-run` prints the plan
   without changing anything. `--appliance` also applies the
   [appliance baseline](../getting-started/installation.md#netbsd-appliance-baseline), and
   `--ui-bundle PATH` unpacks a portable UI bundle built on Linux.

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
```

The root role gives Eva full operating system access. The acknowledgement records this choice. It grants no permission by itself. For an existing appliance with a saved environment, load it first so the shell and the service select the same profile and dependencies. Keep a recovery login available. Decide who may use the gateway before connecting remote clients.

The optional [appliance baseline](../getting-started/installation.md#netbsd-appliance-baseline) is a separate image-building tool. Review its firewall, SSH and package changes separately. The monitor installer leaves these settings alone.

## Preview and install

The live installer registers the appliance gateway under `/etc/rc.d` and starts it when missing. It preserves a saved decline and an existing service. At boot NetBSD starts the gateway after the `LOGIN` milestone, before the body monitor and cron. Nobody needs to sign in. Neither the gateway nor the monitor waits for Tor.

To enable a previously declined service explicitly, use `eva gateway install --system --run-as-user root --start-now` with the appliance profile selected. After installation, `eva gateway service-status --json` should show `installed` and `enabled` as true.

On a prepared appliance, select `/srv/eva-home` and run setup as root. The preview shows the installed policy, gateway boot setting and any changes to the monitor, schedule or crash archive. On an existing machine, leaving out `--policy` preserves the current choices. A new machine starts in observation mode.

```sh
eva host setup
eva host setup --apply
eva host check
```

Choose a policy only when changing how Eva responds. Preview it first and include the same option on the apply command.

| `--policy` | What Eva does |
| --- | --- |
| `observe` | Record the boot, samples, incidents and changes locally |
| `heal` | Also allow a bounded start of an absent, enabled, eligible service |
| `inbox` | Queue a tool-free summary through Eva’s scheduler using the selected model |
| `both` | Enable service recovery and Inbox summaries |

```sh
eva host setup --policy both
eva host setup --policy both --apply
eva host setup --json
```

Inbox summaries may incur provider charges. With `--json`, `changes` lists the items identified before installation. A second preview should return an empty list. `verified` covers the managed configuration. Use `eva host check` for live health. An unchanged installation leaves the files and services alone, including a manually paused monitor. An unrecognized monitor policy needs local review.

To rehearse from a POSIX development checkout, use an empty staging directory. Staging skips gateway registration, Tor provisioning and all live service changes.

```sh
stage=$(mktemp -d)
eva host setup --stage "$stage" --policy heal --apply
eva host setup --stage "$stage" --json
```

Existing deployment scripts can still call the installer directly. The shell interface treats the supplied flags as the entire policy. A direct reinstall without flags turns off recovery and delivery. Keep the same flags for preview, installation and the drift check. The example enables both features.

```sh
sh scripts/netbsd_body.sh --plan --heal --inbox
sh scripts/netbsd_body.sh --heal --inbox
sh scripts/netbsd_body.sh --check --heal --inbox
```

The installer writes `/etc/rc.d/eva_body` and two overrides in `/etc/rc.conf.d`, configures compressed savecore output and adds one entry to root’s crontab. It publishes changed files individually by atomic rename. It checks for concurrent changes before replacing the schedule. It starts the monitor with a boot check and leaves the running gateway and existing crash files in place. It refuses to replace an unmanaged service or override.

## Tor on NetBSD

EvaOS provisions [pkgsrc Tor](https://cdn.netbsd.org/pub/pkgsrc/current/pkgsrc/net/tor/index.html) by default. If package installation fails or would replace existing packages, the installer warns and normal browsing still works. To add the client to an existing appliance, run `sh scripts/netbsd_tor.sh` as root from the checkout.

Use `eva config set browser.use_tor true` to opt in for this profile. Eva starts the stock client as the dedicated `tor` user when a new temporary Chromium session needs it. Check `/etc/rc.d/tor onestatus` and `sockstat -nl -p 9050` on the host. Eva leaves an existing service or custom configuration under administrator control. In that case start the client yourself before browsing.

**A direct connection can expose your public IP if Tor fails.** Read the [browser routing limits](../user-guide/features/browser.md#tor-for-local-browsing) before enabling it. Use `eva config set browser.use_tor false` to disable it for new browsers. The client can stay running for other profiles. To stop an unused EvaOS client, run `/etc/rc.d/tor onestop`. It stays off across reboots until needed.

## Verify the installation

```sh
eva host check
eva host check --json
eva host --json
eva host history --limit 3 --json
eva host watch --limit 10
eva host review
```

`eva host check` is a read-only commissioning check for the dedicated layout. Exit status 0 means the checks passed. A report with `ready: false` exits 1. Inspect `checks` for the affected entries and advice. Each entry has a status of `ok`, `attention` or `unavailable`. A required check that cannot be read prevents a ready result. A regular NetBSD workstation can use `eva host` without meeting the appliance requirements.

| Check | Evidence |
| --- | --- |
| Installation | Selected profile, mounted volume, launcher, managed overrides and monitor marker |
| Startup and scheduling | [rcorder](https://man.netbsd.org/rcorder.8) places Eva after LOGIN, savecore and installed workers, ahead of cron. Cron runs and the managed entry occurs once. |
| Runtime | Current profile’s gateway, enabled workers, applicable local HTTP endpoints, active NPF filtering, a live blocklistd hook, agreement with the validated policy and Pulse when enabled |
| Continuity | A sample from this boot less than six minutes old, a live watchdog heartbeat within 75 seconds, readable CPU and memory, no active pressure or body incidents and no observed hardware threshold crossings |
| Filesystem journaling | `mount` options for `/` and `/srv`. An ffs mount without `log` ([WAPBL](https://man.netbsd.org/wapbl.4)) opens an attention entry; other filesystem types are not applicable. An unreadable `mount` is unavailable. |
| Crash preservation | [Dump device](https://man.netbsd.org/swapctl.8), panic setting, [savecore](https://man.netbsd.org/savecore.8) policy and a private archive with free space above its reserve |

Repeat the history check after two scheduled samples. Confirm timestamps advance. The normal two-minute freshness indicator is stricter than the six-minute commissioning grace period. A passing archive check does not guarantee a complete dump will fit. Review available space against the expected dump size before relying on it.

## Upgrade an existing monitor

Run `eva host setup` to preview changes and `eva host setup --apply` to install the updated `eva_body` service. Omitting `--policy` preserves the existing choice. Check `/etc/rc.d/eva_body status` after startup, then run `eva host watch --limit 10`. Expect about five seconds of readings. The first scheduled sample writes the [daily review](./netbsd-body.md#daily-review).

If the heartbeat goes stale, the next scheduled sample attempts to start a missing worker. One writer owns the private stream. For a deliberate refresh after changing the watcher code, run `/etc/rc.d/eva_body restart` in a maintenance window. The web gateway and dashboard are separate services.

## Read the hardware

The same hardware report appears under `hardware` in the check, `body.hardware` in the live report and `samples[].hardware` in new journal samples. Older samples remain readable.

| Field | Source and interpretation |
| --- | --- |
| `disks` | `hw.disknames` from NetBSD sysctl. The journal records device additions and removals, including wedges. A device name alone cannot identify a failed drive. |
| `links` | [ifconfig](https://man.netbsd.org/ifconfig.8) carrier changes for enabled broadcast interfaces. The report omits addresses. An active link alone cannot verify Internet access. |
| `files` | [pstat](https://man.netbsd.org/pstat.8) reports the system-wide open file count and limit. |
| `inodes_pct` | Free and total filesystem inodes on `/` and `/srv`, converted to percent used. A filesystem can run out of inodes with free space left. |
| `mounts` | Filesystem type and whether [WAPBL](https://man.netbsd.org/wapbl.4) journaling (`log`) is active, for the monitored mounts `/` and `/srv` only. `null` when `mount` could not be read. |
| `environment` | [envstat](https://man.netbsd.org/envstat.8) supplies valid temperatures in Celsius and fan speeds in RPM by driver and sensor index. The value stays null without usable readings. |
| `environment_status` | `ok` means Eva read valid sensors. `no_drivers` means NetBSD explicitly reported no registered drivers. Other failures or empty readings appear as `unavailable`. |

The monitor records link changes locally. File table, inode and temperature alerts use [separate opening and clearing thresholds](./netbsd-body.md#what-triggers-a-response). A missing sensor cannot close an alert. A later valid reading from the same sensor can. The monitor never changes fan speeds, remounts filesystems or alters network settings.

## Maintain the appliance

Run `eva host maintain --json` for a local report. Check `sample_age_seconds` before interpreting recorded activity. `cached_update.checked_at` dates the most recent background update check. The report itself makes no network request. The [body journal](./netbsd-body.md#what-triggers-a-response) records automatic alert transitions and recovery outcomes between conversations.

For a specific task, omit `--apply` to preview it. Eva can run these commands from an authorized maintenance session. Applying a task requires root and the dedicated `/srv/eva-home` profile. A maintenance lock serializes changes while the two-minute monitor keeps sampling. Look in `eva host history` for the request and outcome. A request without a result calls for inspection before a retry.

```sh
eva host maintain --task alerts --sensitivity sensitive
eva host maintain --task alerts --sensitivity sensitive --apply
eva host maintain --task clean
eva host maintain --task restrict
eva host maintain --task update
```

| Task | What applying it does | What to check |
| --- | --- | --- |
| `alerts` | Saves `normal` or `sensitive` thresholds in private body state. | Check the next sample. Restore `normal` the same way. Both settings preserve open incidents and fixed safety limits. |
| `clean` | Runs the package manager’s regular unused-cache prune under `/srv/eva-home/cache/uv`. | Compare before and after byte counts with free space on `/srv`. Shared or hard-linked files can affect disk accounting. A large cache can still be in use. |
| `checkpoint` | Saves a quick profile snapshot and pins the clean source revision under `refs/evaos/checkpoints/`. | Record both IDs. The snapshot uses Eva’s normal retention policy. It covers critical profile state. Back up operating system files and other data separately. |
| `firewall` | Re-enables inspection with [npfctl start](https://man.netbsd.org/npfctl.8) if NPF is configured to run and its loaded rules match the validated file with the blocklistd hook. | No action when already active. Investigate drift at the console before rearming. |
| `restrict` | Closes the managed baseline’s inbound IPv4 echo and UDP 33434–33600 exceptions. Validates the change, saves a private copy and reloads NPF. | Ping and some traceroute checks can stop responding. SSH, DHCP, loopback, outbound rules and the blocklistd hook remain in place. |
| `packages` | Refreshes the configured [pkgin](https://pkgin.net/) index and checks the upgrade plan again. | Preview alone uses the existing index. Review `pkgin -n upgrade` locally for details. The task installs no packages. |
| `update` | Checks out a forward update through Eva’s updater with a checkpoint, full backup and deferred gateway restart. | Check the installed revision and `eva pm doctor`. Restart the gateway separately in a quiet window. |
| `gateway` | Requests a graceful restart of the idle, single-profile rc.d gateway when its code differs from the checkout. With `--when-idle`, `--apply` starts a detached waiter instead of refusing active work: it waits for an empty active-work list, then drains and verifies exactly as the immediate task does. | Looks for a new worker PID, the expected revision and an answering local web listener when enabled. A current gateway is left running. The waiter logs its outcome to the body journal and to `logs/gateway-idle-restart.log`. |

### Change firewall policy

Keep a recovery console available. Compare `eva host maintain --task restrict` with the expected use of ping and traceroute on this host. The task refuses foreign files, a missing management rule, inactive filtering, unresolved drift and active or unreadable blocklist entries. With `--apply` it writes a private `npf-*.conf` backup under the profile’s `body` directory. If the reload fails verification, Eva attempts to restore the previous file and reload it. Check both the file and the live rules if that fails.

Verify a fresh connection from the management host and run `eva host check`. To undo the restriction, compare the saved file with `/etc/npf.conf`, preserve intervening edits, validate the restored rules with `npfctl validate` and reload from the console. The appliance installer preserves the restriction on later runs. [NetBSD blocklistd](https://man.netbsd.org/blocklistd.8) continues to manage temporary blocks according to [local policy](https://man.netbsd.org/blocklistd.conf.5). Eva never turns a peer address from a log into a firewall command.

### Maintain Eva’s own code

Use the clean `main` checkout at `/srv/eva-agent`. Both the fetch and push URLs must point to `AkitaLabsInc/eva`. Preserve any pending work with [workstation sync](./netbsd-body.md#sync-the-workstation-github-and-netbsd). A checkpoint is useful before a local code change. Record the failing case, test the correction with `scripts/run_tests.sh`, run `python scripts/check`, review the diff and commit. A saved ref lets you compare with the prior code using `git diff REF HEAD`. Revert the specific change if verification fails.

The update preview contacts GitHub. Application requires verified fast-forward ancestry. The updater backs up the profile and updates dependencies. If the reported revision differs from the planned one, inspect the checkout before continuing. For a VM, check free space on the workstation volume holding the disk image as well as inside the guest.

Schedule `eva host maintain --task gateway --apply` from a separate administrator shell after jobs and conversations finish. Clients can briefly reconnect. The command refuses a busy, ambiguous or stale worker and never escalates to a forced kill. Recheck the web workspace, current logs and next scheduled body sample. Review [NetBSD packages and base system upgrades](./netbsd-body.md#preserve-the-stock-host) separately.

## Recover or roll back

- **Pause for maintenance.** Run `/etc/rc.d/eva_body stop`. Cron leaves the monitor idle until `/etc/rc.d/eva_body start`. Coordinate any gateway restart separately.
- **Restore settings.** Before changing an existing installation or root schedule, the installer copies prior managed files and the root crontab into a private, dated directory under `/var/backups/evaos`. Compare the saved files to the current versions. Restore only the affected files with their original ownership and modes. Merge the previous job from `root.crontab` with `crontab -e` so unrelated schedule changes survive. Keep the backup private.
- **Retire the monitor.** Follow the [service removal steps](./netbsd-body.md#install-on-the-appliance). Review savecore separately and keep the archive. Avoid deleting a dump before analysis.
- **Verify the result.** After a policy change, run the installer’s `--check` with the selected options and repeat `eva host check`. Review the next scheduled sample. Use the [journal and crash guide](./netbsd-body.md) for recovery limits, offline analysis and workstation sync.
- **Repair a corrupt root filesystem.** Kernel panics in the unlink path — `ffs_blkfree: bad size` or `ufs_inactive: dirty filesystem?` — point to a damaged FFS root, usually because `/` is mounted without metadata journaling. `mount` shows `/dev/dkN on / type ffs (local)` with no `log`, and `dumpfs /dev/rdkN` reports `wapbl version 0x0`. Save dated copies of `/etc/rc.conf` and `/etc/fstab`, add `fsck_flags="-f -y"` to `/etc/rc.conf` and reboot from the console: `/etc/rc.d/fsck_root` and `/etc/rc.d/fsck` then check every fstab pass entry before its filesystem is remounted. Read the report in `/var/run/rc.log` (rc-script output is not sent to `/var/log/messages`). After a clean boot, remove the flag and confirm read-only with `fsck_ffs -n /dev/rdkN`. Defer package transactions, big deletes and other unlink-heavy work until the check passes. To prevent recurrence, add `log` to the `/` options in `/etc/fstab` and apply it with `mount -u -o rw,log /` on a clean filesystem — [wapbl(4)](https://man.netbsd.org/wapbl.4) creates the journal on that remount. Confirm with `mount` (`(log, local)`) and `dumpfs` (`wapbl version 0x1`), and the next boot mounts `/` logged from `fstab`.
