---
title: "Parcel Rates Ops — Quote EasyPost shipping rates and verify addresses"
sidebar_label: "Parcel Rates Ops"
description: "Quote EasyPost shipping rates and verify addresses"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Parcel Rates Ops

Quote EasyPost shipping rates and verify addresses.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/parcel-rates-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Parcels`, `Shipping`, `Rates`, `EasyPost`, `Address Verification` |
| Related skills | [`package-tracker`](../../bundled/productivity/productivity-package-tracker.md), [`price-watch`](../../bundled/productivity/productivity-price-watch.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Parcel Rates Ops

Compare EasyPost shipping rate quotes and verify US/CA shipping addresses through the
first-party `parcel-rates` plugin (toolset `parcel-rates`: `parcel_status`,
`parcel_rate_quote`, `parcel_verify_address`). Quotes only — this plugin never buys labels,
postage or insurance. Use `package-tracker` for tracking existing parcels.

## When to Use

- "How much to ship a 2 lb box from San Francisco to Redondo Beach?" / "Compare USPS, UPS
  and FedEx rates for this parcel."
- "Cheapest way to send a 12×9×4 in, 3 lb package from Toronto to Vancouver?" (see the
  country/cross-border caveat below).
- "Is this address deliverable?" / "Verify this shipping address and correct it."
- "Is EasyPost configured? What are the rate limits?" → `parcel_status`.
- Choosing a carrier/service before buying postage elsewhere (the plugin returns quotes and
  shipment ids only; it does not purchase anything).

Do **not** use it for tracking numbers (`package-tracker`), buying labels, printing postage,
insurance, customs paperwork, or declared-value/line-item rating — those are out of scope.

## Prerequisites

- The `parcel-rates` plugin enabled (`eva plugins install parcel-rates --enable`, or copy the
  plugin dir into `$HERMES_HOME/plugins/parcel-rates` and run
  `eva plugins enable parcel-rates`).
- An EasyPost API key, set one of two ways:
  - `EASYPOST_API_KEY` in the profile `.env` — `eva config set EASYPOST_API_KEY <key>` saves
    `UPPER_SNAKE` names to `.env`; never ask for a key in chat, and never echo one.
  - The `easypost_api_key` plugin setting
    (`eva config set --force plugins.entries.parcel-rates.settings.easypost_api_key <value>`);
    if non-empty it takes precedence over the env var.
- Test keys start with `EZTK` (simulated rates); production keys start with `EZAK` (live
  rates). Neither buys anything through this plugin.
- Run `parcel_status` first when unsure whether a key is configured. It makes no network
  request and never returns the key. Missing key → `ToolError` with
  `details.reason = "missing_api_key"` naming both options; relay that instead of guessing.

## Quick Reference

| Need | Tool | CLI |
|---|---|---|
| Key readiness, endpoints, limits | `parcel_status()` | `eva parcel-rates status [--json]` |
| Compare rates for one parcel | `parcel_rate_quote(from=…, to=…, parcel=…, carriers=…, limit=…)` | `eva parcel-rates quote --from '…' --to '…' --weight-oz N [--length-in N --width-in N --height-in N] [--predefined-package NAME] [--carrier NAME] [--limit N]` |
| Verify an address | `parcel_verify_address(address=…)` | `eva parcel-rates verify 'street, city, state, zip[, country]' [--name NAME] [--json]` |

## Tool inputs

### Addresses (`from`, `to`, and `address`)

- Required: `street1`, `city`, `state`, `zip` (non-blank after trimming).
- Optional: `name`, `company`, `street2`, `phone`.
- `country`: `"US"` or `"CA"` only, case-insensitive, default `"US"`.
- Caps: name/company 100, street1/street2 120, city 60, state 40, zip 20, phone 30 chars.
  Anything over a cap or with a bad country returns `invalid_address` with `details.field`
  like `from.street1` or `address.country`.

### Parcel (`parcel`)

- `weight_oz` (required): ounces, finite, `> 0`, `<= 8000` (500 lb; 16 oz = 1 lb).
  Zero, negative or over-500 lb weights return `invalid_weight`.
- `length_in`, `width_in`, `height_in` (optional): inches, each `> 0` and `<= 108`. Supply
  **all three or none**; partial dimensions return `invalid_parcel`. EasyPost requires weight
  only, but some carriers need dimensions for some services — include them when known.
- `predefined_package` (optional, up to 40 chars): e.g. `FlatRateEnvelope`,
  `SmallFlatRateBox`, `Parcel`. Can be sent with just weight.
- No declared value, insurance, customs info or line items.

### Quote options

- `carriers`: carrier name, comma-separated string, or list (e.g. `"USPS"`, `["USPS","UPS"]`),
  matched case-insensitively, max 10 names.
- `limit`: 1–50 rates after sorting cheapest first; omitted → `default_rate_limit` setting
  (25). Out-of-range values are clamped.

## Procedure

1. **Check readiness when a request fails with `missing_api_key`.** Name the setting/env var
   from the error; do not retry blindly or claim rates are unavailable in principle.
2. **Collect complete inputs before quoting.** Confirm origin, destination and weight (in
   ounces); ask only for what is genuinely missing. Convert pounds: `weight_oz = lb × 16`.
   Use street/city/state/zip; country defaults to US.
3. **Call `parcel_rate_quote`.** Pass `from`, `to`, `parcel`, and optionally `carriers`/`limit`.
4. **Report the sorted result honestly.**
   - Quote `carrier`, `service`, numeric `rate` + `currency`, and `est_delivery_days` only when
     non-null; include `shipment_id`.
   - Rates arrive cheapest first; `rate_count` is how many were returned, `matched_rate_count`
     how many matched the carrier filter, `total_rate_count` the raw EasyPost array size.
   - If `rates` is empty: say so and relay `messages` and `hint` (carrier accounts, missing
     dimensions, carrier filter). Never invent a rate or claim a carrier is unavailable.
   - Mention that these are quotes only — no label/postage was purchased — when the user
     might expect a purchase.
5. **Verify addresses with `parcel_verify_address` when deliverability matters.**
   - `deliverability: "deliverable"` → report `deliverable: true` with any `corrected_fields`
     and the returned `address` (EasyPost may uppercase or standardize it).
   - `"undeliverable"` → report `deliverable: false` with `errors` (code/message/field/check);
     this is a valid result (`ok: true`), not a tool failure.
   - `"unknown"` → say verification was inconclusive (no delivery check returned); don't call
     it deliverable.
   - `zip4` may pass/fail independently of `delivery`; `checks.*.details` carries lat/lon/time
     zone when present.
6. **Re-quote after correcting the address** if the user wants the quote to reflect corrected
   fields; never silently substitute the corrected address into a previous quote.

## Return shapes

- `parcel_rate_quote`: `{ok, shipment_id, mode, rates[{carrier, service, rate, currency,
  est_delivery_days, shipment_id}], rate_count, matched_rate_count, total_rate_count,
  skipped_rate_count, limit, carrier_filter, parcel, messages, note[, hint]}`.
  `mode` is `"test"` or `"production"` when EasyPost reports it.
- `parcel_verify_address`: `{ok, deliverability, deliverable, mode, address{id, name, company,
  street1, street2, city, state, zip, country, residential}, corrected, corrected_fields,
  checks{delivery, zip4}, errors, messages, note}`. Each check is `{success, errors, details}`
  or `null`.
- `parcel_status`: `{ok, plugin, version, toolset, tools, configured, key_source, api_base,
  auth, endpoints, limits, key_setting, test_mode_note, notes}`.

## Error reasons

`ToolError.details.reason` (with `status`, `upstream_code`, `field` when available):

| Reason | What to tell the user |
|---|---|
| `missing_api_key` | Set `EASYPOST_API_KEY` (`eva config set EASYPOST_API_KEY <key>`) or `easypost_api_key` setting; name the exact var. |
| `invalid_address` | Quote the field from `details.field`; ask for the corrected/complete address. |
| `invalid_weight` | Weight must be `> 0` and `<= 8000` oz (500 lb); check units (oz vs lb). |
| `invalid_parcel` | Provide all three dimensions or none, each `<= 108` in; or shorten `predefined_package`. |
| `invalid_carrier` | Use at most 10 carrier names, each up to 40 chars. |
| `auth_failed` | EasyPost rejected the key (401/403); check the key and account status. |
| `payment_required` | EasyPost account billing problem (402). |
| `rejected` | EasyPost rejected the request (400/422): relay the message/code/field (e.g. missing dimensions, unsupported route/customs, bad address). |
| `rate_limited` | Wait and retry (429). |
| `upstream_unavailable` / `http_error` / `network_error` | Transient or upstream failure; retry later; don't invent rates. |
| `not_found` | Resource not found (404). |
| `invalid_response` | Upstream response did not match the documented shape (or was too large); don't guess fields. |

## Privacy and disclosure

- Addresses (including optional name/company/phone), parcel weight and dimensions are sent
  over HTTPS to `api.easypost.com` (`POST /v2/shipments` for quotes, `POST /v2/addresses`
  with `verify: true` for verification) and shared with EasyPost's carrier accounts for
  rating. Only send what the shipping decision needs; don't add unrelated personal details.
- The plugin stores nothing: no files, cache, state or database writes; addresses and results
  exist only in the request/response.
- The API key is read from the plugin setting or profile `.env`, sent only to EasyPost as the
  HTTP Basic username (blank password), and never logged, echoed or returned; upstream error
  messages are scrubbed of the key.
- No telemetry, no subprocesses, no other hosts; Python standard library `urllib` only.
- If a user pastes a key in chat, suggest `eva config set EASYPOST_API_KEY <key>` instead and
  don't repeat it.

## Costs and terms

- **Quotes only:** the plugin creates an EasyPost `Shipment` for rating and reads its `rates`;
  it never buys a label, postage or insurance and never charges the account. The rating
  shipment may appear in the EasyPost account's shipment history.
- EasyPost account terms and any API/shipment pricing apply; carrier rate availability
  depends on which carrier accounts the EasyPost account has enabled.
- Test keys (`EZTK…`) return simulated rates; production keys (`EZAK…`) return live rates.
  Check `mode` in the result and don't present test rates as real postage.
- Quotes are estimates and can expire; `est_delivery_days` may be null. Quotes exclude
  insurance, customs duties and declared value (not supported).
- Only US and CA addresses are accepted. Cross-border US↔CA rating is sent without customs
  information, so EasyPost may reject it or omit rates — relay the error; don't promise
  cross-border rates.
- Verification uses EasyPost's default service (USPS data for US addresses); non-US
  verification is limited, and deliverable does not guarantee delivery.

## Verification

- Every quoted carrier/service/rate/currency comes from the tool's `rates` array for that
  `shipment_id`; `est_delivery_days` is quoted only when non-null.
- Rates are presented cheapest first; stated counts match `rate_count` /
  `matched_rate_count` / `total_rate_count`.
- Empty rates are reported as "no rates returned" with `messages`/`hint` — never fabricated.
- Deliverability is reported from `deliverable` / `deliverability` (true → deliverable,
  false → undeliverable with errors, null → unknown); `corrected_fields` and `errors` match
  the returned tool output.
- A missing key is reported as `missing_api_key` with both configuration options named; no
  claim is made that the plugin purchased anything or that a carrier was actually queried when
  validation failed.
