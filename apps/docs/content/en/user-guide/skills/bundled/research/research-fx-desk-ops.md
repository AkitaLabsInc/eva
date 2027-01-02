---
title: "Fx Desk Ops — Currency rates, conversion and history via fx-desk"
sidebar_label: "Fx Desk Ops"
description: "Currency rates, conversion and history via fx-desk"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Fx Desk Ops

Currency rates, conversion and history via fx-desk.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/fx-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `currencies`, `exchange-rates`, `forex`, `fx`, `ecb`, `frankfurter`, `travel`, `business`, `research` |
| Related skills | [`country-desk-ops`](../../bundled/research/research-country-desk-ops.md), [`market-desk`](../../bundled/research/research-market-desk.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# FX Desk Ops

Keyless reference exchange rates, conversion and rate history through the
`fx-desk` plugin (toolset `fx`), backed by the Frankfurter API v2
(`https://api.frankfurter.dev/v2`). Settings: `default_base` (default `USD`),
`provider` (`ecb` default, or `blend`), `request_timeout_seconds` (default 20,
range 5-120). No API keys.

## When to Use

- "How much is 100 USD in CAD today?" / "Convert €250 to JPY."
- "What's the USD/CAD rate?" / "Show EUR, GBP and JPY against USD."
- "USD/CAD daily rates for the last two weeks" for invoices, travel budgets,
  pricing reviews or expense checks.
- Quick orientation for travel and business; pair with `country-desk-ops` for
  country context and `trip-planner` for budgets.
- Not for trading, contract settlement, tax or accounting without checking the
  official provider rate: these are reference rates, not transaction rates.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `fx_status` | none | `{ok, plugin, keyless, provider, source, api_base, docs_url, default_base, timeout_seconds, coverage, limits, sources, caveats, verified, verified_notes, notes}`. No network call. |
| `fx_rates` | `base?` (default `default_base`, USD), `symbols?` (csv string or list, max 30) | `{ok, service, base, date, rates:{CODE: number}, count, provider, source, request_url}`. |
| `fx_convert` | `amount` (>0), `from`, `to` | `{ok, service, amount, from, to, result, rate, date, provider, source, request_url, note}`; result rounded to 2 decimals. |
| `fx_history` | `from`, `to`, `start_date`, `end_date` | `{ok, service, base, target, start, end, count, points:[{date, rate}], provider, source, request_url, note?}`. |

- **Currency codes.** Must match `^[A-Za-z]{3}$` and are upper-cased. Malformed
  codes return reason `invalid_currency`; unknown or unquoted codes return
  `not_found` (upstream 404/422, or 200 `[]` for a quote the provider does not
  carry). `symbols` accepts `"CAD,EUR"` or `["CAD", "EUR"]`, dedupes, and caps
  at 30. Omitting `symbols` returns every quote the provider publishes for the
  base (30 rows for USD under ECB, including the USD identity row).
- **Provider.** `provider=ecb` (default) adds `providers=ecb` to every request
  so values are ECB reference rates. `provider=blend` omits it and uses
  Frankfurter's blend of 138 providers (219 currencies + 39 other assets).
  Blend rates can move through the day and carry forward onto weekends.
- **Convert.** `fx_convert` calls `/v2/rate/{from}/{to}` and multiplies by the
  reference rate, rounding to 2 decimals (`note` says so). Same-currency
  conversion returns the identity rate 1 and `result == amount`.
- **History.** `fx_history` calls `/v2/rates?base=&quotes=&from=&to=`, keeps
  only points inside `start_date..end_date` inclusive, sorts by date and caps
  the range at 90 calendar days inclusive (`invalid_date_range`). `from` and
  `to` must differ (`invalid_pair`); dates are strict `YYYY-MM-DD`
  (`invalid_date`). ECB history has only working-day points; an empty range
  returns `count=0` with a note.
- **Errors.** Handlers return `hermes_sdk.ToolError` (never raise) with
  `details.reason`: `invalid_currency`, `invalid_amount`, `invalid_symbols`,
  `invalid_pair`, `invalid_date`, `invalid_date_range`, `invalid_provider`,
  `not_found`, `rate_limited`, `invalid_request`, `http_error`, `network_error`,
  `response_too_large`, `invalid_response`, `invalid_url`, `internal_error`,
  plus `details.status` when upstream answered.
- **CLI.** `eva fx status|rates|convert|history`; failures exit 1 with `✗ …`;
  `--json` prints the full payload. `eva fx rates [--base CODE] [--symbols CAD,EUR]`,
  `eva fx convert <amount> <from> <to>`,
  `eva fx history <from> <to> <start_date> <end_date>`.

## Source and Live Checks (2027-01-02)

- Frankfurter v2 docs: `https://frankfurter.dev/`; API base
  `https://api.frankfurter.dev/v2`. Docs describe v1 as deprecated but
  available indefinitely, and v2 as current (219 currencies + 39 other assets,
  138 providers, no API key).
- `https://api.frankfurter.app/v1/*` (including `/latest`, `/currencies`,
  `/v1/latest`, `/v1/currencies`) answers **HTTP 301** to
  `https://api.frankfurter.dev/v1/*`; `/v1/latest` carries a Deprecation header
  and a Link successor `/v2/rates`.
- `/v1/latest?base=USD&symbols=CAD` returned 200
  `{amount:1.0, base:"USD", date:"2026-12-31", rates:{CAD:1.4434}}`;
  `/v1/currencies` returned 30 codes. **`/v1/rates` and `/v1/convert` returned
  HTTP 404** — v1 only exposes `/v1/latest`, `/v1/currencies`, `/v1/{date}` and
  `/v1/{start}..{end}`, and v1/v2 docs both say conversion is client-side
  (`/v2/rate/{base}/{quote}` exists in v2). This plugin uses v2 only.
- `/v2/rates?base=USD&quotes=CAD&providers=ecb` returned 200
  `[{date:"2026-12-31", base:"USD", quote:"CAD", rate:1.4434}]`;
  `/v2/rate/USD/CAD?providers=ecb` returned the same single object. Without
  `providers=ecb`, the blended latest was dated 2027-01-02 with rate 1.4419 —
  which is why ECB is pinned by default.
- ECB history for 2026-12-20..2027-01-02 returned an anchor for 2026-12-18
  (before the start) plus 2026-12-21..24 and 2026-12-28..31 (Christmas and
  weekends skipped). The plugin filters out the pre-start anchor.
- `/v2/currencies` listed 219 currencies + 39 other assets, `/v2/providers`
  listed 138 providers, and `/v2/providers/ecb` listed 45 codes including
  legacy currencies; the latest USD-based ECB feed quoted 30 codes (no BGN
  after Bulgaria's euro adoption). That 30-code list is exposed as
  `coverage.ecb_currencies`.
- Invalid currency returns HTTP 422 `{"status":422,"message":"invalid currency: ZZZ"}`;
  an ECB-uncovered quote returns HTTP 200 `[]` (USD→AED); an unquoted base
  returns HTTP 422 `"ECB doesn't quote AED; try base=EUR"`.

## Caveats

- **Reference rates, not transaction rates.** ECB rates are daily reference
  (mid) rates, and blend rates are Frankfurter's calculated mid rates. Banks,
  card networks and currency bureaux add spreads and fees. Verify material
  payments with the bank or card issuer; never treat a converted figure as a
  guaranteed settlement amount.
- **ECB does not update on weekends or TARGET holidays.** Rates publish around
  16:00 CET on working days; on 2027-01-02 the latest ECB date was 2026-12-31.
  History points exist only on publication days — no interpolation.
- **ECB coverage is limited.** 30 active currencies in the latest USD-based
  feed (AUD, BRL, CAD, CHF, CNY, CZK, DKK, EUR, GBP, HKD, HUF, IDR, ILS, INR,
  ISK, JPY, KRW, MXN, MYR, NOK, NZD, PHP, PLN, RON, SEK, SGD, THB, TRY, USD,
  ZAR); other ISO codes return `not_found` unless `provider=blend` is configured.
  With ECB, `base=AED` is rejected with a hint to use `base=EUR`.
- **Blended mode varies.** `provider=blend` mixes 138 providers; rates can
  revise as data arrives and differ from any single central bank. For audit or
  compliance work, prefer ECB (default) or the specific official source.
- **No quota, no SLA.** Public requests are rate-limited; cache results. Not
  suitable for live trading or exotic intraday pricing.
- **Network behaviour.** Stdlib `urllib` only; HTTPS GETs to
  `api.frankfurter.dev/v2` with
  `User-Agent: EvaFxDesk/0.1 (contact@example.invalid)`, per-request timeout,
  4 MiB response cap. No keys, telemetry, subprocesses or disk writes.

## Workflow

1. **Check `fx_status`** if the provider or coverage matters (ECB vs blend,
   default base).
2. **Fetch a spot rate** with `fx_rates(base, symbols)` and quote the rate date
   — it is the latest ECB working day, not necessarily today.
3. **Convert** with `fx_convert(amount, from, to)`; show the rate, date and the
   "reference rate only" caveat in consumer-facing answers.
4. **History**: keep ranges ≤ 90 days; expect gaps for weekends/holidays in ECB
   mode; aggregate or label plainly. For longer analysis, make multiple ≤90-day
   calls and concatenate, noting the ECB publication-day gaps.
5. **Verify material amounts** with the payer's/payee's bank, card issuer or an
   official central-bank rate before invoicing, paying or budgeting.

## Verify

- `eva fx status --json` — source, provider, coverage, caveats, probe notes
  (no network call).
- `eva fx rates --base USD --symbols CAD,EUR --json`
- `eva fx convert 100 USD CAD --json`
- `eva fx history USD CAD 2026-12-21 2026-12-24 --json`
- Error paths exit 1 with `✗ ...` (e.g. base `US`, symbol `ZZZ`, amount `0`,
  range over 90 days, `from == to`).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --python /srv/eva-home/installs/c4b83665aad36203/environments/287b8834ab3840bbada057fcf608c3c9/venv/bin/python3.14 python -m pytest /srv/eva-market/plugins/fx-desk/tests -q`
