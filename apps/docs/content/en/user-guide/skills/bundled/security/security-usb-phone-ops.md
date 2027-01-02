---
title: "Usb Phone Ops — Use when handling a phone connected over USB (adb/iOS)"
sidebar_label: "Usb Phone Ops"
description: "Use when handling a phone connected over USB (adb/iOS)"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Usb Phone Ops

Use when handling a phone connected over USB (adb/iOS).

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/usb-phone-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `phone`, `android`, `ios`, `adb`, `usb`, `libimobiledevice` |
| Related skills | [`eva`](../../bundled/autonomous-ai-agents/autonomous-ai-agents-eva.md), [`host-administration`](../../bundled/devops/devops-host-administration.md), [`camera-gateway-ops`](../../bundled/security/security-camera-gateway-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# USB Phone Ops

Work with an owner's phone over USB through the `usb-phones` plugin (toolset
`usb_phones`, CLI `eva phone …`): Android via fixed `adb` templates, iOS via
libimobiledevice for list/info only. There is no arbitrary-shell/adb parameter —
only a validated serial, an absolute on-device path, and a confined local
destination.

## Consent / authorization doctrine (non-negotiable)

- The **device owner unlocks the phone and taps Allow/Trust on the device itself**:
  "Allow USB debugging?" (Android RSA prompt) or "Trust This Computer?" (iOS pairing).
  Until then the device shows as `unauthorized` (Android) or is absent (iOS) — report
  that state and stop; never work around it.
- **Never bypass** a lock screen, FRP, USB-debugging authorization, or iOS trust
  pairing. No pairing, trusting, mounting (`ifuse`/AFC) or prompt-answering is done
  by the plugin or by you.
- **Read-only first:** `phone_status` → `phone_list` → `phone_info` → `phone_files`.
  Move content only as explicitly instructed: `phone_pull` requires
  `confirm=true` (CLI `--confirm`) from the owner; `phone_screenshot` only on an
  explicit request.
- **Screenshots are sensitive** (they show whatever is on the owner's screen,
  including notifications and codes). Capture only when asked, say where the PNG
  was saved (plugin data dir `screenshots/`), and don't attach/spread it further
  without instruction.
- Pulled files land in the plugin data dir (`pulls/`) by default. Local destinations
  outside the data dir / profile home are refused unless the operator enabled
  `allow_external_destinations` — don't work around that refusal.
- Don't reveal or store device serial numbers/UDIDs beyond what a call needs;
  `phone_info` deliberately does not return the iOS hardware serial number.

## Discovery order

1. `phone_status` — are `adb` / `idevice_id` / `ideviceinfo` installed? Missing tools
   give per-OS install hints; install nothing without the operator's go-ahead.
2. **adb** (`adb devices -l`) for Android — state `device` is ready; `unauthorized`
   means the owner must tap Allow; `offline` means replug/reconnect.
3. **libimobiledevice** (`idevice_id -l`, `ideviceinfo`) for iOS — list/info only.
   iOS file listing, pulling and screenshots return honest unsupported errors.
4. **MTP/PTP fallback (manual, outside the plugin):** for iOS files/photos or
   MTP-only Android access, the owner uses `gphoto2` (PTP), `simple-mtpfs` /
   `mtp-detect` (libmtp), or the desktop file manager — phone unlocked, file-transfer
   mode selected on the device. `phone_status` reports whether those tools exist.
   Anything copied that way bypasses this plugin's gates, so keep it manual and
   owner-driven.

## Tools (`eva phone …`)

- `phone_list` — `adb devices -l` and/or `idevice_id -l`, parsed (serial, platform,
  state, model/product/device). Clear install-hint error if neither tool exists.
- `phone_info` — Android manufacturer/model/device/OS via fixed `getprop` keys;
  iOS product type / iOS version via `ideviceinfo`.
- `phone_files` — list one Android directory (`adb shell ls`, argv list, hard entry
  cap via `max_file_entries`, max 500). No shell-string interpolation, ever.
- `phone_pull` — `adb pull` one device path; **`confirm=true` required**; local dest
  confined to the plugin data dir / profile home unless explicitly allowed by config.
- `phone_screenshot` — Android `adb exec-out screencap -p` → PNG in the plugin data
  dir. iOS: honest unsupported error.
- `phone_status` — availability/versions of adb, idevice_id, ideviceinfo, ifuse,
  scrcpy, gphoto2, mtp-detect, with install hints.

CLI mirrors the tools: `eva phone list|info|files|pull|screenshot|status [--json]`.

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| "tool not installed" error | `adb` / libimobiledevice missing on this host | `eva phone status`; install per hint only with operator approval (NetBSD pkgsrc: `android-tools-adb`, `libimobiledevice`) |
| Device `unauthorized` (Android) | Owner hasn't tapped "Allow USB debugging" | Ask owner to unlock phone and tap Allow (RSA prompt); re-list |
| Device `offline` | Cable/connection dropped, adb server stale | Replug a data cable; re-run `phone_list` once |
| No phones found (VM) | USB not passed through to the guest | Host-side QEMU/libvirt USB passthrough required; guest cannot see host USB |
| No phones found (bare metal) | Phone locked, charge-only cable/port, or USB debugging off | Unlock phone, use a data cable, enable USB debugging (Developer options), replug |
| iOS files/pull/screenshot error | Unsupported over usbmuxd by design | Use the manual MTP/PTP fallback with the owner driving on-device |
| `ideviceinfo` empty / device absent (iOS) | Not trusted/paired yet | Owner unlocks, connects USB, enters passcode, taps Trust on the phone |
| Pull refused: destination outside allowed roots | Absolute local path outside data dir / `$HERMES_HOME` | Pull to the default data-dir location, or have the operator set `allow_external_destinations` |
| Pull refused: confirmation required | `confirm=true` missing | Get the owner's explicit go-ahead, then call with `confirm=true` |
| Path rejected (`bad_path`) | Relative path, `..`, spaces or shell metacharacters | Use an absolute path like `/sdcard/DCIM` with plain characters |
| Screenshot failed (not a PNG) | Phone locked/asleep/screen off | Owner unlocks and wakes the phone, then retry on explicit request |
| Permission denied listing a folder | App-private/protected directory on device | List a readable path (e.g. `/sdcard`); don't escalate — no root shells in this plugin |

## Verify

- `eva phone status` — tools present or install hints shown.
- `eva phone list` — device state `device` (Android) or UDID listed (iOS).
- `eva phone info --serial <serial>` — model/OS fields populated.
- Pull/screenshot: confirm the returned local path exists and report its size.
