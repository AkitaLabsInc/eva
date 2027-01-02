---
title: "Plate Reader Ops — Use when plate reads, watchlists or plate privacy matter"
sidebar_label: "Plate Reader Ops"
description: "Use when plate reads, watchlists or plate privacy matter"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Plate Reader Ops

Use when plate reads, watchlists or plate privacy matter.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/plate-reader-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `plates`, `alpr`, `vision`, `privacy`, `watchlist` |
| Related skills | [`camera-gateway-ops`](../../bundled/security/security-camera-gateway-ops.md), [`object-recognizer-ops`](../../bundled/security/security-object-recognizer-ops.md), [`sentinel-ops`](../../bundled/security/security-sentinel-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Plate Reader Ops

License plate reads with privacy defaults: unknown plates are stored as a salted SHA-256 hash
plus a masked display form; only plates on the local watch/allow/block list (or all plates when
`store_mode: plain`) are stored in readable form. Normalization is deterministic, so querying by
plate still matches hashed reads.

## When to Use

- Record a plate seen at a camera or from an external detector.
- Maintain a local watchlist (watch / allow / block).
- Query reads, summarize traffic, or check OCR availability.
- You need to verify what is stored before sharing anything externally.

## Tools (`eva plates …`)

- `plate_record` — `plate`, optional `camera`, `frame_id`, `confidence`, `jurisdiction`,
  `bbox`, `image_path`, `at`. Returns the read with `plate_display` (masked unless readable),
  `plate_hash`, `plate` (only when readable), `watchlist_hit` and `matched`.
- `plate_detect` — OCR an image with local tesseract (`frame_path`) or pass manual `plates`
  strings (no OCR). Stored via the same normalization/privacy path.
- `plate_reads` — filter `camera`, `plate` (matches hash), `watchlist_hit`, `since`, `until`,
  `limit`.
- `plate_summary` — totals, unique plates, watchlist hits, repeat passes (tracks by hash) and
  per-camera counts.
- `plate_watchlist` — `action`: `list`, `add`, `remove`; `plate`, `list_type`
  (`watch`/`allow`/`block`), `label`, `notes`.
- `plate_status` — store mode, tesseract found?, counts, DB path.

CLI: `eva plates status | record | detect | reads | summary | watchlist`.

## Privacy and Legal Guardrails

- Default `store_mode: hashed` — do not switch to `plain` casually; changing `hash_salt`
  breaks matching against existing hashed reads.
- Watchlists are local only; don't invent hits. A `watchlist_hit` is a pointer for a human to
  review, not a legal conclusion.
- OCR output is heuristic; record `confidence` honestly (lower it for OCR vs verified reads)
  and let a person confirm before acting.
- Exactly one configured tesseract binary is used, only when `plate_detect` has no manual
  plates; no network calls, no cloud OCR, no telemetry.
- Follow local privacy law and signage for plate collection; purge/retention is a local DB
  decision (delete rows you don't need).

## Verify

- `eva plates status` — mode, counts, tesseract availability.
- `eva plates record TEST123` — shows masked display + hash.
- `eva plates summary` — totals, hits, repeats.
