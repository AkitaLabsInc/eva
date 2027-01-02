---
title: "Radar Desk Ops — Check RainViewer weather-radar frames and tile URLs"
sidebar_label: "Radar Desk Ops"
description: "Check RainViewer weather-radar frames and tile URLs"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Radar Desk Ops

Check RainViewer weather-radar frames and tile URLs.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/radar-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `weather`, `radar`, `rainviewer`, `maps`, `tiles`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Radar Desk Ops

Weather-radar metadata and embeddable tile URLs through the `radar-desk`
plugin: RainViewer's keyless public Weather Maps API (past ~2 hours in
10-minute frames, optional nowcast frames) and slippy-map tile URL builder.

## When to Use

- The user asks where it is raining or wants a radar view / radar tile URL for
  a place or map (e.g. "show me radar near Toronto", "give me a radar overlay
  URL for this lat/lon").
- A weather, trip-planning or event workflow needs current radar frame
  timestamps or a ready-to-embed RainViewer tile URL.
- You need to confirm whether RainViewer is publishing past/nowcast frames
  before quoting radar imagery (`radar_frames`).
- You already converted a place to coordinates (use the `maps` skill; this
  plugin does not geocode) and need the tile x/y and URL for a zoom level.

Not for: official warnings, severe-weather decision-making, aviation or marine
navigation, precip amounts, lightning, or forecast text. For official alerts
use `weather-alerts` / `hazard-watch-ops`; for the forecast narrative use a
weather source. RainViewer is a third-party commercial service — never call it
NWS, ECCC or an official weather service.

## Tools (`eva radar …`)

All three tools live on the `radar-desk` toolset. Stdlib `urllib` only; HTTPS,
per-request timeout, descriptive User-Agent, 2 MiB JSON cap. Handlers return
`ToolError` (never raise); CLI failures exit `1` with `✗ …`.

### `radar_status`

No arguments, **no network**. Returns `{ok, plugin, version, keyless, coverage,
sources, timeout_seconds, limits, attribution, safety, disclaimers, caveats,
notes}`. Sources: RainViewer Weather Maps metadata
(`https://api.rainviewer.com/public/weather-maps.json`) and tile host
`https://tilecache.rainviewer.com`. Use this if configuration, limits or
attribution terms are in doubt.

### `radar_frames`

Arguments: `kind` (`past`, `nowcast` or `all`; default `all`), `limit` (1–30,
default 10; the most recent frames are kept, oldest-to-newest).

- Reads `https://api.rainviewer.com/public/weather-maps.json` (keyless; live
  payload was 818 bytes: `version`, `generated`, `host`, `radar.past`,
  `radar.nowcast`, `satellite.infrared`).
- Returns `{ok, kind, limit, count, matched, available: {past, nowcast,
  satellite_infrared}, version, generated, generated_iso, latest, frames, host,
  source, url, docs, attribution, note, safety}`.
- Each frame: `{time_unix, time_iso, path, kind, tile_url_template}` where
  `tile_url_template` is
  `{host}{path}/256/{z}/{x}/{y}/2/1_1.png` (scheme 2, smooth+snow).
- `count` is frames returned; `matched` is frames available for that `kind`
  before the limit; `latest` is the newest frame overall in the selected set
  (or null).
- **Nowcast is optional**: the live response on 2027-01-02 had
  `radar.nowcast: []` and `satellite.infrared: []`. `kind='nowcast'` then
  returns `count: 0` with a clear note — that is normal, not a bug.
- `kind='all'` sorts past + nowcast by frame time and keeps the newest
  `limit` frames. Malformed entries and non-RainViewer `host` values are
  ignored/fallback to `tilecache.rainviewer.com`.
- Errors: `invalid_kind`, `invalid_limit`, `network`, `http`, `rate_limited`,
  `bad_upstream_response`, `too_large`.

### `radar_tile_url`

Arguments: `lat` (−90..90), `lon` (−180..180), optional `zoom` (1–10, default
7), `size` (`256` or `512`, default 256), `color` (1–8, default 2), `smooth`
(default true), `snow` (default true), `kind` (`past`, `nowcast`, `all`;
default `all` → newest available frame).

- Fetches fresh metadata, computes Web-Mercator tile x/y for the coordinate and
  zoom, and returns `{ok, requested: {latitude, longitude, zoom, size, color,
  smooth, snow, kind}, tile: {x, y, z}, frame: {time_unix, time_iso, path,
  kind}, host, path, timestamp, size, color, options, url, tile_url_template,
  source, attribution, docs, note, safety}`.
- URL format (from RainViewer docs):
  `{host}{path}/{size}/{z}/{x}/{y}/{color}/{options}.png`, where `options` is
  `{smooth}_{snow}` (`1_1` default, `0_0` plain).
- Slippy math: `x = floor((lon+180)/360·2^z)`,
  `y = floor((1−asinh(tan(lat))/π)/2·2^z)`, clamped to `[0, 2^z−1]`; latitude
  is clamped to ±85.05112878° for the Mercator step so poles never fail.
  Reference: NYC (40.7128, −74.006) at z=7 → x=37, y=48.
- **Zoom caveat:** RainViewer's docs state a maximum zoom of 7. Zoom 8–10 is
  accepted (schema says 1–10) and a `warning` field is added; live probes at
  z=8–12 returned HTTP 200 but tiny (1,370-byte) blank placeholder PNGs. Use
  `zoom <= 7` for real imagery.
- **Color caveat:** current RainViewer docs list only scheme 2 (Universal
  Blue); live probes of schemes 0–8 on the same tile returned byte-identical
  PNGs. `color != 2` adds a `color_note` — do not promise a visible style change.
- `kind='nowcast'` with an empty nowcast array → `ToolError` `not_found`.
- **Metadata/URL only** — no image is downloaded, proxied or cached. Pass the
  URL to the user or a map client; if you need to describe what is on the radar
  you cannot do it from this plugin alone.
- Errors: `invalid_coordinates`, `invalid_zoom`, `invalid_size`,
  `invalid_color`, `invalid_option`, `invalid_kind`, `not_found`, `network`,
  `http`, `rate_limited`, `bad_upstream_response`, `too_large`.

## CLI

```text
eva radar status [--json]
eva radar frames [--kind past|nowcast|all] [--limit N] [--json]
eva radar tile LAT LON [--zoom Z] [--size 256|512] [--color 1-8]
                      [--kind past|nowcast|all] [--no-smooth] [--no-snow] [--json]
```

CLI failures exit `1` with `✗ …`. `--smooth`/`--snow` default on; `--no-smooth`
and `--no-snow` switch the options flags off.

## Source and Licence Notes (verified live 2027-01-02)

- **RainViewer Weather Maps API** (`https://api.rainviewer.com/public/weather-maps.json`):
  HTTP 200, JSON 818 bytes, `version` "2.0", `generated` 1798910429, `host`
  `https://tilecache.rainviewer.com`, `radar.past` = 13 frames (10-minute steps,
  ~2 h), `radar.nowcast` = `[]`, `satellite.infrared` = `[]`.
- **Tile probe:** `GET https://tilecache.rainviewer.com/v2/radar/<id>/256/7/37/48/2/1_1.png`
  → HTTP 200 `image/png` (~16 KB). Zoom 8–12 → HTTP 200 tiny blank placeholder
  PNGs (1,370 bytes). Schemes 0–8 on one tile → identical bytes (same MD5).
- **Docs:** `https://www.rainviewer.com/api.html`,
  `https://www.rainviewer.com/api/weather-maps-api.html` (tile format, size
  256/512, `{smooth}_{snow}`, `{lat}/{lon}` coordinate-tile variant, max zoom
  7), `https://www.rainviewer.com/api/color-schemes.html` (currently lists
  only scheme 2, Universal Blue).
- **Licence/terms:** RainViewer is a third-party commercial service (MeteoLab
  Inc.). Its FAQ says the public Weather Maps API is free for personal,
  educational and small community use, best-effort, no SLA, no hard posted
  rate limit (cache and avoid hammering); high-volume traffic, commercial
  integration, or guaranteed availability requires bespoke commercial terms.
- **Attribution is mandatory:** display credit such as "Weather data by
  RainViewer" with a link back to `https://www.rainviewer.com/` somewhere
  visible in the app or website. Do not imply RainViewer endorsement.
- Plugin code is MIT.

## Safety and Attribution Caveat

**RainViewer radar is a third-party, best-effort composite for general
situational awareness only — not for aviation, marine navigation,
severe-weather or life-safety decisions.** Official warnings from the
relevant national weather service always prevail. Frame timestamps show data
age; radar composites can lag, miss low-level or fast-changing cells, and a
clear or empty frame is not proof that no hazard exists. Never convert a radar
frame or empty nowcast into "it is safe" or into a warning of your own.

## Coverage and Quirks

- Coverage is RainViewer's global composite network; latency and quality vary
  by region. `satellite.infrared` exists in the payload but is not exposed as
  a tool (and was empty on 2027-01-02).
- **Frame paths rotate every update and expire**; always call `radar_frames`
  or `radar_tile_url` fresh instead of hard-coding a `/v2/radar/...` path.
- No image inspection: the plugin returns metadata and URL strings only. If
  the user asks "what does the radar show?", hand over the tile URL/coordinates
  and say the plugin does not render or interpret imagery.
- No geocoding and no map rendering; resolve place names with `maps` first.
- No caching, no background polling, no API key, telemetry, subprocesses,
  extra dependencies or local files; requests go only to `api.rainviewer.com`
  and `tilecache.rainviewer.com`.
- RainViewer's docs mention a `{path}/{size}/{z}/{lat}/{lon}/{color}/{options}.png`
  coordinate-tile variant; this plugin uses the explicit slippy `x/y` form so
  the tile fits standard web maps.

## Verify

```bash
eva radar status --json
eva radar frames --json
eva radar frames --kind past --limit 3 --json
eva radar tile 40.7128 -74.006 --zoom 7 --json
eva radar tile 40.7128 -74.006 --zoom 10 --size 512 --color 6 --no-snow --json  # warning + color_note
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/radar-desk/tests -q
```

Live probe (2027-01-02): weather-maps.json → 200 (818 bytes, 13 past, 0
nowcast); NYC tile z=7 → 200 `image/png` (~16 KB); zoom 8–12 → 200 blank
placeholder PNGs (1,370 B); docs list only color scheme 2.
