---
title: "Tracker Ops — Use when objects need persistent track ids, paths or dwell"
sidebar_label: "Tracker Ops"
description: "Use when objects need persistent track ids, paths or dwell"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Tracker Ops

Use when objects need persistent track ids, paths or dwell.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/tracker-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `tracker`, `vision`, `objects`, `tracking` |
| Related skills | [`camera-gateway-ops`](../../bundled/security/security-camera-gateway-ops.md), [`object-recognizer-ops`](../../bundled/security/security-object-recognizer-ops.md), [`sentinel-ops`](../../bundled/security/security-sentinel-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Tracker Ops

Multi-object tracking over frames. Feed it the detections of one frame at a time; it matches
them to active tracks per camera (same label, IoU or centroid distance), extends each track's
centroid path, counts hits/misses and marks unmatched tracks lost after `max_age` updates.

## When to Use

- Turn per-frame detections (from object-recognizer or any detector) into track ids.
- Follow an object across frames, inspect its path, dwell time or hits.
- Ask how many tracks are active/lost, or clear tracks for a camera.

## Tools (`eva tracker …`)

- `track_update` — `camera` (default `default`), `detections` list of
  `{label, bbox:[x,y,w,h], confidence?, attributes?}`, optional `at`. Returns `matched`
  (detection index, track id, iou, distance), `created`, `missed`, `lost`, `active`.
- `track_list` — filter `camera`, `label`, `state` (`active`, `lost`, `all`), `limit`.
  Each track: id, camera, label, state, hits, missed, bbox, path, dwell_seconds, timestamps.
- `track_get` — one track with full path.
- `track_summary` — counts by state and label, active/lost totals, average dwell.
- `track_reset` — delete tracks (optionally camera/state).

CLI: `eva tracker summary | update | list | get | reset`.

## Settings (`plugins.entries.tracker.settings`)

- `iou_threshold` (default 0.3) — minimum IoU to match a detection to a track.
- `max_age` (default 5) — unmatched active track becomes `lost` after this many updates.
- `max_distance` (default 0.15) — normalized centroid distance fallback when IoU is low (0 off).

## Practices

- Call `track_update` once per frame, with detections from the same frame and camera. Skipping
  frames ages tracks faster because misses are counted per update.
- Normalize bboxes to 0–1; keep labels stable between frames or tracks won't associate.
- Use `at` for real frame timestamps so dwell time is meaningful.
- A lost track is history, not a failure — list `state: lost` to review and `track_reset` only
  when clearing is intended.

## Verify

- `eva tracker summary` — active/lost counts and labels.
- `eva tracker list --state active` — current tracks.
- `eva tracker get <id> --json` — path points and dwell.
