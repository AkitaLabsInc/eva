---
title: "Package Tracker — Track and inspect parcels across Canadian and US carriers"
sidebar_label: "Package Tracker"
description: "Track and inspect parcels across Canadian and US carriers"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Package Tracker

Track and inspect parcels across Canadian and US carriers.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/package-tracker` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Packages`, `Shipping`, `Tracking`, `Canada Post`, `USPS`, `UPS`, `FedEx`, `DHL`, `Dragonfly`, `Intelcom` |
| Related skills | [`price-watch`](../../bundled/productivity/productivity-price-watch.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Package Tracker Skill

Look up parcel status and scan history through the first-party `package-tracker` plugin
(toolset `parcels`: `track_parcel`, `track_list`, `carrier_list`). It covers Canada Post,
USPS, UPS, FedEx, DHL and Dragonfly Shipping Canada (Intelcom), normalizes every carrier
into one record shape, and can use an optional Shipment Tracking API aggregator
(`TRACKING_API_KEY`) first for USPS, UPS, FedEx and DHL.

## When to Use

- "Where is my package?" / "Track 1Z999AA10123456784"
- "Has my Canada Post parcel been delivered?" / "What did DHL say?"
- "Track these three numbers and tell me which one is delayed."
- "Why can't Eva track this number?" → check `carrier_list` and credential readiness.
- Choosing a carrier when a number is ambiguous (12 vs 15 vs 20 digits) or checking whether
  this machine is configured for a carrier before promising a lookup.

## Prerequisites

- The `package-tracker` plugin is enabled (`eva plugins install package-tracker --enable`,
  or copy the plugin dir into `$HERMES_HOME/plugins/package-tracker` and run
  `eva plugins enable package-tracker`).
- At least one carrier is usable:
  - **Dragonfly / Intelcom** is keyless.
  - Canada Post, USPS, UPS, FedEx and DHL need their credentials in the profile `.env`
    (`CANADAPOST_CLIENT_ID` / `CANADAPOST_CLIENT_SECRET`, `USPS_CLIENT_ID` /
    `USPS_CLIENT_SECRET`, `UPS_CLIENT_ID` / `UPS_CLIENT_SECRET`, `FEDEX_CLIENT_ID` /
    `FEDEX_CLIENT_SECRET`, `DHL_API_KEY`).
  - `TRACKING_API_KEY` (Shipment Tracking API, free 1,000 lookups/month) covers USPS, UPS,
    FedEx and DHL but **not** Canada Post or Dragonfly.
- Run `carrier_list` first when you are unsure what is configured. It makes no network
  request and never returns secret values.

## Quick Reference

| Need | Tool | CLI |
|---|---|---|
| Track one parcel | `track_parcel(number, carrier=…, refresh=…)` | `eva package-tracker track NUMBER [--carrier ID] [--refresh] [--json]` |
| Track up to 10 parcels | `track_list(numbers=[…], carrier=…, refresh=…)` | `eva package-tracker list NUMBERS [--carrier ID] [--refresh] [--json]` |
| Carrier and credential status | `carrier_list()` | `eva package-tracker carriers [--json]` |

## Carrier IDs and auto-detection

`carrier` is optional on `track_parcel` and `track_list`. Leave it unset (or `auto`) for
format detection; pass it explicitly when detection declines or misroutes an ambiguous
number.

| Carrier | `carrier` value | Detected formats |
|---|---|---|
| Canada Post | `canadapost` (`canada-post`, `postescanada`) | 16 digits; 13 chars ending `CA` |
| USPS | `usps` (`us-postal`) | 20–22 digits starting `91`–`95`/`70`; 13 chars ending `US` |
| UPS | `ups` | `1Z` + 16 alphanumerics |
| FedEx | `fedex` | 12 or 15 digits |
| DHL | `dhl` (`dhl-express`, `dhl-ecommerce`) | 10 digits; 20 digits starting `0034`/`0037` |
| Dragonfly / Intelcom | `dragonfly` (`intelcom`, `dragonfly-ca`) | `INTLCM…`, `DELCF…`, `DLV…`, `DRNFLY` + 7 digits |

Spaces and hyphens are stripped and letters uppercased before a lookup. Generic 20–22 digit
numbers are **not** auto-detected (they could be USPS or FedEx); ask for `carrier`. If
detection finds nothing, the tool returns `carrier_unknown` listing the valid ids.

## Procedure

1. **Identify the number.** Keep it verbatim from the user; the plugin normalizes whitespace
   and case itself. Never invent or "repair" a tracking number.
2. **Check readiness if a lookup fails with `not_configured`.** The error names the exact
   env variables. Report that configuration gap plainly (and, where useful, mention that
   `TRACKING_API_KEY` can cover USPS/UPS/FedEx/DHL). Do not claim a package is untracked or
   guess a status.
3. **Track it.** Call `track_parcel(number, carrier=...)`, omitting `carrier` unless needed.
   For 2–10 numbers use `track_list`; it returns results in input order and an error entry
   for a failed number does not hide the others.
4. **Read the normalized result.** Quote `status` / `status_label` plus `last_update` and
   relevant `events` (newest first). `provider` says which API answered (`canadapost`,
   `usps`, `ups`, `fedex`, `dhl`, `dragonfly`, `shipmenttrackingapi`) and `source` says
   `direct` or `aggregator`.
5. **Use `refresh=true` only when freshness matters.** Recent successful results are cached
   for 300 s (`cache_ttl_seconds`) to save aggregator quota and repeated carrier calls.
6. **Handle `not_found` as a state, not an error.** A normal record with
   `status: "not_found"`, `found: false` means the carrier has no record of that number yet
   (common before the first scan) or the record aged out of the carrier's retention window.
7. **For batches, attribute each line.** In `track_list`, report each number's own
   `status` or `error.reason`; never let one `ok: false` item collapse a summary of the
   others.

## Statuses

Normalized `status` is one of: `pending` (label/info received), `in_transit`,
`out_for_delivery`, `delivered`, `available_for_pickup`, `exception`, `failed` (delivery
failed), `returned`, `cancelled`, `lost`, `not_found`, `unknown`. `status_label` preserves
the carrier's own wording (for example "Delivered - No Signature" or
"The shipment is pending completion of customs inspection.").

`origin` and `destination` are `{city, state, postal_code, country}` with `null` for parts
the carrier does not publish. `estimated_delivery` and `estimated_delivery_window` may be
null; only quote an ETA when present. `delivered_at` is populated only for a delivered
status.

Timestamps are ISO 8601 as published. The plugin converts to UTC only where the carrier
supplies a zone or epoch (Canada Post zone abbreviation, UPS GMT fields, Dragonfly epoch
milliseconds, or an explicit ISO offset). Don't present a zone-less timestamp as UTC.

## Provider selection and fallback

- With `TRACKING_API_KEY` configured, USPS, UPS, FedEx and DHL are queried through the
  Shipment Tracking API **first**; on failure the plugin falls back to direct credentials
  when configured and adds a `notes` entry.
- Canada Post and Dragonfly always use direct endpoints.
- Dragonfly is keyless through the public `cfworker/v3/tracking` JSON endpoint behind
  `dragonflyshipping.ca` (`intelcom.ca` fallback). That endpoint is **undocumented**: a
  carrier-side redesign can break the parser. Report the resulting error; never fall back
  to scraping the website or bypassing a bot wall.

## Error reasons

Errors from `track_parcel`/`track_list` carry `ToolError.details.reason`:

| Reason | What to tell the user |
|---|---|
| `not_configured` | The carrier (and aggregator, if applicable) lacks credentials; name the env vars in the message. |
| `auth_failed` | Credentials were rejected (HTTP 401/403); recheck the provider's client id/secret or API key and API subscription. |
| `carrier_unknown` | Format detection declined; pass `carrier=` explicitly. |
| `invalid_carrier` | The requested carrier id/alias is not supported; use one from the table above. |
| `invalid_number` | The number is malformed, or the carrier/aggregator rejected its format. Quote the user's number back and ask them to check it. |
| `rate_limited` / `quota_exceeded` | Wait before retrying. `quota_exceeded` is the aggregator's monthly/IP allowance; direct credentials can still work. |
| `upstream_unavailable` / `upstream_error` | The carrier or aggregator failed; retry later or check `carrier_list`, and don't invent a status. |
| `invalid_response` | The upstream response did not match the documented shape; do not guess fields. |
| `network_error` / `refused` | The request could not be sent or was blocked by network policy. |
| `http_error` | Other upstream HTTP failure, including an unfollowed redirect. |

## Pitfalls

- **Never fabricate tracking progress.** If the tool errors or returns `not_found`, say so;
  do not infer "in transit" or "delivered" from a shipping confirmation email.
- **USPS uses OAuth API v3.** The Web Tools XML API is retired; do not suggest or attempt
  Web Tools credentials or XML calls.
- **Don't confuse aggregator with carrier truth.** `source: "aggregator"` and
  `provider: "shipmenttrackingapi"` mean a third-party aggregator answered; the aggregator
  only covers USPS/UPS/FedEx/DHL and its status words are its own mapping (with the carrier
  description retained in events).
- **Don't spend aggregator quota needlessly.** Its free tier is 1,000 lookups/month and
  USPS allows 35 numbers per call only through the aggregator's own API; this plugin sends
  one number per call. Reuse cached results unless the user asks for a refresh.
- **Dragonfly is not an official API.** Its labels and status steps are parsed from the
  public tracking-page endpoint; if it returns an error, report that honestly.
- **Carrier retention limits differ.** FedEx and UPS retain tracking data for limited
  windows (about 90 and 120 days respectively), so `not_found` on an old delivery can mean
  the record aged out.
- **No credentials in output.** Never echo env values from `carrier_list` — it returns only
  whether credentials are set and which names are missing.

## Verification

- Every quoted status matches the tool's `status` / `status_label`, with `carrier` and
  `tracking_number` from the same result.
- Any quoted ETA, delivery time or location comes from a non-null field in that result;
  `not_found` is described as "no record yet", not "does not exist".
- For `track_list`, every number in the answer has either its own status or its own error
  reason, and the counts match `succeeded` / `failed`.
- If credentials are missing, the answer names the env vars from the error rather than
  implying the package cannot be tracked in principle.
