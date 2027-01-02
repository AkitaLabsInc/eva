---
name: cctv-desk-ops
description: "CCTV viewer with vision AI: cameras, snapshots, gallery, describe/analyze/compare frames and videos."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [cctv, camera, vision, openrouter, frames, video, security]
    category: security
    related_skills: [vision-sidecar-ops, camera-gateway-ops, webcam-ops, object-recognizer-ops, vision-pipeline-ops, highway-cameras]
---

# CCTV Desk Ops

A CCTV viewer with actual eyes: cameras go in, frames land in a rolling
gallery, and an OpenRouter vision model says what is in the picture or the
video. Plugin: `cctv-desk` (toolset `cctv`), CLI `eva cctv …`, live page
`http://127.0.0.1:9140/cctv`.

## When to Use

- "What's on the highway camera / front door camera right now?"
- "Check these camera images and tell me what you see."
- "What happens in this video clip?" (sampled frames → description)
- "Did anything change between these two frames / over 2 seconds?"
- Any request to look at, describe, or monitor pictures from a CCTV source.

## Tools and CLI

| Need | Tool | CLI |
|---|---|---|
| Config summary | `cctv_status` | `eva cctv status [--json]` |
| List cameras | `cctv_cameras` | `eva cctv cameras [--json]` |
| Add camera | `cctv_add(label, source)` | `eva cctv add LABEL SOURCE [--json]` |
| Remove camera | `cctv_remove(label)` | `eva cctv remove LABEL [--json]` |
| Grab a frame | `cctv_snapshot(camera?/file?, at?)` | `eva cctv snap CAMERA\|FILE [--at S] [--json]` |
| List frames | `cctv_gallery(camera?, limit?)` | `eva cctv gallery [CAMERA] [--limit N] [--json]` |
| Describe frame | `cctv_describe(camera?/image?, question?)` | `eva cctv describe CAMERA\|IMAGE [--json]` |
| Describe video | `cctv_analyze(video, frames?, question?)` | `eva cctv analyze VIDEO [--frames N] [--json]` |
| What changed | `cctv_compare(camera?/a+b?, seconds?)` | `eva cctv compare CAMERA [--seconds N] [--json]` |

Camera sources: local image/video files, `http(s)` streams (MJPEG/HLS),
`rtsp://` URLs, devices (`/dev/video0`). `label=source` strings under
`plugins.entries.cctv-desk.settings.cameras` are merged with cameras added
via `eva cctv add` (persisted to `<plugin-data>/cctv-desk/cameras.json`).

## Procedure

1. **Check first.** `cctv_status` → vision configured? key source shown,
   ffmpeg found. If vision isn't configured: `openrouter_api_key` setting or
   `OPENROUTER_API_KEY` env (this box: env — resolved automatically).
2. **Look.** For a camera: `cctv_describe(camera)` captures a fresh frame
   then describes it. For a file: pass `image=`. The result carries
   `observation`, `people`, `vehicles`, `objects`, `activity`, `hazards`,
   `confidence`, `low_confidence`.
3. **Video.** `cctv_analyze(video, frames=N)` samples evenly across the
   duration (default `max_frames` 4, cap 8) and sends all frames together:
   `observation`, `activity`, `changes[]`.
4. **Change detection.** `cctv_compare(camera, seconds=2)` (live stream) or
   `cctv_compare(a=path1, b=path2)` → `changed`, `changes[]`.
5. **Report faithfully.** Quote the observation; the model's counts are
   estimates. `low_confidence: true` (no confidence or <0.5) means a human
   should verify — never drive alarms/actuators from it.

## Privacy and guardrails

- Frames leave the machine **only** when describe/analyze/compare runs
  (OpenRouter). Send only authorized footage; avoid faces and plates unless
  permitted — say so when a request would need them.
- No auto-actions on vision output. Vision mistakes are common and
  authoritative-looking.

## Pitfalls

- `eva cctv snap` / `describe` resolve a target that exists on disk as a
  **file path**, otherwise as a camera label. If a label collides with a
  file path, use the tools/`cctv_add`.
- Descriptions need the model `openai/gpt-4o-mini` (default) or another
  vision-capable id via the `vision_model` setting; a model without image
  support fails with a provider error.
- A missing key returns `missing_api_key` — never fabricate a description.
- `cctv_analyze` uses `ffprobe` for duration; without it timestamps fall
  back to 0,1,2…s.
- The gallery keeps growing (frames + sidecars under
  `/srv/eva-home/plugin-data/cctv-desk/frames/`) — prune old frames if disk
  gets tight (`/` has ~1.4G free).

## Verify

- `eva cctv status --json` → `vision.configured: true`, `ffmpeg.found: true`
- `eva cctv describe hwy406 --json` → real observation of the saved Hwy 406
  frame (live check 2027-01-02: "highway with a snowy shoulder…", vehicles 2)
- `eva cctv analyze /tmp/clip.mp4 --frames 3 --json` → 3 frames described
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/cctv-desk/tests -q` (16 passed)
