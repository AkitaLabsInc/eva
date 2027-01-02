---
title: "Webcam Ops — Use when a USB/UVC webcam must be found, probed or captured"
sidebar_label: "Webcam Ops"
description: "Use when a USB/UVC webcam must be found, probed or captured"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Webcam Ops

Use when a USB/UVC webcam must be found, probed or captured.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/webcam-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `webcam`, `usb`, `uvc`, `capture`, `video` |
| Related skills | [`camera-gateway-ops`](../../bundled/security/security-camera-gateway-ops.md), [`sentinel-ops`](../../bundled/security/security-sentinel-ops.md), [`vision-pipeline-ops`](../../bundled/security/security-vision-pipeline-ops.md), [`eva`](../../bundled/autonomous-ai-agents/autonomous-ai-agents-eva.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Webcam Ops

The `webcams` plugin is the hardware layer for USB/UVC webcams: discover attached
cameras, probe a device/node, grab one PNG snapshot, or record a short clip (max 60s)
with the system `ffmpeg`. It does **not** store frames for the vision pipeline —
hand snapshots to camera-gateway (see Handoff). Capture is on-demand only.

## When to Use

- "Is a webcam attached / which node is the camera on?"
- Probe format/resolution of a device before wiring it into the pipeline.
- Grab one frame or a short clip right now, on an explicit instruction.

## Consent and Privacy Doctrine

- Never capture continuously, on a timer, or "just in case" unless the user
  explicitly instructed that exact recording with a retention/deletion plan.
  This plugin has no background capture; keep it that way.
- Expect the camera LED/indicator to light whenever the device opens — including
  `webcam_info` probes. Mention capture before doing it in shared spaces; never
  record people covertly.
- Prefer a single snapshot over a clip when a snapshot answers the question.
- Files stay local: snapshots in the plugin data dir `captures/`, clips in
  `clips/`, `captures.json` beside them. Nothing is uploaded by this plugin.
- To delete: remove files from `captures/`/`clips/` (or the whole data dir), and
  `eva camera remove <id>` for any copies ingested into camera-gateway. This
  plugin never prunes on its own — retention is the operator's explicit job.

## Tools (`eva webcam …`)

- `webcam_list` — `ffmpeg_present`, platform backend + availability, devices found.
  Never opens a camera. Linux/BSD: `/dev/video*` + `v4l2-ctl --list-devices` when
  present. macOS: avfoundation list via ffmpeg. Windows: dshow list via ffmpeg.
- `webcam_info` — probe one device (`device`): `v4l2-ctl --all` when available,
  else ffmpeg `-i` summary (codec, size, fps).
- `webcam_snapshot` — `device`, optional `size` (`1280x720`): one PNG to `captures/`.
- `webcam_clip` — `device`, `seconds` 1–60 (default 5), optional `size`: MP4
  (libx264) to `clips/`. Requires ffmpeg built with libx264.
- `webcam_status` — ffmpeg version/backend, devices found, v4l2-ctl presence,
  last captures. Start here when something is missing.

CLI: `eva webcam list|info|snapshot|clip|status [--json]`. Device strings are
allowlisted (`/dev/videoN`, `/dev/uvideoN`, avfoundation index/name, dshow name or
`video=<name>`); anything shell- or option-shaped is rejected.

## Device and Node Selection

- UVC is standardised — no vendor driver needed. But one physical camera often
  exposes several nodes: main colour camera (usually the first for that camera),
  plus IR/depth/privacy and metadata nodes that yield no usable frames.
- Probe each node of a multi-node (e.g. Logitech) camera with `webcam_info`;
  the main node reports a real format (MJPEG/YUYV at sane resolutions). A node
  that fails capture or reports no streams is expected for metadata/IR nodes.
- After replugging, indices/nodes can renumber: re-run `webcam_list` instead of
  trusting a remembered node. On macOS/Windows prefer the exact enumerated name.

## Handoff to the Vision Pipeline

`webcams` does not edit camera-gateway. Register a snapshot PNG as its existing
`file` kind:

```
eva webcam snapshot /dev/video0 --json      # → …/webcams/captures/video0-<stamp>.png
eva camera add desk-webcam --kind file --uri /path/to/that.png
eva camera snapshot desk-webcam             # ingested into camera-gateway's store
```

Then object/face/plate tools consume camera-gateway frames, tracker links them,
and sentinel-bridge can turn perception rows into Sentinel events (see
vision-pipeline-ops / sentinel-bridge skills). A `/dev/videoN` may also be
registered directly as a camera-gateway `device` camera, but `webcams` remains
the discovery/probe/clip layer.

## Troubleshooting

- **Busy device** ("Device or resource busy" / EBUSY from ffmpeg): another app
  (browser, conferencing tool, a stale ffmpeg) holds the camera. Find and close
  it; cameras are single-opener on most stacks. Never kill-and-retry loops.
- **Multiple Logitech nodes**: see Node Selection — probe, pick the main node,
  ignore metadata/IR nodes rather than debugging them as broken cameras.
- **Permission denied opening /dev/videoN**: check group membership
  (`video`/`wheel` depending on OS) and udev rules; on NetBSD check the
  placeholder nodes — `/dev/video0..3` with "Device not configured" means no
  `uvideo` camera is attached (needs the `uvideo` driver + QEMU USB passthrough
  on a VM), not a permission bug.
- **ffmpeg missing or backend unavailable**: `webcam_status` says which.
  Missing ffmpeg degrades list/status honestly; capture tools return a clear
  `ffmpeg_missing` error. `backend_available: false` means this ffmpeg build
  lacks the platform device (v4l2/avfoundation/dshow) — install a fuller build.
- **No v4l2-ctl**: fine — names/info fall back to ffmpeg probing; install
  `v4l-utils` only if you want richer Linux/BSD info.
- **Clip fails but snapshot works**: usually libx264 missing in the ffmpeg build.

## Verify

- `eva webcam status` — ffmpeg version, backend availability, devices found.
- `eva webcam list` — nodes/names for the attached cameras.
- `eva webcam info /dev/video0` — driver/format before capturing.
- `eva webcam snapshot /dev/video0` — returns a PNG path under the data dir;
  confirm the file exists and view it before feeding camera-gateway.
