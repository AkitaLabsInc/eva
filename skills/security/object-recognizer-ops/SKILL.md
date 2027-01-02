---
name: object-recognizer-ops
description: "Use when object detections need recording, filtering or review."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [vision, objects, detection, security]
    category: security
    related_skills: [camera-gateway-ops, tracker-ops, sentinel-ops]
---

# Object Recognizer Ops

Object detection intake and query. Detections can be supplied directly (manual backend) or come
from an optional HTTP detector sidecar (backend `http`). Results are stored locally with camera,
frame id, label, confidence, bbox and attributes.

## When to Use

- Record detections from a camera frame or an external detector.
- Ask what was seen (label, camera, confidence, time window) or summarize counts.
- Check which backend/filters are configured.

## Tools (`eva objects …`)

- `object_detect` — `detections` list of `{label, confidence 0-1, bbox:[x,y,w,h], attributes}`,
  optional `camera`, `frame_id`, `frame_path`, `at`, `backend` (manual/http), `min_confidence`.
  Detections below the threshold or outside `allowed_labels` are skipped and counted.
- `object_events` — filter by `camera`, `label`, `min_confidence`, `since`, `until`, `limit`.
- `object_summary` — counts per label, average confidence, last detection (optionally `since`).
- `object_status` — backend, URL configured?, thresholds, stored labels/cameras, DB path.

CLI: `eva objects status | detect | events | summary`.

## Backends

- **manual** (default): pass `detections` yourself. Good for tests, agent-driven pipelines, or a
  detector running elsewhere that reports JSON.
- **http**: set `backend: http` and `http_url` in `plugins.entries.object-recognizer.settings`;
  Eva POSTs `{camera, frame_id, frame_path}` and expects `{detections: [...]}` back. Timeout via
  `http_timeout`.

Settings also include `min_confidence` (default 0.35) and `allowed_labels` (comma list, empty
accepts all).

## Practices

- Keep bbox coordinates normalized (0–1) and boxes non-empty; the tracker relies on both.
- Use consistent labels (`person`, `car`, `truck`, `bicycle`, `package`, `animal`) so summaries
  and rules stay comparable.
- A detector without a model installed will fail honestly on `http` — report the error, don't
  invent detections. The manual backend is deterministic and offline.

## Verify

- `eva objects status` — backend and filters.
- `eva objects detect --detections '[{"label":"person","confidence":0.9,"bbox":[0.1,0.1,0.2,0.4]}]'`
- `eva objects summary` — label counts and averages.
