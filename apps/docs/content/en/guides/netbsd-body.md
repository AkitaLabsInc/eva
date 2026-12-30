# Eva’s NetBSD body journal

On the dedicated NetBSD appliance, start with these two commands after a restart or an overnight alert.

```sh
eva host --json
eva host history --limit 12
```

The first reads current vitals, the Pulse counters, CPU and memory leaders and the Eva service workers. The second shows the last changes, active alerts and the trend over the last hour. Check the timestamps before relying on an old sample. An unavailable sensor cannot confirm recovery.

## Install on the appliance

The monitor runs independently of chat and the gateway. It uses the root-owned Eva launcher at `/root/.local/bin/eva`, the profile at `/srv/eva-home`, a mounted `/srv`, NetBSD cron and the system’s rc.d scripts. Review the checkout and service ownership before installing as root. Back up the root crontab and any existing rc.conf.d overrides. The installer refuses to overwrite a foreign service or savecore override.

From the Eva checkout, choose the monitoring policy. The basic installation requires no model calls.

```sh
sh scripts/netbsd_body.sh
/etc/rc.d/eva_body status
eva host history --json --limit 2
```

To allow bounded service recovery and self-healing summaries in the local Inbox, install with both options. Include the same options when checking for drift.

```sh
sh scripts/netbsd_body.sh --heal --inbox
sh scripts/netbsd_body.sh --check --heal --inbox
```

The installer places an `eva_body` service after savecore and the installed Eva services in boot order. It preserves existing root cron entries and adds one check every two minutes. Reinstalling without the options turns off recovery and Inbox delivery. To preview the files, pass `--root DIR` with an existing empty staging directory. This leaves live services and the root crontab alone.

Use `/etc/rc.d/eva_body stop` before intentional maintenance and `/etc/rc.d/eva_body start` afterwards. Stopping the monitor removes its run marker. The scheduled command then exits without sampling. To retire it permanently, disable `eva_body` in `/etc/rc.conf.d/eva_body` and remove the `/etc/rc.d/eva_body sample` line with `crontab -e`. Review savecore separately so retirement cannot discard the crash archive.

## What gets recorded

- **Boot.** The journal identifies the boot by kernel boot time. It records available shutdown evidence, filesystem check messages from `/var/run/rc.log`, disk use, dump settings, packages and service workers. Two reboot records with no shutdown between them leave the cause unknown. A skipped filesystem check stays marked as skipped.
- **Every sample.** Eva reads load per CPU, memory, swap and free-space pressure on `/` and `/srv`. The CPU and RSS rankings show process names and PIDs without command arguments. A multithreaded process can exceed 100% CPU. Compare successive samples before attributing a spike.
- **Kernel.** An existing Pulse service on loopback port 9137 supplies `faults_s`, `ctxsw_s` and `syscalls_s` from `/vitals`. The interval depends on Pulse’s sampling cadence. NetBSD supplies entropy still needed, IPv4 and IPv6 socket counts, process count and boot time. Missing Pulse, battery or thermal support is visible in the report.
- **Changes.** Eva compares package names and versions in `/usr/pkg/pkgdb`, enabled state, supervisor and worker identity, and boot times. Changes between two samples can escape detection. Events show what was observed and when. A recorded action explains Eva’s own intervention.
- **Network and authentication.** Eva uses `npfctl` for filtering and blocked-packet totals. It reads bounded record headers from the active `npflog0.pcap` and tracks rotation and unprocessed bytes. Capture counts include any logged traffic. Payloads, addresses and usernames stay out of the journal. The watcher counts new failure lines in `/var/log/authlog` and new kernel errors from `dmesg`. A missed or oversized authentication log rotation is marked as a gap.

The active profile’s `body/journal.md` is append-only in normal operation. `body/state.json` holds cursors, active incidents, recent trends and crash receipts. Daily `body/samples-YYYY-MM-DD.jsonl` files retain seven UTC dates. The CLI reports up to 240 recent samples. `memory_change_pp` measures the change in percentage points within one boot. The journal survives sample rotation.

## What triggers a response

| Signal | Open | Clear |
| --- | --- | --- |
| One-minute load divided by CPU count | At least 1.0 | Below 0.8 |
| Memory used | At least 92% | Below 88% |
| Swap used | At least 80% | Below 70% |
| Disk used per monitored filesystem | At least 90% | Below 87% |
| New authentication failure lines | 5 per check | Fewer than 5 |
| New NPF blocks | 100 per check | Fewer than 100 |
| New matching kernel errors | 1 per check | No new matches |
| Enabled service, Pulse or NPF | Worker absent, Pulse unavailable or filtering inactive | A later healthy reading |

The first sample establishes counter baselines. Repeated bad samples keep an incident open without repeating its notification. Inspect the incident with `eva diagnose --history --json`. The monitor writes and resolves its own `body:` fingerprints. Use `eva diagnose --json` to inspect current evidence and check source availability. The NetBSD service check covers the appliance supervisors and their workers. Package inventory changes alone cannot determine which security updates are available.

With `--heal`, two observations at least a minute apart allow one **start** of an absent, enabled Pulse, dashboard or Eva gateway service. Eva rechecks ownership and enablement, verifies the worker, and waits for a later sample before closing the alert. Attempts for the same service are at least an hour apart. A disabled model server remains disabled. The monitor never reboots, kills processes, changes networking, installs packages or repairs filesystems.

With `--inbox`, alert transitions, crash notices and recovery results queue a one-shot `self-healing` run through Eva’s scheduler. The summary has no tool access. It receives short event summaries and uses the configured model, which can incur provider charges. Runs are grouped within a 15-minute cooldown. The gateway must be available to deliver the summary. Local monitoring and journaling continue while it is down. A queued job ID records submission, not proof of delivery.

## Preserve and analyse crashes

The installer configures [NetBSD savecore](https://man.netbsd.org/savecore.8) to save compressed matching kernel and core pairs in the root-only `/srv/crash` directory. New archives reserve 1 GiB with `minfree`. Existing files are preserved. Check that a dump device is configured and that the data volume can hold the dump, matching kernel and temporary decompression files.

```sh
swapctl -z
sysctl kern.dump_on_panic machdep.sparse_dump
df -h /srv
ls -lh /srv/crash
eva host autopsy --json
```

The watcher inspects one new pair per check. It expands compressed data in a private temporary directory alongside the archive, runs batch GDB with the saved kernel and KVM core, and falls back to a saved kernel message trace if necessary. It records only frame names, filenames and analysis status. Preserve the originals locally. A crash dump can contain credentials and private conversations.

If analysis is deferred, check free space, permissions, the matching kernel and GDB’s `target kvm` support. Retry with `eva host autopsy`. Review and archive old pairs manually before space runs low. There is no automatic dump deletion. A trace identifies a code path and does not establish root cause. When no core survives, the initial check looks for historical panic records in bounded local system logs.

Verify the complete setup with `eva host history --limit 3 --json` after two scheduled checks. Expect increasing timestamps, one boot entry for the current boot and an empty active-alert map on a healthy host. There is no need to force a panic or reboot to check the monitor.
