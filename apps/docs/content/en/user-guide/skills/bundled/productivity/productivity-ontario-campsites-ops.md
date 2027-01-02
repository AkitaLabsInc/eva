---
title: "Ontario Campsites Ops — Find Ontario Parks campsites and check live availability"
sidebar_label: "Ontario Campsites Ops"
description: "Find Ontario Parks campsites and check live availability"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Ontario Campsites Ops

Find Ontario Parks campsites and check live availability.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/ontario-campsites-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `ontario`, `parks`, `campsites`, `camping`, `availability`, `travel`, `read-only` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps-dispatch-ops`](../../bundled/productivity/productivity-maps-dispatch-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Ontario Campsites Ops

Read-only Ontario Parks campsite lookup through the `ontario-campsites` plugin (toolset
`campsites`, CLI `eva campsites ...`). It finds parks and campground maps, checks live
availability for dates and party size, and returns official booking links and rules. It never
books, holds, carts or pays for a site — the human completes every reservation on the official
Ontario Parks site or by phone.

## When to Use

- "Find a campsite in Ontario Parks for &lt;dates>." / "Is &lt;park> available July 10–12?"
- "Which Ontario Parks campgrounds are in Algonquin / Northern / Near North / Southwest and
  Central / Southeast?"
- "What are the Ontario Parks reservation rules, or when do July 29–31 bookings open?"
- Skip it for private campgrounds, conservation authorities, Parks Canada, or when the user
  wants the assistant to book or pay — this skill ends at the official booking flow.

## Quick Reference

| Need | Tool | Arguments |
|---|---|---|
| API host, verification state, cache age, safety | `campsites_status` | none |
| List parks/campground maps | `campsites_parks` | `region`, `query`, `limit` ≤ 100 |
| Check availability | `campsites_availability` | `park` or `map_id`, `start_date` YYYY-MM-DD, `nights` (default 1), `party_size` 1–6, `include_sites` |
| Rules from the official page | `campsites_rules` | none |

CLI: `eva campsites status|parks|availability|rules [--json]`.
Booking site: &lt;https://reservations.ontarioparks.ca/> · Phone: 1-888-668-PARK (7275).

## Booking Workflow (human completes the booking)

1. **Find the park/campground map.** Call `campsites_parks` with a `query` (e.g. "Mew Lake",
   "Sandbanks") or a `region`, and pick the exact `map_id`. Ontario Parks lists campground
   areas as "Park - Campground" entries (e.g. "Algonquin - Mew Lake"), so a bare park name
   often matches several maps.
2. **Pin the stay.** `start_date` is the first night (today or later, Ontario time); `nights`
   is the number of nights; `party_size` is 1–6. Checkout is `start_date + nights`.
3. **Check availability.** Call `campsites_availability` with the full park name or the
   `map_id` from step 1. If a name is ambiguous the result is `ambiguous: true` with a
   `matches` list — choose one and call again with `map_id`. Read `available_sites`,
   `partial_sites`, `unavailable_sites` and the child `maps` breakdown; set
   `include_sites: true` for the per-site list (capped at 200).
4. **Confirm on the official site.** Open `booking_url` from the result (a deep link into the
   park on reservations.ontarioparks.ca) and re-check dates, price and availability. The API
   is unofficial and holds nothing — availability can vanish between calls.
5. **Human books.** The user completes the reservation themselves on the official site or by
   phone. Never ask for their Ontario Parks login, never enter payment details, and never
   attempt an automated cart, hold or booking request.

## Key Rules (from &lt;https://www.ontarioparks.ca/reservations/rules>; confirm with `campsites_rules`)

- **Booking window:** reservations open up to five months before arrival (e.g. Jan 15 for a
  Jun 15 arrival).
- **July 29–31 arrivals:** first open March 1 at 7:00am ET; in a leap year, July 29 arrivals
  open February 29 at 7:00am ET.
- **Fees:** a non-refundable reservation fee is charged at booking; full camping fees are due
  at the time of reservation.
- **Arrival day:** reservations can be made until 9:00pm on arrival day. Check-in is after
  2:00pm and check-out is before 2:00pm.
- **People:** at most 6 people per campsite (unless one family of parents and children); the
  permit holder must be 16+ (21+ for roofed accommodation).
- **Length of stay:** car camping is 7 or 14 nights at select parks between July 1 and the
  Saturday of the Labour Day long weekend, otherwise 23 consecutive nights; backcountry 16
  nights on one site (23 total); rustic cabins and cottages 14 nights.
- **Changes:** reservations cannot be changed or cancelled more than four months before
  arrival; penalties or administration fees may apply.

## Caveats

- **Unofficial API.** Ontario Parks does not publish this JSON API. Endpoint paths and shapes
  follow public 2026 references (Camis5 client, apiclay route notes, camply GoingToCamp
  findings); live probes on 2027-01-02 hit an Azure WAF 403 captcha from this host. The plugin
  surfaces 403 as `reason: blocked` and never guesses availability. If the API changes, expect
  a clear tool error rather than data.
- **Availability is not a hold.** Counts are a snapshot at `fetched_at`; another camper can
  book the same site a second later. Always verify on the official site before promising
  anything.
- **Ambiguous names.** "Algonquin", "Sandbanks" and similar names match several campground
  maps; use the returned `matches` list and pass `map_id`.
- **Read-only, no credentials.** Never ask for or store reservation-account credentials; the
  plugin has no account, cart, hold or payment code. Do not try to make it book — its job ends
  at the official link.
- **Dates are Ontario-local.** `start_date` must be today or later in America/Toronto; the
  booking window and leap-year rules use ET.
- **Map cache.** The top-level map tree is cached for `cache_ttl_hours` (default 24 h) under
  the plugin data directory; a stale fallback is labelled `source: "stale_cache"` when a live
  refresh fails.

## Verification

- Call `campsites_status` first when something looks off: check `api.live_verified`,
  `cache.age_hours` and `cache.fresh`. `live_verified: false` means the unofficial API was not
  confirmed by a live 200 on 2027-01-02 — pair availability claims with `campsites_rules` and
  the official booking link.
- Every availability answer carries `fetched_at`, `source_url` and `booking_url`; quote
  availability as "as of &lt;fetched_at>".
- If a tool returns `ToolError` with `reason: blocked`, tell the user the live check was
  blocked and hand them the official site/phone; do not retry in a loop.
- Offline test suite: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/ontario-campsites/tests -q`
