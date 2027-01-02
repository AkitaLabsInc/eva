---
title: "EvaOS on NetBSD"
description: "Install NetBSD from USB, provision EvaOS locally or over SSH, and verify the gateway, host monitor and boot journal."
---

# EvaOS on NetBSD

EvaOS is Akita Labs’ integrated edition of Eva on stock NetBSD. Install it on a dedicated host or a virtual machine. NetBSD supplies the kernel, drivers, base system and operating system updates. Eva supplies the gateway, monitoring, incident history and optional recovery. You can build a NetBSD installer image that carries the EvaOS setup files.

On Linux, FreeBSD, Adamantium and NetBSD, [`eva host`](../reference/cli-commands.md#eva-host) shows live vitals, recent logs and changes recorded by the gateway. EvaOS adds a boot service, a two-minute sampling schedule and a local journal. If a service disappears while nobody is chatting, Eva can show when it stopped and whether a later check confirmed recovery.

- **Empty machine** — [install NetBSD from USB](#install-from-a-usb-drive) first.
- **NetBSD already installed** — provision EvaOS [at the console](#provision-an-installed-netbsd-host) or [over SSH](../getting-started/installation.md#evaos-over-ssh).
- **Eva already installed** — [check the profile and gateway](#start-with-a-working-gateway) before adding the monitor.
- **Existing appliance** — [check readiness](#verify-the-installation) or [upgrade the monitor](#upgrade-an-existing-monitor).

**EvaOS project direction** · Shaun Ollivierre, CEO of Akita Labs Inc. The integration centres on a practical test of autonomy. After a service restart, can the appliance independently confirm that the service is healthy again? The [body journal](./netbsd-body.md) records the evidence.

## Choose your hardware

[Akita Labs Inc.](https://www.akitalabs.ca/) provides Eva on several hardware configurations, including **1U rackmount servers**. Size RAM around the models and simultaneous sessions you expect. Budget separate space for model files, the profile, backups, crash dumps and temporary copies used during analysis.

On a VM, the guest sees the devices exposed by the hypervisor. A server with supported sensor drivers can report temperatures and fan speeds. If `envstat` reports no registered drivers, `eva host` explains why the readings are missing. A missing reading tells you nothing about the physical server’s temperature.

## Install from a USB drive

The USB boots the NetBSD installer. Build an image that carries Eva’s setup
files, or write a stock NetBSD image and fetch Eva later. In both cases,
install NetBSD on a separate disk first. Eva setup is a manual step after
you boot that disk.

### Build an EvaOS image

Use a **Linux workstation** with Git, Python 3.11 or later, `sfdisk`
(util-linux), mtools, curl and a SHA-512 utility. Allow about 4 GiB of free
space for the download, uncompressed image and temporary files. Run from
an Eva checkout as an ordinary user. The first command previews the build.
The second creates a new file.

```sh
sh scripts/evaos_usb.sh --output ./EvaOS.img
just evaos-image ./EvaOS.img
```

Without `just`, append `--yes` to the preview. The builder copies NetBSD’s
amd64 installer, checks the partition boundaries, adds `evaos/` to the EFI
partition and reads the files back before publishing the image. It leaves
the source and any existing output alone. Setup uses the installer committed
at `HEAD` and pins the checkout to that revision. Choose a commit available
on Akita Labs’ GitHub repository. Uncommitted changes are excluded.

To include all three interfaces, [build the portable UI](../getting-started/installation.md#build-and-use-the-tui-dashboard-and-desktop)
from the same clean checkout and give the image a fresh name.

```sh
just portable-ui
just evaos-image ./EvaOS-with-UI.img --ui-bundle ../eva-bsd-ui.tar.gz
```

Build a fresh archive after updating Eva, even if only a Market pin changed.
The web app embeds the catalog. The image builder checks the archive layout
and portable build receipts. Use a trusted archive from the same revision.
The installed machine still needs network access for Eva’s Git checkout and
native packages.

### Write and boot the USB drive

**Writing the image erases the entire USB drive.** Back up the drive, check
its device name and capacity, and unmount all partitions. On Linux, replace
`/dev/sdX` with the whole USB disk and use the filename you built. Run the
preview first and verify the target before the second command.

```sh
sh scripts/evaos_usb.sh --device /dev/sdX --image ./EvaOS.img
sudo sh scripts/evaos_usb.sh --device /dev/sdX --image ./EvaOS.img --yes
```

Omit `--image` to download the stock NetBSD 11.1 amd64 image. The helper
checks new and cached downloads against the [release SHA512 file](https://cdn.netbsd.org/pub/NetBSD/images/11.1/SHA512).
For a local `.img` or `.img.gz`, pass `--sha512 HEX` to check the exact input
bytes against a trusted digest. A modified EvaOS image has its own digest.
Without `--yes` the helper neither downloads nor writes.

On NetBSD/amd64, give the helper the whole block device, for example
`/dev/sd0d` for `sd0`. Check `dkctl sd0 listwedges` first. A mounted
partition can appear as `/dev/dkN` even when the disk is named `sd0`.

On macOS, unmount the USB drive and replace `/dev/rdiskN` with its raw
device. For an uncompressed image, run

```sh
sudo dd if=./EvaOS.img of=/dev/rdiskN bs=4m
sync
```

Boot the **target machine** from the stick. In `sysinst`, confirm the destination
disk before choosing a whole-disk GPT layout. This erases the selected disk.
Include the `base`, `etc`, `comp` and `modules` sets. For the dedicated layout,
plan a separate `/srv` volume and enable `log` on FFS mounts for `/` and `/srv`.
Set a hostname, configure networking and set a root password. Remove the
stick and boot from the installed disk.

### Run the setup files from the USB drive

For an image you built, reconnect the stick after booting the new system.
Review the [dedicated host settings](#provision-an-installed-netbsd-host)
before continuing. Identify the USB device and its EFI partition with
`sysctl hw.disknames` and `dkctl sd0 listwedges`. Replace `sd0` with the
USB disk and `dkN` below with **that disk’s EFI wedge**. As root, mount
the partition read-only and preview the setup.

```sh
mkdir -p /mnt/evausb
mount -t msdos -o ro /dev/dkN /mnt/evausb
cd /mnt/evausb/evaos
cat readme.txt
more install.sh
sh setup.sh --dry-run
```

Once the plan looks right, run `sh setup.sh` with the same options, then
[verify the installation](#verify-the-installation). For a stock image,
use the download instructions below.

## Provision an installed NetBSD host

Use this path on a fresh, dedicated machine. The installer runs Eva as root
and applies the [standalone profile](../getting-started/installation.md#dedicated-host-profile),
which automatically approves commands for local single queries and scheduled
jobs. For a regular user account, use the [native BSD installation](../getting-started/installation.md#freebsd-and-netbsd).

On the **NetBSD host**, confirm that `/srv` is mounted and that the native
package tools can reach a binary repository for the installed release and
architecture. The installer uses `pkg_add` for missing packages and honors
`PKG_PATH`. Its default is the [NetBSD binary package repository](https://www.netbsd.org/docs/pkgsrc/using.html)
for the host’s architecture and release.
As root, fetch the script, inspect it and preview the commands.

```sh
ftp -o /root/evaos_install.sh https://raw.githubusercontent.com/AkitaLabsInc/eva/main/scripts/evaos_install.sh
more /root/evaos_install.sh
sh /root/evaos_install.sh --dry-run
```

Keep the default checkout (`/srv/eva-agent`) and profile (`/srv/eva-home`).
Changing either path skips the monitor, optional baseline and readiness check.
Include any options in both the preview and the install.

| Option | Effect |
| --- | --- |
| `--provider ollama --model TAG` | Select a model already installed on this host. OpenRouter is the default. |
| `--ui-bundle PATH` | Extract a [portable UI archive](../getting-started/installation.md#build-and-use-the-tui-dashboard-and-desktop) copied from a Linux build of the same revision. |
| `--appliance` | Also apply the [appliance baseline](../getting-started/installation.md#netbsd-appliance-baseline). Review its SSH, firewall and package changes first. |

For the default installation, run

```sh
sh /root/evaos_install.sh
```

The script installs missing packages, fetches Eva, configures the profile,
starts the gateway service, records the root role and installs the monitor.
It runs `eva host check` and reports anything needing attention. For OpenRouter,
save `OPENROUTER_API_KEY` in `/srv/eva-home/.env` before chatting. Continue
with [verification](#verify-the-installation) to check the running system.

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

On the appliance, select the same profile as the service. Run these checks
after a local or remote installation and again after a reboot.

```sh
export HERMES_HOME=/srv/eva-home
export PATH="/root/.local/bin:$PATH"
eva gateway service-status --json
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

`eva host review` reads the saved daily report. To refresh the summary of
current readiness, open alerts and the last 24 hours of events, run
`eva host selfcheck`. It writes `body/selfcheck.md` in the appliance profile.
The first scheduled sample after a reboot refreshes a missing or pre-boot note.

If the verdict is `attention needed`, read **Readiness** for the affected checks,
sample age and next steps. The note separates disabled services from enabled
services that stopped. `eva host selfcheck --json` also returns the full `checks`
map and separate `attention` and `unavailable` lists. A missing measurement
means the check could not complete. The self-check never starts a service or
applies a repair.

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

### Restart the host

Use `eva host maintain --task gateway` to preview a gateway restart when only
the gateway needs new code. A [host reboot](../reference/cli-commands.md#eva-host)
interrupts every service on the machine. Schedule a maintenance window, check
for active work and keep console access available.

Self-reboot starts disabled. An operator can grant permission to the active
profile with `eva host reboot --allow` and withdraw it with `eva host reboot --revoke`.
The permission persists across restarts. Service recovery policies and
[Eva Swarm votes](../user-guide/messaging/a2a.md) do not grant it.

Once permitted, `eva host reboot --reason "planned maintenance"` requests
an **immediate** reboot. Eva refuses when the gateway reports active work and
records the request before invoking the system command. After reconnecting,
[verify the boot and services](#verify-the-installation). A journal entry
for the request alone cannot confirm a successful restart.

### Change firewall policy

Keep a recovery console available. Compare `eva host maintain --task restrict` with the expected use of ping and traceroute on this host. The task refuses foreign files, a missing management rule, inactive filtering, unresolved drift and active or unreadable blocklist entries. With `--apply` it writes a private `npf-*.conf` backup under the profile’s `body` directory. If the reload fails verification, Eva attempts to restore the previous file and reload it. Check both the file and the live rules if that fails.

Verify a fresh connection from the management host and run `eva host check`. To undo the restriction, compare the saved file with `/etc/npf.conf`, preserve intervening edits, validate the restored rules with `npfctl validate` and reload from the console. The appliance installer preserves the restriction on later runs. [NetBSD blocklistd](https://man.netbsd.org/blocklistd.8) continues to manage temporary blocks according to [local policy](https://man.netbsd.org/blocklistd.conf.5). Eva never turns a peer address from a log into a firewall command.

### Maintain Eva’s own code

Use the clean `main` checkout at `/srv/eva-agent`. Both the fetch and push URLs must point to `AkitaLabsInc/eva`. Preserve any pending work with [workstation sync](./netbsd-body.md#sync-the-workstation-github-and-netbsd). A checkpoint is useful before a local code change. Record the failing case, test the correction with `scripts/run_tests.sh`, run `python scripts/check`, review the diff and commit. A saved ref lets you compare with the prior code using `git diff REF HEAD`. Revert the specific change if verification fails.

The update preview contacts GitHub. Application requires verified fast-forward ancestry. The updater backs up the profile and updates dependencies. If the reported revision differs from the planned one, inspect the checkout before continuing. For a VM, check free space on the workstation volume holding the disk image as well as inside the guest.

Schedule `eva host maintain --task gateway --apply` from a separate administrator shell after jobs and conversations finish. Clients can briefly reconnect. The command refuses a busy, ambiguous or stale worker and never escalates to a forced kill. Recheck the web workspace, current logs and next scheduled body sample. Review [NetBSD packages and base system upgrades](./netbsd-body.md#preserve-the-stock-host) separately.

## Memory on the appliance

**Eva Echo** keeps a local history of saved decisions. Ask which launch date was in effect last Friday or when a filesystem setting changed. Eva can look up earlier versions without bringing them into normal recall.

The profile’s pinned `USER.md` and `MEMORY.md` still travel with each request. Echo stores additional notes in `memories/archive.db` using SQLite FTS5. It brings back up to three relevant excerpts per turn within 900 characters. Embeddings and reranking are off by default. Enabling either can send text to the endpoint you configure.

### Set up or refresh Echo

Fresh appliances use `scripts/evaos_memory.sh` to select `memory-archive`, install the maintenance scripts and schedule three local jobs. On an existing Echo appliance, run these commands from the updated checkout to refresh the copied scripts. Substitute your profile path if it differs. The installer keeps your existing evaluation questions and reuses the three scheduled jobs.

```sh
sh scripts/evaos_memory.sh --eva-home /srv/eva-home
sh scripts/evaos_memory.sh --eva-home /srv/eva-home --check
```

Restart the gateway when idle. For the provider alone, run `eva config set memory.provider memory-archive` in the desired profile and restart the gateway. See [Eva Echo](../user-guide/features/memory-providers.md#eva-echo) for dated lookups and how to switch providers.

The copied scripts recognise `EVA_HOME` and the legacy `HERMES_HOME`. If both are set, `HERMES_HOME` wins. Refresh the scripts together so the weekly jobs use the same profile and search rules as the daily job.

[Memory Atlas](../user-guide/features/memory-providers.md#memory-atlas) is an optional addition for indexing project files. Its regular directory scan skips Echo’s generated inbox, reports and distillation state. The weekly recall evaluation measures Echo’s local results alone.

### Read text in images with Atlas

[Memory Atlas](https://github.com/AkitaLabsInc/eva-market/blob/main/plugins/memory-atlas/README.md#ocr-on-netbsd-and-evaos) can search text in a photographed receipt or a scanned page saved as an image. OCR runs on the appliance. Choose tools that fit the available space. They are optional additions to the base image.

```sh
df -h / /var
pkgin -n install tesseract
pkgin -n install gocr ocrad netpbm
```

Our NetBSD 11.1 test host needed an 865 MB download and 1,104 MB of installed files for Tesseract and Leptonica. Allow room for the download cache too. On a smaller machine, the three fallback packages used about 11 MB installed. Use the figures from your own preview.

- Run `pkgin install tesseract` as an administrator for the first engine. Check the installed languages with `tesseract --list-langs`.
- Run `pkgin install gocr ocrad netpbm` for the smaller option. Atlas uses Netpbm to convert an image and tries GOCR, then GNU Ocrad, if Tesseract is absent or returns no usable text. All three engines can coexist.
- In the Eva profile, run `eva atlas ingest --root "$HOME/Receipts" --json` with your own folder. Look for `needs_ocr`, then search for a word or number from the receipt. A later scan retries unread images after an engine becomes available. Convert image-only PDF pages to images before indexing.

### Review proposed memories

- **Daily**, `memory_distill.py` checks recent sessions and new host journal entries. It screens for likely secrets and duplicates, then queues up to five suggestions in `memories/archive-inbox.jsonl`. If the session reader is unavailable, the job continues with the journal and retries the missed session window next time. Unprocessed suggestions carry over. Review the text before saving a proposal with `archive_write`.
- **Weekly**, `archive_curator.py` merges duplicate standalone notes, optimises the index and lists frequently recalled notes and open proposals in `memories/archive-curator.md`. Separate versioned facts stay independent even when they have identical text.
- **Weekly**, `memory_eval.py` tests local recall against `scripts/memory_eval_set.json`. Tailor the questions and expected titles to this host. The reports in `memories/memory-eval.md` and `memories/memory-eval-history.jsonl` track search results, how many expected notes fit into the prompt, and latency.

## Recover or roll back

- **Pause for maintenance.** Run `/etc/rc.d/eva_body stop`. Cron leaves the monitor idle until `/etc/rc.d/eva_body start`. Coordinate any gateway restart separately.
- **Restore settings.** Before changing an existing installation or root schedule, the installer copies prior managed files and the root crontab into a private, dated directory under `/var/backups/evaos`. Compare the saved files to the current versions. Restore only the affected files with their original ownership and modes. Merge the previous job from `root.crontab` with `crontab -e` so unrelated schedule changes survive. Keep the backup private.
- **Retire the monitor.** Follow the [service removal steps](./netbsd-body.md#install-on-the-appliance). Review savecore separately and keep the archive. Avoid deleting a dump before analysis.
- **Verify the result.** After a policy change, run the installer’s `--check` with the selected options and repeat `eva host check`. Review the next scheduled sample. Use the [journal and crash guide](./netbsd-body.md) for recovery limits, offline analysis and workstation sync.
- **Repair a corrupt root filesystem.** Kernel panics in the unlink path — `ffs_blkfree: bad size` or `ufs_inactive: dirty filesystem?` — point to a damaged FFS root, usually because `/` is mounted without metadata journaling. `mount` shows `/dev/dkN on / type ffs (local)` with no `log`, and `dumpfs /dev/rdkN` reports `wapbl version 0x0`. Save dated copies of `/etc/rc.conf` and `/etc/fstab`, add `fsck_flags="-f -y"` to `/etc/rc.conf` and reboot from the console: `/etc/rc.d/fsck_root` and `/etc/rc.d/fsck` then check every fstab pass entry before its filesystem is remounted. Read the report in `/var/run/rc.log` (rc-script output is not sent to `/var/log/messages`). After a clean boot, remove the flag and confirm read-only with `fsck_ffs -n /dev/rdkN`. Defer package transactions, big deletes and other unlink-heavy work until the check passes. To prevent recurrence, add `log` to the `/` options in `/etc/fstab` and apply it with `mount -u -o rw,log /` on a clean filesystem — [wapbl(4)](https://man.netbsd.org/wapbl.4) creates the journal on that remount. Confirm with `mount` (`(log, local)`) and `dumpfs` (`wapbl version 0x1`), and the next boot mounts `/` logged from `fstab`.
