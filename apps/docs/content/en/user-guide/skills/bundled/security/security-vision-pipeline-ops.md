---
title: "Vision Pipeline Ops — Use when wiring cameras into objects, tracks and sentinel events"
sidebar_label: "Vision Pipeline Ops"
description: "Use when wiring cameras into objects, tracks and sentinel events"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Vision Pipeline Ops

Use when wiring cameras into objects, tracks and sentinel events.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/vision-pipeline-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `vision`, `pipeline`, `sentinel`, `camera`, `tracker` |
| Related skills | [`camera-gateway-ops`](../../bundled/security/security-camera-gateway-ops.md), [`object-recognizer-ops`](../../bundled/security/security-object-recognizer-ops.md), [`tracker-ops`](../../bundled/security/security-tracker-ops.md), [`plate-reader-ops`](../../bundled/security/security-plate-reader-ops.md), [`face-recognizer-ops`](../../bundled/security/security-face-recognizer-ops.md), [`sentinel-ops`](../../bundled/security/security-sentinel-ops.md), [`uav-vision-ops`](../../bundled/security/security-uav-vision-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Vision Pipeline Ops

The end-to-end chain across the separate vision apps: camera frame → object recognizer →
tracker → sentinel events/incidents → (optionally) plate/face apps or mavlink actions.
Each app keeps its own SQLite store and talks via ids, so the pipeline is a sequence of tool
calls (the agent is the orchestrator) rather than one monolith.

## Standard Loop

1. **Frame** — `camera_snapshot(camera_id=…)` → `{id, camera_id, path, sha}`. Register with
   `camera_add` once (sim/file for tests); `camera_health` shows stale cameras.
2. **Detect** — `object_detect(camera=…, frame_id=<frame id>, detections=[{label, confidence,
   bbox:[x,y,w,h], attributes}])` (manual or HTTP backend configured in object-recognizer).
   Normalized bbox 0–1, stable labels (`person`, `car`, `package`, …).
3. **Track** — `track_update(camera=…, detections=…)` once per frame with the same detections
   (or `object_events` rows from that frame); get `matched`/`created` track ids, `lost` after
   `max_age` misses. Use `at` for real frame time.
4. **Record events** — `sentinel_emit(source="vision", kind="vision.<label>.seen", zone=…,
   summary="<label> seen (<confidence>)" , details={"camera": …, "frame_id": …, "track_id": …,
   "label": …, "confidence": …})`. Let sentinel rules open incidents / queue notifications.
5. **Specialised apps (when relevant)** — `plate_record`/`plate_detect` (hashed unless
   watchlisted) and `face_match` (consent-only known names; unknown stays anonymous).
6. **Act (optional)** — `mavlink` tools only through `uav-vision-ops` gates (human confirm for
   arm/takeoff, GUIDED before goto).

## Worked Example (sim, no hardware)

```
eva camera add "North Gate" --kind sim --zone north-gate
eva camera snapshot north-gate
eva objects detect --camera north-gate --detections '[{"label":"person","confidence":0.92,"bbox":[0.1,0.1,0.2,0.4]}]'
eva tracker update --camera north-gate --detections '[{"label":"person","confidence":0.92,"bbox":[0.1,0.1,0.2,0.4]}]'
eva sentinel emit --source vision --kind vision.person.seen --summary "person seen (0.92)" --zone north-gate
eva sentinel rules add "After hours person at gate" --match '{"sources":["vision"],"kinds":["vision.person.seen"],"zones":["north-gate"]}' --actions '{"incident":{"title":"Person at {zone}","severity":"warning"}}'
```
(If a CLI subcommand is missing, call the matching tool directly; check `eva sentinel --help`.)

## Rules

- One camera id, one frame id and one time window through the whole chain; never mix frames.
- Detections below confidence threshold or wrong labels are skipped by the recognizer; report
  stored vs skipped counts honestly.
- Sentinel is the policy/notification spine: don't couple cameras directly to radios or
  vehicle commands.
- Sim/file modes are offline; rtsp/device capture uses ffmpeg and HTTP detector backends call
  the configured URL — say when a path was not exercised.

## Verify

- `eva camera status` — camera healthy, last frame present.
- `eva objects summary` / `eva tracker summary` — detections/tracks counts.
- `eva sentinel events --limit 5` / `eva sentinel incidents` — emitted events and open work.
