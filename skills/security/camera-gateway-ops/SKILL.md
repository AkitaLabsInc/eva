---
name: camera-gateway-ops
description: "Use when cameras, snapshots or frame retention need handling."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [camera, frames, vision, ingest]
    category: security
    related_skills: [object-recognizer-ops, tracker-ops, sentinel-ops]
---

# Camera Gateway Ops

The camera gateway is the general frame source: register cameras, take snapshots, list stored
frames, watch health and prune retention. It does not assume a radio or a particular detector;
other apps (object recognizer, tracker, plate/face apps later) consume its frame ids and files.

## When to Use

- Add or remove a camera source (`sim`, `file`, `rtsp`, `device`).
- Grab a frame now (`camera_snapshot`) and list what was captured.
- Check which cameras are stale or failing, or clean old frames.

## Tools (`eva camera …`)

- `camera_add` — `name`, `kind` (`sim` default, `file`, `rtsp`, `device`), `uri`, optional `zone`,
  `meta`. Id is a lowercase slug of the name.
- `camera_list`, `camera_remove` (removes its frames and files), `camera_snapshot` (captures one
  frame and returns `{id, camera_id, at, path, sha, width, height, size}`).
- `camera_frames` — filter `camera_id`, `since`, `limit`.
- `camera_health` — per-camera age, `stale` list (older than `stale_seconds`), `last_error`.
- `camera_prune` — delete frames/files older than retention hours.

CLI: `eva camera status | list | add | remove | snapshot | frames | prune`.

## Source Kinds

- **sim** — deterministic synthetic PPM frame; works with no hardware and no libraries. Use for
  tests and demos.
- **file** — copies an existing image file; width/height parsed for PPM headers.
- **rtsp / device** — calls the `ffmpeg` executable (settings `ffmpeg_path`,
  `snapshot_timeout_seconds`) to capture one frame to JPEG; network is touched only for the
  configured rtsp URL. Capture failures are stored in `last_error` and reported.

Settings live under `plugins.entries.camera-gateway.settings`: `retention_hours`,
`stale_seconds`, `snapshot_timeout_seconds`, `ffmpeg_path`.

## Practices

- Use `zone` ids from Sentinel so later events can carry the same location context.
- `camera_remove` deletes the camera's frames — confirm first when frames may be evidence.
- Run `camera_health` after changes; a stale camera with an error is a real fault, not a warning
  to hide.
- Sim and file modes never call ffmpeg or the network.

## Verify

- `eva camera status` — cameras, stale flags, errors.
- `eva camera snapshot <id>` — returns a frame id, path and SHA-256.
- `eva camera frames --limit 5` — recent captures.
