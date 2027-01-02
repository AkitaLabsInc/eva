---
title: "Nf Innovation Hub Ops"
sidebar_label: "Nf Innovation Hub Ops"
description: "Niagara Falls Rankin Innovation Hub assistant: live events, programs, tour prep and contact routing from nfinnovationhub.ca"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Nf Innovation Hub Ops

Niagara Falls Rankin Innovation Hub assistant: live events, programs, tour prep and contact routing from nfinnovationhub.ca.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/nf-innovation-hub-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `niagara-falls`, `rankin-innovation-hub`, `events`, `programs`, `intake`, `tours`, `wordpress` |
| Related skills | [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`event-scout-ops`](../../bundled/media/media-event-scout-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Rankin Hub Ops

Answer questions about the Niagara Falls Rankin Innovation Hub (4551 Zimmerman
Ave, Niagara Falls) from its live public site via the `nf-innovation-hub` plugin
(toolset `nf-innovation-hub`), and prepare tour/intake requests for human-confirmed
handoff. Built by Akita Labs as the Hub's AI front-desk concept: the plugin is
**read-only** — it never submits the Hub's contact or tour forms.

## When to Use

- "What's on at the Rankin Hub / Innovation Hub this week?" → `hub_events` / `hub_updates`
- "Which program fits my stage?" → `hub_programs` (Ignite early-stage, Elevate
  commercialization/scale, Bloom by MWM women-led retail, E=STEAM field trips,
  Blue Ocean Angels investment)
- "How do I book a tour / what spaces can I see?" → `hub_tour`
- "Who do I contact about membership / media / hosting an event?" → `hub_contact`
- Hub news/updates for a brief → `hub_news` / `hub_updates`
- Site search → `hub_search`

## Tools and CLI

| Need | Tool | CLI |
|---|---|---|
| Site health + counts | `hub_status` | `eva nf-innovation-hub status [--json]` |
| Upcoming events | `hub_events(upcoming_only?=true, limit?)` | `eva nf-innovation-hub events [--limit N] [--json]` |
| Programs + apply links | `hub_programs` | `eva nf-innovation-hub programs [--json]` |
| Contact directory | `hub_contact` | `eva nf-innovation-hub contact [--json]` |
| Tour booking fields | `hub_tour` | `eva nf-innovation-hub tour [--json]` |
| Latest news | `hub_news(limit?)` | `eva nf-innovation-hub news [--limit N] [--json]` |
| Combined digest | `hub_updates` | `eva nf-innovation-hub updates [--json]` |
| Site search | `hub_search(query, limit?)` | `eva nf-innovation-hub search QUERY [--json]` |

## Procedure

1. **Fetch live, quote `fetched_at`.** Results are cached 300 s per profile;
   a failed refresh serves the last reading labelled stale — say so.
2. **Events:** report title, `starts_at` (converted to America/Toronto),
   venue, organizer and the event URL. Never invent dates the parse missed
   (`starts_at` null → quote `date_label` as-is).
3. **Program matching:** use stage cues only (idea/pre-revenue → Ignite;
   validating/scaling → Elevate; women-led retail → Bloom by MWM; school
   groups → E=STEAM) and link the program's own `apply_url` when present.
4. **Tour/intake prep:** collect the visitor's details against `hub_tour`'s
   parsed fields (name, email, phone, preferred date, morning/afternoon/
   flexible, spaces of interest), then hand off to the Hub's booking page
   (`booking_url`) for a human to confirm. **Never submit forms yourself.**
5. **Contact routing:** route by the live `form_categories` (Book a Tour,
   Host an Event, Membership Inquiry, Program Inquiry, Media Inquiry,
   Submit a Question) to the matching department from `hub_contact` —
   parsed live every fetch, never from memory.

## Caveats

- **MEC API is empty:** the events endpoint (`mec/v1`) returns `[]` on this
  site; events come from parsing the rendered `/events/` cards. If the card
  markup changes, report the parse failure — do not guess events.
- **News can lag:** `media-article` posts are infrequent (latest may be
  months old); say the date rather than implying current coverage.
- **Read-only posture:** no form submission, no booking guarantee, no
  membership promise. Staff confirm everything.
- **No hardcoded people:** department names/emails always come from the
  live contact parse. If the page layout changes, fields come back empty —
  report that instead of filling from memory.

## Verify

- `eva nf-innovation-hub status --json` — reachable, `upcoming_events`/`programs` counts.
- `eva nf-innovation-hub events --limit 3 --json` — ISO `starts_at`, venues, URLs.
- `eva nf-innovation-hub contact --json` — phone, hours, departments, categories.
- `eva nf-innovation-hub tour --json` — `booking_url`, spaces, time options.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/nf-innovation-hub/tests -q`
