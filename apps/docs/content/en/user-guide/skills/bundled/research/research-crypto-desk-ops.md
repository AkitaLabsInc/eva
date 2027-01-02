---
title: "Crypto Desk Ops — Crypto prices, markets and coin details via crypto-desk (CoinGecko)"
sidebar_label: "Crypto Desk Ops"
description: "Crypto prices, markets and coin details via crypto-desk (CoinGecko)"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Crypto Desk Ops

Crypto prices, markets and coin details via crypto-desk (CoinGecko).

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/crypto-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `crypto`, `cryptocurrency`, `markets`, `prices`, `coingecko`, `bitcoin`, `finance`, `research` |
| Related skills | [`market-desk`](../../bundled/research/research-market-desk.md), `defi-yields`, [`fx-desk-ops`](../../bundled/research/research-fx-desk-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Crypto Desk Ops

Keyless crypto market data through the `crypto-desk` plugin (toolset `crypto`),
backed by the CoinGecko public API v3 (`https://api.coingecko.com/api/v3`).
Settings: `default_vs_currency` (default `cad`), optional `coingecko_api_key`
(free Demo key, also read from `COINGECKO_API_KEY` env), and
`request_timeout_seconds` (default 20, range 5-120). Keyless works with no key.

## When to Use

- "What is bitcoin worth in CAD / USD right now?" — `crypto_price` accepts
  CoinGecko ids (`bitcoin`), symbols (`btc`) or names (`Bitcoin`), up to 10 per
  call.
- "Show the top 10 crypto markets by market cap" or "top coins in EUR" —
  `crypto_markets`.
- "Tell me about ethereum / what's its ATH, supply, homepage?" — `crypto_detail`.
- Quick orientation for market commentary, invoices, portfolio conversations or
  research; pair with `market-desk` for broader market context, `defi-yields`
  for DeFi yields and `fx-desk-ops` for currency conversion.

Not for: trading or investment advice, transaction execution, tax/accounting
records, or production price feeds (keyless limits are tiny and there is no
SLA). CoinGecko aggregates third-party sources; values are indicative and may
lag.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `crypto_status` | none | `{ok, plugin, keyless, keyless_supported, api_key_configured, api_key_source, mode, source, api_base, docs_url, attribution, attribution_url, disclaimer, default_vs_currency, supported_vs_currencies, timeout_seconds, rate_limits, limits, endpoints, caveats, verified, verified_notes, notes}`. No network call. |
| `crypto_price` | `coins` (csv string or list, max 10 ids/symbols/names), `vs_currency?` (`cad|usd|eur|gbp`, default setting `cad`) | `{ok, service, currency, count, prices:[{id, symbol?, name?, price, currency, change_24h_pct?, market_cap?}], source, attribution, disclaimer, request_urls, unresolved?, note?}`. |
| `crypto_markets` | `vs_currency?`, `limit?` (1-25, default 10), `page?` (1-10, default 1) | `{ok, service, currency, count, markets:[{id, symbol, name, price, market_cap?, rank?, change_24h_pct?, volume_24h?, image?}], source, attribution, disclaimer, request_url}`. |
| `crypto_detail` | `coin` (lowercase CoinGecko id), `vs_currency?` | `{ok, service, id, symbol, name, description_short?, categories?, current_price?, currency, market_cap?, rank?, circulating_supply?, ath?, atl?, homepage?, whitepaper?, last_updated?, source, attribution, disclaimer, request_url}`. |

- **Id vs symbol/name resolution.** `crypto_price` lower-cases tokens and first
  calls `/simple/price` with them as ids. Only ids CoinGecko does not recognize
  go to `/search`, which must find an exact case-insensitive match on id,
  symbol or name (best `market_cap_rank` wins among exact matches); those ids
  are then quoted in a second `/simple/price` call. `symbol`/`name` appear only
  on rows resolved via `/search`. Unknown tokens are omitted and listed in
  `unresolved` with a `note`; if nothing resolves the tool returns
  `not_found` (with `candidates` when `/search` had close matches). **Prefer
  CoinGecko ids** — symbols/names cost extra requests against a very small
  keyless budget.
- **Currency.** One quote currency per call: `cad`, `usd`, `eur` or `gbp`
  (default `default_vs_currency`, `cad`). `change_24h_pct` is a percentage
  number (e.g. `-11.01` means −11.01%); `market_cap` is in the quote currency.
- **Detail normalization.** `description_short` is HTML-stripped and clipped to
  400 characters; `categories` capped at 20; `symbol` upper-cased;
  `current_price`/`market_cap`/`ath`/`atl` come from CoinGecko's currency maps;
  `rank` is `market_cap_rank`. Missing optional fields are omitted.
- **Errors.** Handlers return `hermes_sdk.ToolError` (never raise) with
  `details.reason`: `invalid_coins`, `invalid_coin_id`, `invalid_currency`,
  `invalid_limit`, `invalid_page`, `not_found`, `rate_limited` (plus
  `details.status` and `details.retry_after` when present), `unauthorized`
  (bad/rejected Demo key), `invalid_request`, `http_error`, `network_error`,
  `response_too_large`, `invalid_response`, `invalid_url`, `internal_error`.
- **CLI.** `eva crypto status|price|markets|detail`; failures exit 1 with `✗ …`;
  `--json` prints the full payload. `eva crypto price <coins> [--currency CODE]`,
  `eva crypto markets [--currency CODE] [--limit N] [--page N]`,
  `eva crypto detail <coin_id> [--currency CODE]`.

## Source and Live Checks (2027-01-02)

- API base `https://api.coingecko.com/api/v3`; docs at
  `https://docs.coingecko.com/` (keyless page:
  `https://docs.coingecko.com/docs/keyless-public-api`). No API key required.
- `GET /ping` → HTTP 200 `{"gecko_says":"(V3) To the Moon!"}`.
- `GET /simple/price?ids=bitcoin,ethereum&vs_currencies=usd,cad&include_24hr_change=true&include_market_cap=true`
  → HTTP 200 with per-coin keys `{usd, usd_market_cap, usd_24h_change, cad,
  cad_market_cap, cad_24h_change}` (BTC 47329 USD / 63196 CAD at check time).
  Unknown ids are silently omitted (HTTP 200 `{}`).
- `GET /coins/markets?vs_currency=cad&order=market_cap_desc&per_page=3&page=1&price_change_percentage=24h`
  → HTTP 200 list of rows with `id, symbol, name, image, current_price,
  market_cap, market_cap_rank, price_change_percentage_24h, total_volume,
  last_updated` (BTC row: 63196 CAD, rank 1).
- `GET /search?query=bitcoin` → HTTP 200 `{coins, rwas, exchanges, icos,
  categories, nfts}`; `coins[]` entries carry `id, name, api_symbol, symbol,
  market_cap_rank, thumb, large`. Unknown queries return `coins: []`.
- `GET /coins/bitcoin?localization=false&tickers=false&market_data=true&community_data=false&developer_data=false`
  → HTTP 200 with `description.en` (HTML), `categories[]`,
  `market_data.current_price` / `market_cap` / `ath` / `atl` currency maps,
  `market_cap_rank`, `circulating_supply`, `links.homepage[]`,
  `links.whitepaper`, `market_data.last_updated`. Unknown coin id → HTTP 404
  `{"error":"coin not found"}`.
- **Rate limiting observed live:** after about four rapid requests, CoinGecko
  returned **HTTP 429** with `retry-after: 60` and
  `{"status":{"error_code":429,"error_message":"You've exceeded the Rate Limit. ..."}}`.
  After the window cleared, probes answered normally. Keyless docs state
  ~5 calls/min per IP in a shared dynamic pool and recommend exponential
  backoff; keyless is not recommended for production or scheduled polling.
- **Endpoint disagreement:** the same BTC snapshot read 47329 USD / 63196 CAD
  from `/simple/price`, 63196 CAD from `/coins/markets`, but 47246 USD /
  63085 CAD from `/coins/bitcoin` — endpoints disagree slightly because of
  caching/aggregation, so treat values as indicative.
- **Demo key:** auth docs
  (`https://docs.coingecko.com/demo/reference/authentication`) use header
  `x-cg-demo-api-key` (recommended) or query `x_cg_demo_api_key` on the same
  `api.coingecko.com/api/v3` base. Keyless docs say not to send the demo header
  against the keyless pool; this plugin sends it only when configured.

## Caveats

- **Not financial advice.** Crypto assets are highly volatile; prices differ
  across exchanges and CoinGecko aggregates third-party data that may be
  delayed or incomplete. Never present these numbers as trading, investment,
  tax or accounting advice, and say so when answering consumer-facing questions.
- **Attribution required.** CoinGecko requires attribution when its data is
  displayed (`https://brand.coingecko.com/resources/attribution-guide`); every
  network response includes an `attribution` field. CoinGecko API Terms of
  Service apply.
- **Tiny keyless budget.** ~5 calls/min per IP shared by everyone on that IP;
  a 429 includes `Retry-After` (60 s observed). Batch up to 10 coins per price
  call and prefer ids. The optional free Demo key raises limits to the Demo
  plan quota, but signup/quota varies — check `https://www.coingecko.com/en/api/pricing`.
- **Symbols and names are ambiguous.** Resolution only accepts exact matches
  and picks the best-ranked exact match; otherwise `not_found`. Do not guess a
  coin from a partial match — ask the user for the id or a clearer name.
- **Data freshness.** `/simple/price` has no `last_updated`; use
  `crypto_detail` or `crypto_markets` for CoinGecko's `last_updated` stamp.
  No SLA; coverage/response shape can change.
- **Network behaviour.** Stdlib `urllib` only: read-only HTTPS GETs to
  `api.coingecko.com/api/v3` with
  `User-Agent: EvaCryptoDesk/0.1 (contact@example.invalid)`, per-request
  timeout (default 20 s), 6 MiB response cap. No telemetry, subprocesses or
  disk writes; the Demo key is never echoed or logged.

## Workflow

1. **Check `crypto_status`** if auth mode, rate limits or supported currencies
   matter (offline).
2. **Quote prices** with `crypto_price(coins, vs_currency)`; prefer ids, batch
   coins into one call (≤10), and state the quote currency.
3. **Show markets** with `crypto_markets(vs_currency, limit)` for leaderboards
   or movers (include `rank`, `change_24h_pct`, `market_cap` as relevant).
4. **Pull a profile** with `crypto_detail(coin, vs_currency)` for supply,
   ATH/ATL, categories, links and a short description.
5. **On 429**, wait `retry_after` seconds (or back off) before retrying; do not
   hammer the endpoint. If repeated use is expected, recommend configuring a
   free Demo key.
6. **Always attribute CoinGecko and label data indicative / not financial
   advice** in user-facing answers; tell the user to verify material figures
   on an exchange or CoinGecko directly.

## Verify

- `eva crypto status --json` — source, auth mode, limits, caveats, probe notes
  (no network call).
- `eva crypto price bitcoin,btc --currency cad --json`
- `eva crypto markets --currency cad --limit 5 --json`
- `eva crypto detail bitcoin --currency usd --json`
- Error paths exit 1 with `✗ ...` (e.g. `bad/coin`, unknown coin, currency
  `jpy`, `--limit 99`).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/crypto-desk/tests -q`
