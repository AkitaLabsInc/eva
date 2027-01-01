---
title: "Highway Cameras — Find Ontario 511 highway cameras and snapshots"
sidebar_label: "Highway Cameras"
description: "Find Ontario 511 highway cameras and snapshots"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Highway Cameras

Find Ontario 511 highway cameras and snapshots.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/highway-cameras` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Travel`, `Ontario`, `511`, `Highway Cameras`, `Traffic`, `Snapshots` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Highway Cameras Skill

Look at Ontario's highways through the official **Ontario 511** camera network: find
camera sites by roadway or place, inspect their views, and download the current JPEG still
from a camera feed. Everything runs through the `highway-cameras` plugin (toolset
`cameras`: `cameras_search`, `cameras_near`, `camera_info`, `camera_snapshot`), which pulls
from the same public Ontario 511 feed the 511on.ca map uses. Unlike a generic image search,
every result identifies the exact camera site and view and saves the image to a local file
you can open.

## When to Use

- "What do the roads look like on Highway 401 near Quinte West right now?"
- "Show me a camera near Barrie / around Toronto / within 30 km of Ottawa."
- "Grab a snapshot of the QEW at Thompson Road."
- "Which Ontario 511 cameras cover Highway 417 in Ottawa?"
- Checking winter conditions, congestion, construction or closures at a specific location
  before a drive — then saving the frame for reference.

## Prerequisites

- The `highway-cameras` plugin enabled (catalog: `eva plugins install highway-cameras
  --enable`; from source: `eva plugins install file:///abs/path/eva-market --ref <sha>
  --enable`, or copy the plugin dir into `$HERMES_HOME/plugins/` and enable it).
- No API key is required: the plugin uses the keyless public camera list. If an optional
  `ONTARIO_511_API_KEY` is configured in the profile `.env`, it is used for the developer
  API but never printed.
- If the `cameras_*` / `camera_*` tools are missing, the plugin is not enabled.

## Quick Reference

| Need | Tool | CLI |
|---|---|---|
| Search by roadway/location/text | `cameras_search(query=…, roadway=…, location=…, region=…, county=…)` | `eva highway-cameras search [QUERY] --roadway … --region …` |
| Cameras near a place | `cameras_near(place="Barrie, Ontario", radius_km=25)` | `eva highway-cameras near "Barrie, Ontario" --radius-km 25` |
| Cameras near a coordinate | `cameras_near(lat=44.39, lon=-79.69, radius_km=25)` | `eva highway-cameras near --lat 44.39 --lon -79.69` |
| Details + view list for one camera | `camera_info(camera="157")` | `eva highway-cameras info 157` |
| Download a JPEG snapshot | `camera_snapshot(camera="157", view="Looking West")` | `eva highway-cameras snapshot 157 --view "Looking West"` |

## Identifying cameras and views

- **Camera-site id** (`id`, e.g. `157`) is the camera location. `camera_info` and
  `camera_snapshot` both accept it.
- **View image id** (`views[].image_id`, e.g. `455`) is one still from that site; its draw
  URL is `https://511on.ca/map/Cctv/<image_id>`. Many sites have several views
  (`Looking Down`, `Looking North`, `Looking South`, `Toronto Bound`, …); some have one
  view with no description.
- **A bare number** given to `camera_info` / `camera_snapshot` is matched to camera-site
  ids first and only then to view image ids — the ids overlap, so pass `image_id` or
  `view` to pick a view unambiguously.
- **Name lookup** accepts a source id (`CR-1`) or a location fragment
  (`QEW West of Thompson Road`). A near tie returns an `ambiguous` error listing the
  candidates — e.g. `Highway 401 and Gardiners Road` is two distinct sites (#728, #729);
  use a numeric id or a fuller location instead of guessing.
- **Default view warning**: without `image_id`/`view`, `camera_snapshot` fetches the first
  available view in feed order, which is often `Looking Down` rather than a direction of
  travel. When the user wants to see traffic coming or going, name the view explicitly
  (`--view "Looking West"`, `"Toronto Bound"`, …).
- `direction` is published as `Unknown` and `city` is empty for every camera in the live
  feed; use `county` / `region` (e.g. `Hastings`, `Eastern`) for geography.

## Procedure

1. **Find the camera.** Use `cameras_search` with a roadway filter (`roadway="Highway
   401"`, `"401"`, `"QEW"`), location words (`location="Thompson Road"`), a region, or a
   free-text `query`. When the user gives an area rather than a road, use `cameras_near`
   with `place` (geocoded through OpenStreetMap Nominatim, Ontario first) or explicit
   `lat`/`lon`. Results carry `id`, `views[].image_id`, coordinates and the snapshot URL.
2. **Check the view list.** `camera_info(camera=…)` returns every view with its
   description, availability and `image_url`, plus `matched_by` so you can confirm what
   the reference resolved to. Disabled/blocked views are listed but cannot be downloaded.
3. **Download the still.** `camera_snapshot(camera=…, image_id=… | view=…)` saves a JPEG
   to `<plugin data dir>/snapshots/camera-<camera>-view-<image>-<UTC timestamp>.jpg` and
   returns its absolute `path` along with `bytes`, `image_url` and `fetched_at`. Open the
   path to inspect the image.
4. **Quote the attribution.** Any reply that shows Ontario 511 data or an image should
   credit **Ontario 511 (https://511on.ca) — Open Government Licence - Ontario**. Never
   add or imply an Ontario 511 logo — the plugin does not bundle one.

## Pitfalls

- **Never invent a camera or a picture.** If `cameras_search`/`cameras_near` returns no
  match, or `camera_snapshot` reports `not_found` / `view_not_found` / `bad_image`, say
  so; do not describe a scene you did not download.
- **Images are live and can be stale or offline.** A snapshot shows whatever Ontario 511
  was serving at `fetched_at` — it may be dark, fogged, occluded or cached. Check
  `fetched_at` before treating it as current; for conditions also consider weather and
  traffic sources.
- **Disabled/blocked views are not downloadable** (`image_unavailable`) and a non-JPEG
  response is rejected (`bad_image`) rather than saved.
- **Geocoded places are approximate.** `cameras_near(place=…)` uses the place's mapped
  centre and straight-line `distance_km` (not driving distance); for a precise corridor
  use explicit `lat`/`lon` or a camera id.
- **The developer API key is optional and secret.** `ONTARIO_511_API_KEY` lives in the
  profile `.env` via Eva secrets; never ask the user to paste it into chat, and never echo
  it. A failed keyed request transparently falls back to the keyless public list.
- **`land` / `direction` / `city` in the feed are unreliable.** Do not claim a camera is
  northbound or in a city unless a field actually says so.
- **Place lookups contact OpenStreetMap Nominatim**, so credit `© OpenStreetMap
  contributors (Nominatim, ODbL)` alongside any geocoded location you quote.

## Verification

- Every camera id, image id and path in the answer comes from a tool result, not memory.
- Snapshot paths exist and were returned by `camera_snapshot` with `bytes > 0`.
- Quoted images carry the Ontario 511 attribution (and a fetch time) exactly as returned.
- If `catalog.stale` is true, the answer says the camera catalogue came from cache and why
  the refresh failed (`cache_error`).
