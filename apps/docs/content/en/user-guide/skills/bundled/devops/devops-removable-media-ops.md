---
title: "Removable Media Ops — Use when handling USB, SD or removable media safely"
sidebar_label: "Removable Media Ops"
description: "Use when handling USB, SD or removable media safely"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Removable Media Ops

Use when handling USB, SD or removable media safely.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/removable-media-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, freebsd, netbsd, adamantium |
| Tags | `usb`, `sd-card`, `removable-media`, `mount`, `inventory`, `netbsd` |
| Related skills | [`host-administration`](../../bundled/devops/devops-host-administration.md), [`eva`](../../bundled/autonomous-ai-agents/autonomous-ai-agents-eva.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Removable Media Ops Skill

Handle USB sticks, SD cards and other removable media read-only first, through the
`removable_media` toolset (`media_list`, `media_info`, `media_mount`, `media_unmount`,
`media_inventory`, `media_analyze`, `media_status`, or `eva media …` on the CLI).
Treat every card from elsewhere as untrusted until it has been inventoried and hashed.

## When to Use

- A USB/SD device was plugged in (or passed through to this VM) and needs identifying,
  mounting, inventorying or analysing.
- Ingesting photos/documents/video from a card into the library, or deduping them by hash.
- Troubleshooting "the card won't mount" — read-only diagnosis first.

## Doctrine

1. **Read-only first.** Enumerate (`media_list`), describe (`media_info`), inventory and
   hash before opening anything. Mount read-only by default — the plugin already does;
   only pass `read_only=false` / `--rw` for a specific instructed write.
2. **Confirm-gated mounts only.** Mount/unmount require `confirm=true` / `--confirm`.
   The plugin's denylist refuses system mountpoints (`/`, `/srv`, home …), mounting over
   an already-mounted path, and the boot disk even with confirm set — do not work around
   it with raw `mount`/`umount` shell commands.
3. **Never format, partition or fsck without an explicit operator instruction** naming
   the exact device. There is deliberately no such tool in the plugin. A card that fails
   to mount is a diagnosis task (wrong fstype hint? damaged filesystem? no passthrough
   device in the VM?), not a cue to `fsck` or reformat.
4. **Eject before physical removal.** `media_unmount` syncs first, then umounts; only
   pull the card/stick after it succeeds. A still-mounted pull can corrupt the card.
5. **Untrusted-media handling.** Inventory and hash (`media_analyze` with
   `hash_manifest=true`) before opening executables. Suspicious extensions and
   executable bits are *reported only* — never auto-execute, delete or quarantine
   anything from the media without an explicit instruction naming the file.
6. **Caps stay on.** Keep `max_entries`/`max_seconds`/`max_media` bounded on big or
   hostile trees; a truncated inventory is a finding, not a failure to retry unbounded.

## NetBSD workflow (this host first)

- USB mass storage shows up as `sdN`; partitions are disklabel slices (`sd0a`…) or GPT
  wedges (`dkN`). `media_list` uses `sysctl -n kern.disks` with an `hw.disknames`
  fallback (NetBSD 11 dropped `kern.disks`) plus `disklabel`.
- FAT: `mount -t msdos` (`/sbin/mount_msdos` — NetBSD spelling, not `mount_msdosfs`).
  exFAT needs `mount_exfatfs`/pkgsrc where available; `media status` shows which helpers
  exist. If none exists, say so instead of attempting fsck.
- On a QEMU guest a card exists only with USB passthrough / a virtual disk standing in
  for it, or a host card reader — if `media_list` shows only system disks, check the
  hypervisor plumbing before blaming the plugin.

## Linux / macOS notes

- Linux: `lsblk -J` enumeration; `udisksctl mount -b DEV -o ro` is the unprivileged
  alternative to root `mount` on desktops. fstype hint `msdos` maps to `vfat`.
- macOS: `diskutil list -plist` enumeration (plugin parses both plist and text);
  unmount goes through `diskutil unmount`.

## Autonomous instructed workflows

Safe to run when an operator has pointed you at specific media:

- **Dedupe-hash ingest:** `media_analyze --hash-manifest`, then group the manifest by
  `sha256` (the tool already returns duplicate groups) before copying anything.
- **Photo/doc inventory into the library:** `media_inventory` + `media_analyze` to
  summarise counts by extension, sizes and newest/oldest, then copy per instruction.
- `auto_analyze_on_mount` stays **false** by default; enable it only for media whose
  owner has asked for automatic analysis on mount.

## Verification

After a mount, `media_info` must show the mountpoint with the expected fstype; after
unmount, `media_list` must no longer show it. If either disagrees, stop and report the
actual mount table rather than retrying blindly.
