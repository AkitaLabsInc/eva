---
title: "Seaway Bridges — Check Seaway bridge status, closures and vessel arrivals"
sidebar_label: "Seaway Bridges"
description: "Check Seaway bridge status, closures and vessel arrivals"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Seaway Bridges

Check Seaway bridge status, closures and vessel arrivals.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/seaway-bridges` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Travel`, `Bridges`, `St. Lawrence Seaway`, `SLSMC`, `Ontario`, `Quebec` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`border-waits`](../../bundled/productivity/productivity-border-waits.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Seaway Bridges Skill

Quote official St. Lawrence Seaway Management Corporation (SLSMC) bridge status before
driving across the Welland Canal or the St. Lawrence River bridges around Montreal. The
`seaway-bridges` plugin reads the five official regional HTML pages (no JSON API) through
toolset `bridges`: `bridges_status`, `bridges_closures` and `bridge_lookup`. Statuses keep
the site's own wording and are normalised to `available`, `raising_soon`, `unavailable` or
`unknown`; planned closures come with the site's notice text and link.

## When to Use

- "Are the Welland Canal bridges open right now?"
- "Which St. Catharines bridge is raised?" / "Is Lakeshore Rd (Bridge 1) up?"
- "Is the Victoria Bridge raising soon?"
- "Any planned bridge closures on the Seaway this week?"
- "When is the next arrival at CP Railway Bridge 7A?"
- Choosing between bridges in St. Catharines / Thorold, Port Colborne, Salaberry /
  Beauharnois / Suroît, Montreal South Shore or Kahnawake.

## Prerequisites

- The `seaway-bridges` plugin enabled (catalog: `eva plugins install seaway-bridges --enable`;
  from source: `eva plugins install file:///abs/path/eva-market --ref <sha> --enable`).
- No API key or account. If the `bridges_*` / `bridge_lookup` tools are missing, the plugin
  is not enabled.

## Quick Reference

| Need | Tool | CLI |
|---|---|---|
| Status of all bridges or one region | `bridges_status(group=…)` | `eva seaway-bridges status [--group …]` |
| Planned closure notices | `bridges_closures(group=…)` | `eva seaway-bridges closures [--group …]` |
| Find a bridge by partial name | `bridge_lookup(query, group=…)` | `eva seaway-bridges lookup QUERY [--group …]` |

Groups (canonical ids): `st-catharines-thorold`, `port-colborne`,
`salaberry-beauharnois-suroit`, `montreal-south-shore`, `kahnawake`; `all` = all five.
CLI short aliases: `sct`, `pc`, `sbs`, `m`, `k`. Tool calls accept only the canonical ids
plus `all`.

| Group | Bridges typically listed |
|---|---|
| `st-catharines-thorold` | Lakeshore Rd (Bridge 1), Carlton St. (Bridge 3A), Queenston St. (Bridge 4), Glendale Ave. (Bridge 5), Highway 20 (Bridge 11) |
| `port-colborne` (page title "Colborne") | Main St. (Bridge 19), Mellanby Ave. (Bridge 19A), Clarence St. (Bridge 21) |
| `salaberry-beauharnois-suroit` | St-Louis-de-Gonzague Bridge, Larocque Bridge (Salaberry-de-Valleyfield) — card layout with lift forecasts |
| `montreal-south-shore` | Victoria Bridge Downstream, Victoria Bridge Upstream (Cycling Path), Sainte-Catherine/RécréoParc Bridge |
| `kahnawake` | CP Railway Bridge 7A, CP Railway Bridge 7B |

## Reading the statuses

| Published wording | `state` | Meaning |
|---|---|---|
| `Available` | `available` | Passable now. At St. Catharines / Thorold, green means the site expects it to stay available for the next 15 minutes ("TAKE THE GREEN"). |
| `Available (raising soon)` | `raising_soon` | Still passable, but a lift is anticipated within ~15 minutes (yellow). `available` is true and `raising_soon` is true. |
| `Unavailable (raised since 17:40)` | `unavailable` | Raised / closed; `raised_since` holds `17:40`. |
| no status text / unrecognised | `unknown` | Page omitted or changed the wording; **never** assume open. |

- `status` is the site's raw wording; `state` is the normalised value; `available` is true
  only for `available` / `raising_soon`.
- `next_arrival` is the `HH:MM` from the legacy pages' "Next Arrival" line (null for `----`);
  `lift_forecast` is the card-layout lift text such as `No anticipated bridge lifts` or lift
  times. `signal` is the page colour (`green` / `yellow` / `red`), used only when the text is
  missing or unrecognised.
- Planned closures live in `closures[]`: `text` is the notice as published, `bridge` the name
  parsed from `"<name> Closure. …"` (or null), `url` the notice link on
  `seaway-greatlakes.com` (detail pages are not fetched).

## Procedure

1. **Pick the group.** Welland Canal / Niagara → `st-catharines-thorold` and `port-colborne`.
   Quebec → `salaberry-beauharnois-suroit`, `montreal-south-shore`, `kahnawake`. If the user
   names no region, use `group='all'` (one cached GET per page) or run `bridge_lookup` first.
2. **Find the exact bridge.** `bridge_lookup` matches a name substring ignoring case, accents
   and punctuation: `"bridge 4"` → `Queenston St. (Bridge 4)`, `"recreo"` →
   `Sainte-Catherine/RécréoParc Bridge`, `"7a"` → `CP Railway Bridge 7A`. `count: 0` means no
   bridge name contains that substring — it is not an error.
3. **Quote the published wording and the fetch time.** Report `status` verbatim (e.g.
   "Unavailable (raised since 16:31)") plus `next_arrival` / `lift_forecast` when non-null,
   and say when Eva retrieved the page (`groups.<id>.fetched_at`). The site publishes no
   server timestamp — its "Last refreshed at" line is the visitor's browser clock.
4. **Check closures separately.** `bridges_closures` returns only the planned notices the
   site chooses to post; emergency, weather or last-minute lifts may not appear. Quote the
   notice text verbatim and include the link when present.
5. **Handle stale or partial data honestly.** `groups.<id>.stale: true` means the live refresh
   failed and a cached page is shown (`error` says why). With `group='all'`, `complete: false`
   and `errors` mean some page(s) could not be loaded while the rest are current — never
   present a partial answer as complete.
6. **Don't guess.** If the tool errors or a bridge is absent, say so; do not estimate a
   status, arrival time or closure window.

## Vessels in transit (order of turn)

Bridge status alone does not say whether a ship is in the canal. SLSMC's
official queue — &lt;https://seaway-greatlakes.com/vessel-transit/order-of-turn> —
lists vessel, direction, last location + ATA, next location + ETA per lock.
Use it for "what boats are on the Welland Canal / Seaway right now", and quote
its timestamps. `next_arrival` null/`----` on a bridge means no arrival is
scheduled at that bridge; a vessel can still be inside a lock chamber.

**Winter operations matter:** regular transits usually end in late December.
After that, movements need prior written agreement and every ship must be
clear by the deadline in the current SLSMC notice (noon on Jan 10 in the
2025/26 and 2026/27 seasons; reopening targeted ~Mar 22) — always confirm the
current notice dates rather than quoting last season's. Worked 2027-01-02:
G3 MARQUIS upbound at Lock 1 and ALGOMA ENDEAVOUR holding nearby (AIS ~16:42Z),
EVANS SPIRIT downbound and already out of the canal that morning.

When no MarineTraffic API key is configured (see `vessel-watch-ops`), public
AIS mirrors fill the gap with timestamps: FreighterLog's live Seaway transit
schedule, BoatNerd's passage log, and independent Welland Canal trackers.
Attribute the mirror and never present AIS dots as official lock records.

## Pitfalls

- **HTML scraping, no API.** The pages are official HTML with two layouts (table `#grey_box`
  and card `div.bridge-item`); a redesign makes the parser return a `fetch_failed` error
  saying the markup may have changed. Report the failure; never substitute a guess.
- **No server timestamp.** Do not quote "Last refreshed at" — it comes from client-side
  `sysTime()` in the visitor's browser. Use `fetched_at` (UTC, when Eva retrieved the page).
- **"Available (raising soon)" is not "unavailable".** The bridge is passable now
  (`state: raising_soon`, `available: true`) but a lift is expected within ~15 minutes; quote
  the wording instead of flattening it to "open".
- **`unknown` is not open.** If status text is missing or changed, `state` is `unknown` and
  `available` is false — tell the user the page did not publish a status.
- **Predicted arrivals and lifts are estimates.** `next_arrival` and `lift_forecast` are
  SLSMC's own short-horizon predictions and can shift with wind, current and marine traffic;
  the site's FAQ says as much. Do not present them as guaranteed.
- **Closure notices are not exhaustive.** Only posted notices are returned; detail pages are
  not fetched, and the card-layout page shows no outage section when none exists.
- **Cache is short (45 s default).** Status changes quickly; pass `refresh=true` (CLI
  `--refresh`) when the user needs the page fetched now, e.g. after a known lift.
- **Tool group argument is strict.** Use canonical ids or `all` in tool calls; short aliases
  (`sct`, `pc`, `sbs`, `m`, `k`) are CLI/service conveniences. `bridge_lookup` searches bridge
  names only — it is not a general place search.
- **Informational only.** SLSMC's disclaimer applies: unexpected events happen; not for
  emergency, safety, navigation or legal decisions.

## Verification

- Every quoted status has a bridge name, the group, the raw `status` wording and `fetched_at`
  from the tool result.
- Any "raising soon" / "unavailable" claim maps to a matching `state`; `raised_since` and
  `next_arrival` are quoted only when non-null.
- Closures are quoted from `closures[].text` (never paraphrased into a timespan the notice did
  not state); `url` points at `seaway-greatlakes.com`.
- If `stale: true`, `complete: false` or `errors` appeared, the answer says the reading is
  cached/partial and why.
