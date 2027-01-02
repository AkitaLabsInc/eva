---
title: "Mechanic Desk Ops — Decode VINs, recalls, complaints, safety, OBD triage"
sidebar_label: "Mechanic Desk Ops"
description: "Decode VINs, recalls, complaints, safety, OBD triage"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Mechanic Desk Ops

Decode VINs, recalls, complaints, safety, OBD triage.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/mechanic-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `automotive`, `mechanic`, `vin`, `recalls`, `complaints`, `safety-ratings`, `fuel-economy`, `obd2`, `diagnosis`, `nhtsa`, `research` |
| Related skills | [`recall-watch-ops`](../../bundled/research/research-recall-watch-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Mechanic Desk Ops

Vehicle lookup and triage through the `mechanic-desk` plugin: NHTSA vPIC VIN
decode, US NHTSA recalls, owner complaints, 5-star safety ratings, EPA fuel
economy, and OBD-II / symptom triage. All sources are keyless public APIs, and
the CLI root is `eva mechanic` (no conflict with built-in Eva commands; checked
statically against `eva --help` 2027-01-02). Canadian recalls are an honest
link-only note, not live records.

## When to Use

- Decode a VIN before buying a car, ordering parts, or checking coverage.
- Look up recalls and complaints for a make/model/year (US, plus Canada link).
- Compare safety ratings between body styles or drivetrains.
- Find EPA city/highway/combined MPG and annual fuel cost for a year/make/model.
- Read an OBD-II code (e.g. P0301) or triage a symptom (overheating, brake
  noise, no-start, misfire, check-engine light, fluid leaks, A/C, transmission,
  vibration, exhaust smoke).
- Check source coverage, limits, attribution and caveats (`mechanic_status`,
  offline).

Not for: repair procedures, parts pricing/ordering, VIN history/theft checks,
smog/registration rules, or Canadian recall records (use the official portal).
This is general information — not an in-person diagnosis.

## Tools (`eva mechanic …`)

All seven tools live on the `mechanic-desk` toolset. Handlers return a dict on
success and `hermes_sdk.ToolError` (never raise) on failure; CLI errors exit `1`
with `✗ …`. Stdlib `urllib` only (HTTPS, default 20 s timeout, 2 MiB cap, UA);
no keys, telemetry, subprocesses, local files or cache.

### `mechanic_status`

No arguments, **no network**. Returns `{ok, plugin, version, keyless,
verified_date, coverage, sources, links, limits, config, caveats, notes}`.
Use it to confirm supported sources, the Canada link-only status, timeouts,
complaint/fuel limits and attribution.

### `mechanic_vin`

Argument: `vin` (17 characters, letters/digits only, no `I`, `O` or `Q`;
case-insensitive). Local validation returns `ToolError invalid_vin` before any
network call.

Calls NHTSA vPIC `DecodeVinValuesExtended` and returns flat fields: `{ok, vin,
make, model, model_year, trim, body_class, vehicle_type, engine_cylinders,
displacement_l, engine_hp, engine_model, engine_configuration,
fuel_type_primary, transmission_style, transmission_speeds, drive_type,
plant_country, plant_city, plant_state, manufacturer, gvwr, series, doors,
missing_fields, warnings, note, source, retrieved_at}`.

- Missing NHTSA values are `null` and listed in `missing_fields`; they mean
  NHTSA has no data, not that the feature is absent.
- `warnings` carries vPIC `ErrorCode`/`ErrorText` (e.g. bad check digit) and
  `AdditionalErrorText`.
- If make/model/year all fail to decode, the warning says so; re-check the VIN
  or use vPIC manually.

### `mechanic_recalls`

Arguments: `make`, `model`, `year` (required), `country`:
`us` | `canada` | `both` (default `both`).

- `us`: NHTSA `recallsByVehicle?make=&model=&modelYear=` (parameter is
  `modelYear`, never `year`). Each normalized recall: `{country:'US',
  campaign_number, manufacturer, component, summary, consequence, remedy,
  notes, report_received_date (YYYY-MM-DD), park_it, park_outside,
  over_the_air_update, make, model, model_year}`.
- `canada`: `status: 'link_only'`, `complete: false`, `count: null`,
  `recalls: []`, links to &lt;https://recalls-rappels.canada.ca/en> and the
  open.canada.ca CKAN dataset. No Canadian records are fetched.
- `both` (default): US records plus the Canada link-only block; top-level
  `status: 'partial'`, `complete: false`; `count`/`recalls` cover US records.
- Returns `{ok, query, country, status (ok|partial|link_only), complete, count,
  recalls, us, canada, warnings, links, notes, retrieved_at}`.
- **`recallsByVin` is not used:** it returns HTTP 403 `Missing Authentication
  Token`; recalls are by make/model/year only. Always confirm coverage for a
  specific VIN on the official NHTSA/Transport Canada site.
- NHTSA returns HTTP 400 for unrecognized make/model/year combinations
  (`ToolError bad_request`); check spelling.

### `mechanic_complaints`

Arguments: `make`, `model`, `year`, optional `limit` 1–20 (default 10; larger
values capped at 20 with `limit_capped: true` and a warning).

Fetches NHTSA `complaintsByVehicle` (~245 records / 270 KB for 2020 Honda
Civic) and returns `{ok, query, limit, limit_capped, count, matched,
total_reported, complaints, component_counts, summary, warnings, note, source,
retrieved_at}`.

- `component_counts` covers **all** matched records (not just the recent
  slice); known compound names such as `FUEL SYSTEM, GASOLINE` and
  `SERVICE BRAKES, HYDRAULIC` are kept intact.
- `summary`: `{crash_complaints, fire_complaints, injuries, deaths}` over all
  matched records.
- Each complaint: `{odi_number, date_of_incident, date_complaint_filed,
  components (list), components_raw, summary_short (<=300 chars), crash, fire,
  injuries, deaths, manufacturer}` sorted newest filing date first.
- `count` = returned; `matched` = records fetched; `total_reported` = NHTSA's
  count. Complaints are self-reported, unverified — never call them a defect
  rate.

### `mechanic_safety`

Arguments: `make`, `model`, `year`. Returns `{ok, query, count, variants,
total_found, truncated, warnings, note, source, retrieved_at}` with up to 12
variants. Each variant: `{vehicle_id, description, detail_available, overall,
front_crash_overall, front_crash_driver, front_crash_passenger,
side_crash_overall, side_crash_driver, side_crash_passenger, side_pole,
rollover, rollover_possibility, dynamic_tip_result, esc,
forward_collision_warning, lane_departure_warning, complaints_count,
recalls_count, investigation_count, not_rated_fields, notes, model_year, make,
model}`.

- Stars are 1–5 integers or `null`; strings like `"Not Rated"`/blank are
  **null, not zero stars** and listed in `not_rated_fields`.
- A failed detail request keeps the variant with `detail_available: false` and
  notes; it does not abort other variants.
- No variants is a normal `count: 0` result with a note, not an error.
- Ratings cover NHTSA crashworthiness/rollover tests only, not reliability.

### `mechanic_fuel`

Arguments: `year` (1984–2035; EPA data verified 1984–2027), `make`, `model`.
Model is matched case-insensitively and punctuation-tolerantly against EPA
menu names: `civic` → `Civic 2Dr`, `Civic 4Dr`, `Civic 5Dr`; `crv` → `CR-V AWD`
and `CR-V FWD`; exact match narrows. At most 4 matched models and 24 variants
(setting `fuel_max_variants`) per call.

Returns `{ok, query, matched_models, all_matched_model_count, option_count,
count, limit, truncated, failed_details, variants, warnings, source, note,
retrieved_at}`. Each variant: `{vehicle_id, menu_model, option, year, make,
model, base_model, city_mpg, highway_mpg, combined_mpg, mpg_unit (MPG|MPGe),
fuel_type, fuel_type_secondary, annual_fuel_cost_usd, transmission, cylinders,
displacement_l, drive, vehicle_class}`.

- Values come from fueleconomy.gov menus + vehicle detail; optional values
  are `null` when EPA omits them.
- Single-option menus arrive as an object instead of a list; handled.
- EPA MPG is a laboratory estimate; annual fuel cost uses EPA assumptions.
- `year_not_found` for 2028+ (no menu), `make_not_found`, `model_not_found`
  (message lists available models), `no_data` when menus/options/details empty.

### `mechanic_diagnose`

Arguments: `code` and/or `symptom` (at least one). `code` must match
`^[PBCU][0-3][0-9A-F]{3}$` (e.g. `P0301`, `B1234`, `C0035`, `U0100`); invalid
syntax → `ToolError invalid_code`. Symptom text is matched to 11 keys and
aliases; unknown text → `ToolError unknown_symptom` listing the keys.

**Code lookup order:**

1. Embedded curated subset (36 common codes: P0101/P0106/P0113/P0117/P0128/
   P0133/P0135/P0141/P0171/P0172/P0174/P0175/P0299/P0300/P0301–P0306/P0325/
   P0335/P0340/P0401/P0420/P0430/P0442/P0455/P0500/P0507/P0562/P0700/P0715/
   P0741/U0100/C0035) — offline, meaning/system/severity/causes/checks/urgency.
2. Live `anetesa/obd2-fault-codes` JSON (CC BY 4.0, 298 codes: 290 P + 8 U) for
   other valid P/U codes — English name, system, severity (`low`→`ok to drive`,
   `medium`→`soon`, `high`→`stop driving now`); causes/checks derived from
   system.
3. Live `Wal33D/dtc-database` generic family file (`p_codes.txt`, `b_codes.txt`,
   `c_codes.txt`, `u_codes.txt`; MIT) for other valid P/B/C/U codes; only the
   family file is fetched.

If datasets are unreachable or the code is absent, returns `ok: true,
found: false, meaning: null` with family-level causes/checks, `code_scope`
(often `manufacturer-specific/reserved`), warnings naming failed sources and
links out. Never invent a meaning for a code.

Code result fields: `{ok, mode:'code', code, found, meaning, system, severity,
likely_causes, checks, urgency, code_scope, links, source, coverage, warnings,
caveats, disclaimer}`.

**Symptom keys (11):** `no_start_battery`, `overheating`,
`brake_squeal_grinding`, `check_engine_light`, `misfire_rough_idle`,
`oil_leak_burning_smell`, `coolant_leak`, `ac_not_cold`,
`transmission_slipping`, `vibration`, `exhaust_smoke`. Aliases include
"won't start", "brakes grinding", "CEL", "rough idle", "burning smell",
"A/C blowing warm", "steering wheel shakes", "white smoke from exhaust" and
the literal task-style labels ("no-start/battery", "brake squeal/grinding",
"misfire/rough idle", "oil leak/burning smell").

Symptom result: `{ok, mode:'symptom', symptom, title, matched_query,
likely_causes, checks, urgency, see_a_professional, stop_driving_now_if,
links, caveats, disclaimer}`. `urgency` is one of `stop driving now`, `soon`,
`ok to drive`.

When both are given: `mode:'code+symptom'`, top-level `code`, `meaning`,
`symptom`, merged causes/checks/links, urgency = the more severe, plus nested
`code_result` and `symptom_result`.

### ToolError reasons

`invalid_vin`, `invalid_make`, `invalid_model`, `invalid_year`,
`invalid_country`, `invalid_limit`, `invalid_code`, `unknown_symptom`,
`missing_query`, `not_found`, `bad_request`, `forbidden`, `rate_limited`,
`http`, `network`, `bad_upstream_response`, `too_large`, `year_not_found`,
`make_not_found`, `model_not_found`, `no_data`, `error`.

## Workflow: VIN → recalls → complaints → safety → diagnose → repair

1. **Decode the VIN.** `eva mechanic vin <VIN> --json` (or `mechanic_vin`).
   Confirm the returned make/model/year/engine matches the vehicle and the
   user's paperwork. If `warnings` mention a check-digit failure, re-read the
   VIN from the door jamb/title before trusting it. Carry `make`, `model` and
   `model_year` into the next calls. Missing fields are null — do not fill them
   from memory.
2. **Check recalls.** `eva mechanic recalls --make MAKE --model MODEL --year
   YEAR` (default `country=both`; use `--country us` to skip the Canada block).
   Report `park_it` / `park_outside` / `over_the_air_update` flags, campaign
   numbers and remedies. For Canadian owners, say plainly that records were
   not fetched and give the `recalls-rappels.canada.ca` link — never imply the
   vehicle has no Canadian recalls. Remind the user to confirm coverage by VIN
   with the manufacturer or official portal.
3. **Review complaints.** `eva mechanic complaints --make … --model … --year …
   --limit 10`. Use `component_counts` and `summary` for patterns (e.g.
   electrical or fuel-system complaints), then read recent `summary_short`
   entries for context. State that complaints are self-reported and unverified.
4. **Compare safety ratings.** `eva mechanic safety --make … --model … --year …`.
   Compare variants by `description`; treat `null`/`not_rated_fields`
   as unreported, never as zero stars.
5. **Check fuel economy if relevant.** `eva mechanic fuel --year … --make …
   --model …`. If multiple trims match, show the variants (id, option) and
   MPG/cost; remind the user these are EPA lab estimates.
6. **Diagnose the symptom or code.** `eva mechanic diagnose --code P0301` and/or
   `--symptom "overheating"` (or positional `eva mechanic diagnose P0301`).
   Quote the meaning, likely causes, quick checks and urgency. For valid but
   not-found codes (e.g. B1234), say the generic datasets do not cover it and
   point to factory scan tools/service information. For symptoms, lead with the
   urgency and `stop_driving_now_if` red flags, then checks and when to see a
   professional.
7. **Repair planning.** Turn the output into a short owner/technician brief:
   vehicle identity (VIN/year/make/model/engine), open recalls with campaign
   numbers, relevant complaint patterns, safety-rating context, the code/
   symptom triage, checks to perform (cheapest/safest first), urgency, and
   what needs an in-person professional. Never promise a repair outcome or
   tell the user to keep driving when urgency is `stop driving now`.

## Safety caveats

- **Not a diagnosis.** OBD-II codes identify circuits/systems, not proven
  failed parts. Symptom triage is general and may miss vehicle-specific causes.
  An in-person inspection by a qualified technician is the source of truth.
- **Safety first.** Urgency `stop driving now` means pull over safely, shut
  off/avoid further driving, and arrange a tow/professional inspection. Red
  flags include flashing check-engine light, overheating/temperature in red,
  smoke/flames/strong burning smell, brake grinding or soft pedal, steering
  trouble, fuel smell/leak, oil-pressure or coolant-loss warnings.
- **Do not DIY safety systems.** Airbags/SRS, high-voltage/EV systems, fuel
  systems, A/C refrigerant (recovery is regulated) and braking/steering
  components need trained technicians and proper equipment. Do not probe
  airbag squibs with an ordinary multimeter.
- **Radiator caps:** never open a hot cooling system; wait until cold.
- **Complaints/recalls:** complaints are unverified owner reports; recalls are
  make/model/year records — a VIN-specific check with NHTSA/Transport Canada is
  authoritative.
- **Ratings and MPG:** NHTSA stars cover crash/rollover tests only; EPA MPG is
  a laboratory estimate, not a guarantee.
- **Attribution:** live OBD data from anetesa/obd2-fault-codes (CC BY 4.0) must
  keep the credit `Fault code names: AI ELM (aielm.online), CC BY 4.0`;
  Wal33D/dtc-database is MIT (Copyright (c) 2024 Wal33D (Waleed Judah)). The
  embedded subset is limited coverage.

## Verify

```bash
eva mechanic status --json
eva mechanic vin 1HGCM82633A004352 --json
eva mechanic recalls --make honda --model civic --year 2020 --country us --json
eva mechanic recalls --make honda --model civic --year 2020   # US + Canada link-only
eva mechanic complaints --make honda --model civic --year 2020 --limit 5 --json
eva mechanic safety --make honda --model civic --year 2020 --json
eva mechanic fuel --year 2020 --make Honda --model civic --json
eva mechanic diagnose --code P0301 --json
eva mechanic diagnose --symptom "brake squeal/grinding" --json
eva mechanic diagnose --code P0562 --symptom overheating --json

# offline tests (no network), from the Eva checkout:
cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv \
  uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 \
  python -m pytest /srv/eva-market/plugins/mechanic-desk/tests -q
```

Live verification 2027-01-02: sample VIN 1HGCM82633A004352 decoded to a 2003
Honda Accord EX-V6 (3.0 L V6, 240 hp, `drive_type` missing; HTTP 200); 2020
Honda Civic returned 5 US recalls (campaign 21V215000 etc.), 245 complaints,
and 2 safety-rating variants (VehicleId 14819 2 DR FWD and 14483 4 DR FWD, both
5★ overall/front/side/rollover); 2020 Honda Civic 4Dr returned 6 EPA options
(vehicle 42149: 30/38/33 MPG, Regular Gasoline, $1,550/yr); open.canada.ca
CKAN `package_search` returned 39 packages for `motor vehicle safety recalls`
but Transport Canada CSV/API hosts timed out and the 60-day CSV is ~11.75 MB,
so Canada is link-only; anetesa OBD JSON returned 298 codes (CC BY 4.0), Wal33D
generic files returned p/b/c/u text lists (MIT), and curated P0301 / live P0010
lookups plus `B1234` (valid but manufacturer-specific, found=false) behaved as
documented.
