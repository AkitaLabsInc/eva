---
title: "Sentinel Bridge Ops — Use when perception results should become Sentinel events"
sidebar_label: "Sentinel Bridge Ops"
description: "Use when perception results should become Sentinel events"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Sentinel Bridge Ops

Use when perception results should become Sentinel events.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/sentinel-bridge-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `sentinel`, `vision`, `bridge`, `hook`, `automation`, `privacy` |
| Related skills | [`sentinel-ops`](../../bundled/security/security-sentinel-ops.md), [`vision-pipeline-ops`](../../bundled/security/security-vision-pipeline-ops.md), [`object-recognizer-ops`](../../bundled/security/security-object-recognizer-ops.md), [`plate-reader-ops`](../../bundled/security/security-plate-reader-ops.md), [`face-recognizer-ops`](../../bundled/security/security-face-recognizer-ops.md), [`tracker-ops`](../../bundled/security/security-tracker-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Sentinel Bridge Ops

Policy-driven bridge from the perception apps into Sentinel events. Two paths, one outbox:

- **Path A — post_tool_call hook:** when `object_detect`, `track_update`, `plate_record`,
  `plate_detect` or `face_match` returns a result in the agent runtime, qualifying results are
  queued and delivered immediately through `sentinel_emit` (nested tool call, CLI fallback).
  No prompt discipline required.
- **Path B — store scanner:** `eva bridge poll` / `sentinel_bridge_poll` reads new rows by
  row-id cursor from the perception SQLite databases (`objects.db`, `tracker.db`, `plates.db`,
  `faces.db`), queues them and drains the outbox. Runs every 2 minutes by cron job
  "Sentinel bridge poll (Path B)" via `/srv/eva-home/scripts/sentinel_bridge_poll.sh`.

## Tools (`eva bridge …`)

- `sentinel_bridge_status` — policy, outbox counts, cursors, suppressed count, last scan/error.
- `sentinel_bridge_events` — outbox rows (`status` pending/delivered/failed/dry_run, `limit`).
  CLI: `eva bridge outbox --status pending --json`.
- `sentinel_bridge_scan` — Path B scan only (`max_pages`).
- `sentinel_bridge_drain` — deliver pending events (`limit`).
- `sentinel_bridge_poll` — scan then drain (Path B runner; used by the cron script).

CLI: `eva bridge status | outbox | scan | drain | poll`.

## Policy Settings (`plugins.entries.sentinel-bridge.settings`)

- `enabled_sources` — comma list of `object,tracker,plate,face` (default all four).
- `min_confidence` (default 0.6) — applies to object and plate events; tracker/face events
  carry no confidence gate (face outcome already thresholded by face-recognizer).
- `allowed_labels` — optional comma list applied to object labels only.
- `camera_zones` — JSON map camera id → Sentinel zone id (default zone = camera id).
- `dedupe_seconds` (default 30) and `max_events_per_minute` (default 60) — flood control.
- `dry_run` — queue as `dry_run` instead of pending/delivering.
- `sources_dir` — override for perception DBs (default: sibling plugin-data directories).
- `cli_fallback` — when nested `sentinel_emit` is unavailable, deliver with the eva CLI.

## Event Kinds and Privacy

- `vision.<label>.seen` (objects), `vision.track.created` / `vision.track.lost` (tracker),
  `plate.read` / `plate.watchlist.hit` (plates), `vision.face.known` / `vision.face.unknown`.
- Plate events carry only `plate_hash` and the masked display (`XY***7`) plus watchlist label on
  hits — never the raw plate of a non-watchlisted vehicle.
- Face events carry `person_id` for consented known people and no identity for unknown
  sightings; never embeddings, never names in event details.
- Sentinel rules decide incidents/notifications; the bridge only records events.

## Operating Rules

- Check `eva bridge status` before changing policy; if `pending` grows, inspect
  `eva bridge outbox --status pending --json` for `last_error` (nested tool unavailable → CLI
  fallback error, sentinel DB downtime, etc.).
- `failed` rows stop retrying after 5 attempts; re-queue only after fixing the cause (update
  status to `pending` or insert a fresh event).
- Dry-run after enabling a new source to verify filters and dedupe before real alerts.
- Do not lower `min_confidence` or raise rate caps to mask floods; add label/zone filters.
- Changing `sources_dir`, dedupe or zones affects only the bridge — never edit the perception
  apps' databases directly.

## Verify

- `eva bridge status` — pending/delivered counts, cursors, last_scan, last_error.
- `eva bridge outbox --limit 5` — recent event kinds and status.
- `eva sentinel events --source vision --limit 5` — events that reached Sentinel.
