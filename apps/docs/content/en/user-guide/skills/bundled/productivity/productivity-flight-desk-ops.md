---
title: "Flight Desk Ops — Look up flights and airport boards with FlightAware"
sidebar_label: "Flight Desk Ops"
description: "Look up flights and airport boards with FlightAware"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Flight Desk Ops

Look up flights and airport boards with FlightAware.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/flight-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `flights`, `aviation`, `flightaware`, `aeroapi`, `aviationstack`, `travel`, `productivity` |
| Related skills | [`flightradar`](../../bundled/research/research-flightradar.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Flight Desk Ops

Flight status, airport boards and airport delays through the `flight-desk` plugin
(toolset `flight-desk`: `flight_desk_status`, `flightdesk_lookup`, `flight_board`,
`flight_airport_delays`; CLI `eva flight status|lookup|board|delays`). FlightAware AeroAPI
is primary; Aviationstack is an optional fallback.

## When to Use

- "Is flight AC101 on time / what gate and terminal?" → `flightdesk_lookup`.
- "What's arriving/departing at Toronto Pearson (YYZ/CYYZ) this afternoon?" →
  `flight_board`.
- "Are there airport-wide delays at JFK?" → `flight_airport_delays` (FlightAware only).
- A trip plan or morning brief needs current flight status, gates, or delay context.
- You need FlightAware AeroAPI data (scheduled/estimated/actual times, gates) beyond the
  community ADS-B positions covered by the `flightradar` skill.

## Tools and CLI

- `flight_desk_status` — configured providers, key presence and source (`settings` /
  `environment`), default provider, endpoints, limits and timeout. No network, no secrets.
- `flightdesk_lookup` — args: `ident` (flight ident e.g. `AC101`/`ACA101`, registration, or
  `fa_flight_id`), optional `provider` (`flightaware` | `aviationstack`).
  - FlightAware: `GET https://aeroapi.flightaware.com/aeroapi/flights/{ident}` with
    `x-apikey`; picks an in-progress flight or the one scheduled nearest to now.
  - Aviationstack: `GET https://api.aviationstack.com/v1/flights` with `access_key`,
    `flight_iata` (or `flight_icao` for three letters + digits) and `limit=5`.
  - Normalized top-level fields: `ident`, `airline`, `flight_number`, `registration`,
    `origin`/`origin_icao`/`origin_iata`/`origin_name`, `destination`/…, `status`,
    `scheduled_departure`, `scheduled_arrival`, `estimated_departure`,
    `estimated_arrival`, `actual_departure`, `actual_arrival`, `gate`, `gate_origin`,
    `gate_destination`, `terminal`, `terminal_origin`, `terminal_destination`,
    `delay_minutes`, `departure_delay_minutes`, `arrival_delay_minutes`, `cancelled`,
    `diverted`, `provider`, `query`, `count`.
- `flight_board` — args: `airport` (IATA/ICAO), `direction` (`arrivals` | `departures`),
  `limit` (1–50, default 20), optional `provider`.
  - FlightAware: `GET /airports/{id}/flights` with `start` = now − 6 h, `end` = now + 18 h,
    `max_pages=1`; merges `arrivals` + `scheduled_arrivals` (or `departures` +
    `scheduled_departures`), de-dupes by `fa_flight_id` and sorts by time. Note AeroAPI's
    `type` query parameter is `General_Aviation|Airline`, not a direction, so it is not sent.
  - Aviationstack: `/v1/flights` with `arr_iata`/`arr_icao` or `dep_iata`/`dep_icao` and
    `limit`; live rows only (`board_section: "live"`).
  - Envelope: `{ok, provider, airport, direction, limit, count, matched, window, flights}`.
- `flight_airport_delays` — args: `airport`, optional `provider` (FlightAware only).
  `GET /airports/{id}/delays`; returns airport-level `category`, `color`, `delay_seconds`,
  `delay_minutes` and `reasons`. Individual flights may be delayed without an
  airport-level delay.

CLI: `eva flight status [--json]`, `eva flight lookup <ident> [--provider …] [--json]`,
`eva flight board <airport> --direction arrivals|departures [--limit N] [--provider …] [--json]`,
`eva flight delays <airport> [--json]`. CLI failures exit 1 with `✗ …`.

**Tool-name collision:** the separate `flightradar` plugin also registers `flightdesk_lookup`.
Eva skips a plugin tool whose name is already taken, so enable only one of `flight-desk` or
`flightradar` in a profile when `flightdesk_lookup` is needed. CLI names do not conflict.

## Settings and Keys (`plugins.entries.flight-desk.settings`)

- `flightaware_api_key` (empty) — fallback env `FLIGHTAWARE_API_KEY`; sent as `x-apikey`.
- `aviationstack_api_key` (empty) — fallback env `AVIATIONSTACK_API_KEY`; sent as
  `access_key` query parameter (never logged or included in errors).
- `request_timeout_seconds` (20; clamp 5–60).

Provider selection: `provider` argument wins; omitted → FlightAware if keyed, else
Aviationstack if keyed, else `ToolError missing_key`. When both keys are configured and
`provider` is omitted, a failed FlightAware call is retried once with Aviationstack and
the result reports `fallback_from` / `fallback_error`. Explicit provider calls never fall
back. Keys are never shown in status or results.

## Source URLs, Limits and Terms

- FlightAware AeroAPI: https://aeroapi.flightaware.com/aeroapi — `/flights/{ident}`,
  `/airports/{id}/flights` (start/end; direction arrays), `/airports/{id}/delays`;
  `x-apikey` header. AeroAPI is a paid, billed-per-result-set API; check current pricing
  and terms. ICAO codes are preferred for airports; ICAO flight idents reduce ambiguity.
- Aviationstack: https://api.aviationstack.com/v1/flights — `access_key`, `flight_iata`/
  `flight_icao`, `dep_iata`/`dep_icao` or `arr_iata`/`arr_icao`, `limit`. Current docs
  state HTTPS is available on all plans (older free-tier keys may return
  `https_access_restricted` / error 105). Free plan: real-time flights only, about 100
  requests/month, non-commercial; no airport-delay endpoint.
- Plugin code MIT. No telemetry, subprocesses, cache or background work; each call fetches
  live over HTTPS.

## Privacy and Terms

Queries send only the requested flight ident or airport and time window to FlightAware
AeroAPI and/or Aviationstack, under their terms and privacy policies. Avoid adding
passenger names, booking references or other personal data to queries. Respect provider
quotas and commercial-use limits (AeroAPI is billed; Aviationstack's free plan is
non-commercial). Flight data is informational only — never use it for operational,
navigation, emergency or safety decisions.

## Practices

- **Informational only:** flight data can lag, be missing or be wrong. Never use it for
  operational, navigation, emergency or safety decisions; direct users to the airline or
  airport for authoritative info.
- **Time zones:** times are provider timestamps (UTC `Z` for AeroAPI, ISO offsets for
  Aviationstack). Convert to local time only when presenting, and say which timezone.
- **Distinguish time fields:** `scheduled_*` is the plan, `estimated_*` is the forecast,
  `actual_*` is what happened. `delay_minutes` is negative when early.
- **Airport vs flight delays:** `flight_airport_delays` reports airport-level reasons;
  absence of an airport-level delay does not mean a specific flight is on time.
- **Respect quotas/costs:** prefer one `flightdesk_lookup` or `flight_board` call over polling;
  AeroAPI charges per result set and Aviationstack's free tier has a small monthly cap.
  Do not retry 401/403 or 429 automatically.
- **Privacy:** queries send only the ident/airport and time window requested to the chosen
  provider; do not add passenger names or booking references to queries.

## Verify

- `eva flight status --json` — configured providers, default provider, no secrets.
- `eva flight lookup AC101 --json` — normalized flight fields, or a clear `missing_key` /
  `auth` ToolError.
- `eva flight board YYZ --direction arrivals --limit 10 --json` — rows with `board_section`
  and `window`.
- `eva flight delays CYYZ --json` — airport-level delay reasons (FlightAware key required).
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/flight-desk/tests -q`.
- Endpoints were verified against FlightAware's OpenAPI spec and live no-key 401 probes;
  successful provider calls require real keys.
