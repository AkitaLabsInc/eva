---
title: "Car Owner Desk Ops — Car ownership: history, insurance, rentals, roadside"
sidebar_label: "Car Owner Desk Ops"
description: "Car ownership: history, insurance, rentals, roadside"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Car Owner Desk Ops

Car ownership: history, insurance, rentals, roadside.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/car-owner-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `automotive`, `car-ownership`, `insurance`, `rentals`, `roadside`, `canada`, `research` |
| Related skills | [`auto-parts-desk-ops`](../../bundled/research/research-auto-parts-desk-ops.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Car Owner Desk Ops

Car-ownership helpers through the `car-owner-desk` plugin (toolset `owner`):
vehicle-history links, insurance regulator links and factors, rental search
links and checklist, CAA/AAA roadside links and phone numbers, and owner
forums. Every tool is static — **no network requests, no quotes, no prices, no
reports fetched**. Nothing here is legal, insurance, financial or safety
advice.

## When to Use

- "How do I check this used car's history?" / "Is this VIN valid?" — history
  links for CARFAX Canada/US, NMVTIS, Ontario UVIP, ICBC, NICB, NHTSA decoder.
- "What should I know about insurance in Ontario / California?" — regulator
  links and a rate-factor checklist (not quotes).
- "Help me plan a rental car" — curated search links, optional KAYAK pre-fill
  and a booking checklist.
- "Who do I call for roadside assistance in Nova Scotia / the US?" — verified
  CAA/AAA links and numbers.
- "Where do Toyota Camry owners talk?" — curated forum directory and Reddit
  search links.

Not for: pulling credit reports, buying history reports, quoting insurance,
fetching rental prices, dispatching a tow, or giving legal/insurance/safety
advice. In an emergency call **911** first.

## Prerequisites

- `car-owner-desk` plugin installed and enabled; tools: `owner_status`,
  `owner_history_links`, `owner_insurance`, `owner_rentals`, `owner_roadside`,
  `owner_forums`. CLI: `eva owner status|history-links|insurance|rentals|roadside|forums`.
- No API keys and no settings (`config_schema: {}`). No network is used.

## Quick Reference

| Need | Tool | Notes |
|---|---|---|
| Sources, gaps, disclaimers | `owner_status` | No network; lists honest no-API gaps |
| History report links | `owner_history_links(vin?)` | VIN optional; 17-char format check; 8 links |
| Insurance links + factors | `owner_insurance(region, make?, model?, year?)` | `region` required: province/state code or name, `canada`, `us`; no quotes |
| Rental links + checklist | `owner_rentals(pickup_location?, pickup_date?, dropoff_date?)` | Dates `YYYY-MM-DD`; KAYAK deep link only with location + both dates |
| Roadside links/numbers | `owner_roadside(region?)` | Omit region for all; filters CAA/AAA by region; no dispatch |
| Forums + search links | `owner_forums(make?, model?)` | General + make-specific communities + Reddit search URL |

Normalized shapes: history `{service, url, note}`; insurance `{name, url}` +
`factors[]`; rental links `{name, url, note}` + `checklist[]`; roadside
`{name, region, url, phone?, notes}`; forums `{name, url, scope}`.

## Procedure

1. **Check `owner_status` when unsure what exists.** It states the gaps: no
   free full-history API, no free insurance-quote API, no free rental-price
   API, no roadside-dispatch API. Never promise what is not there.
2. **History check:**
   - Ask for the 17-character VIN; `owner_history_links(vin=...)` validates
     format only (uppercase, no I/O/Q) and returns it with the links. An
     invalid VIN is a ToolError `invalid_vin` — ask the user to re-check it
     (door jamb, dashboard, ownership documents).
   - Explain the options honestly: CARFAX Canada (EN/FR) and CARFAX US are
     paid; NMVTIS Consumer Access (US) lists approved providers; Ontario's
     UVIP costs $20 and sellers must provide it to buyers of pre-owned
     vehicles; ICBC (BC) reports cost $20 + GST (claims history) or $100.95 +
     GST (CARFAX Canada + B.C. lien check); NICB VINCheck (US) is free but
     only theft/salvage from participating insurers (5 searches/IP/day);
     NHTSA vPIC decodes the VIN but is not history.
   - Never claim a report was fetched; the plugin never scrapes CARFAX or any
     provider. Send the user to the provider site to enter the VIN.
3. **Insurance research:**
   - Resolve the region: Canadian province/territory or US state, code or
     name, or `canada` / `us`. Remember `CA` means **California**; use
     `canada` for the country. Bad/missing region returns `invalid_region` /
     `missing_region`.
   - Supply `make`/`model`/`year` if known so the factor checklist includes
     the vehicle. Return the regulator/industry links (FSRA for ON; ICBC for
     BC; AIRB for AB; SGI for SK; MPI for MB; SAAQ/AMF for QC; NL regulation;
     IBC for Canada; NAIC directory for US) plus the 12-factor checklist.
   - Say clearly: no quotes, no advice; premiums come from licensed insurers
     or brokers. FSRA's average-premium page is general information, not the
     user's rate.
4. **Rental planning:**
   - Collect pickup location and dates when the user has them. Dates must be
     `YYYY-MM-DD` with dropoff not before pickup (`invalid_date` /
     `invalid_date_range`). With location + both dates, the KAYAK link is
     pre-filled (`https://www.kayak.com/cars/{location}/{pickup}/{dropoff}`);
     otherwise every link opens the site's car search.
   - Return Expedia.ca/.com, KAYAK, Costco Travel Canada, CAA member/club
     links and AAA Travel, plus the 12-item booking checklist (total price,
     insurance/deductible, mileage, fuel, deposit/card, age, cancellation,
     cross-border, winter tires, drivers, one-way fees, inspection).
   - Never quote a price or say a car is available; no prices are fetched.
5. **Roadside:**
   - Ask for region if it affects the provider; omit to list all. Ontario →
     CAA National + CAA South Central Ontario; Atlantic provinces → CAA
     National + CAA Atlantic; Quebec → CAA National + CAA-Quebec; other
     Canadian provinces → CAA National with a note; US → AAA.
   - Give the verified number/link: CAA National **1-800-222-4357**, CAA
     Atlantic **+1 800-222-4357**, AAA **1-800-AAA-HELP (1-800-222-4357)**.
     Note `aaa.com` redirects to the user's regional club.
   - State that the tool cannot dispatch: the user must call or use the
     official site/app. If anyone is hurt or in danger, call 911 first; pull
     off the road safely, hazards on, stay in the vehicle if safe.
6. **Forums:**
   - Call `owner_forums(make=..., model=...)`. General communities plus
     make-specific subreddit/forum (ToyotaNation, BimmerFest, JeepForum, VW
     Vortex) and a `reddit.com/search/?q=...` link are returned. Unknown makes
     get the search link and a note; do not invent a subreddit.
   - Present links only; never scrape or summarize threads as fact. Forum
     posts are anecdotal — safety-critical repairs need a qualified mechanic.

## Data Caveats

- **No free APIs (verified 2027-01-02):** full vehicle-history reports
  (CARFAX/CARFAX Canada paid; NMVTIS via approved providers; Ontario UVIP
  $20; ICBC $20 + GST / $100.95 + GST), insurance quotes (regulators publish
  rate information, not quotes), rental prices/availability, and roadside
  dispatch. Free but limited: NICB VINCheck (US theft/salvage, 5 searches per
  IP per day) and NHTSA vPIC (VIN decode only).
- **Link/phone verification:** all links and phone numbers were read from
  official sites on 2027-01-02. CAA National 1-800-222-4357 (caa.ca contact
  page), CAA Atlantic +1 800-222-4357 (atlantic.caa.ca), AAA 1-800-AAA-HELP
  = 1-800-222-4357 (ace.aaa.com / cluballiance.aaa.com). Regional AAA/CAA
  clubs may publish different local numbers; `aaa.com` redirects by region.
- **VIN:** format validation only (17 chars, A–Z excluding I/O/Q, 0–9); no
  check-digit, title, registration or ownership check.
- **Region:** Canadian provinces/territories and all US states resolve by
  code or full name. Province-specific insurance regulator links are provided
  only where verified; NS/NB/PE/territories return IBC plus a note. `CA` is
  California, not Canada.
- **Rentals:** KAYAK path pattern verified live (location and dates); other
  links are base search pages. CAA/AAA rates may need membership; Costco
  Travel needs Costco membership. No live prices.
- **Forums:** Reddit communities and independent forums verified reachable on
  2027-01-02; no forum is scraped. Community content is not professional
  advice.

## Pitfalls

- Never invent a quote, premium, rental price, report finding, phone number or
  dispatch confirmation. Say "not fetched / not available".
- Do not promise free CARFAX or free full history — there is no free API; do
  not scrape CARFAX.
- `CA` in `owner_insurance`/`owner_roadside` is California; use `canada` for
  national Canadian links.
- Don't drop the "not legal/insurance/safety advice" caveat; for roadside
  emergencies say 911 first.
- Dates must be `YYYY-MM-DD`; dropoff before pickup is an error.
- An unmapped make has no curated community — only the Reddit search link.
- Do not overstate ICBC/CARFAX coverage (ICBC is B.C. claims; CARFAX Canada
  covers Canadian + some US records as described on its site).

## Verify

- `eva owner status --json` — sources, coverage, gaps, disclaimers.
- `eva owner history-links --vin 1HGCM82633A004352 --json` — 8 links, VIN
  echoed; a bad VIN exits 1 with `✗`.
- `eva owner insurance --region ON --make Toyota --model Camry --year 2018 --json`
  — FSRA + IBC links and 13 factors.
- `eva owner rentals --pickup-location "Toronto, ON" --pickup-date 2027-03-01 --dropoff-date 2027-03-05 --json`
  — KAYAK deep link and 4 rental days.
- `eva owner roadside --region "Nova Scotia" --json` — CAA National + CAA
  Atlantic with phone numbers.
- `eva owner forums --make Toyota --model Camry --json` — ToyotaNation,
  r/Toyota and Reddit search link.
- Offline tests:
  `cd /srv/eva-agent && uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/car-owner-desk/tests -q`
