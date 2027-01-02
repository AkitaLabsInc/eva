---
title: "Search Scout Ops — Federated search: Tavily, Brave, Perplexity"
sidebar_label: "Search Scout Ops"
description: "Federated search: Tavily, Brave, Perplexity"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Search Scout Ops

Federated search: Tavily, Brave, Perplexity.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/search-scout-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `search`, `research`, `tavily`, `brave-search`, `perplexity`, `news`, `citations` |
| Related skills | [`deep-read`](../../bundled/research/research-deep-read.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`news-radar`](../../bundled/research/research-news-radar.md), [`competitor-news-monitor`](../../bundled/research/research-competitor-news-monitor.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Search Scout Ops

Federated web and news search through the `search-scout` plugin (toolset
`search-scout`): `search_status`, `search_web`, `search_news` and `search_answer`,
plus the `eva search status|web|news|answer` CLI. One query fans out to every
configured provider — Tavily, Brave Search and Perplexity — with URL dedupe,
reciprocal-rank-fusion ordering and per-provider partial failure reporting.

## When to Use

- "Search the web for X" when a second opinion across independent indexes is useful,
  or when the built-in web tool is unavailable.
- "What's the latest news on X?" with a specific look-back window (`search_news`,
  `days` 1–365).
- News/current-events questions where a direct, cited synthesis is wanted
  (`search_answer`, Perplexity-only).
- Checking which search providers are configured, where their keys came from, or
  which model Perplexity will use (`search_status`).
- Not for fetching a full page or PDF — use `deep-read` / `web_extract` on the URL
  returned here; not for verifying a claim — follow up with `fact-check`.

## Tools (`eva search …`)

- `search_status` — no arguments. Returns each provider's `configured` flag,
  `key_source` (`settings` or `environment`), setting/env names, endpoints,
  auth scheme, limits, the resolved Perplexity `model`, `settings`, and
  `last_check` notes (probes and unverified items). No network and no secrets.
- `search_web` — `query` (1–600 chars), optional `providers` CSV
  (`tavily,brave,perplexity`; omit for every configured provider), `limit` 1–20
  (default 10), optional `freshness` (`day`, `week`, `month`, `year`).
  Returns `results` as `{provider, providers, title, url, snippet, score?,
  published?}` deduped by URL and ranked by reciprocal rank fusion (k=60); `score`
  is provider-native when supplied (Tavily). Perplexity's answer, if returned, is
  under `answers.perplexity`.
- `search_news` — `query` (1–400 chars), optional `providers`, `limit` 1–20,
  `days` 1–365 (default 7; `null` lets providers use their default recency).
  Tavily uses `topic=news` + `start_date`; Brave uses `/res/v1/news/search` with a
  freshness preset or custom date range; Perplexity uses a news-biased prompt +
  `search_recency_filter`. Same normalized result shape and merge as `search_web`.
- `search_answer` — `query` (1–2000 chars), optional `freshness`. Perplexity-only:
  returns `answer`, `citations` (`{index, title, url, snippet?, published?}`
  preserving `[n]` order), `model`, `usage?`. Requires the Perplexity key.

Every federated response includes `providers_requested`, `providers_ok`,
`providers_failed`, `partial`, `errors` (`{provider, reason, error}`), `count`,
`results`, and a `note`. `errors[].reason` is one of `missing_key`, `auth`,
`rate_limited`, `plan_limit`, `busy`, `invalid_arguments`, `bad_upstream_response`,
`network`, `not_found`, `http`, `error`. If all queried providers fail, the tool
returns `ToolError` (`all_failed`); if no provider key is configured, `missing_key`.

CLI equivalents:

```
eva search status [--json]
eva search web QUERY [--providers tavily,brave,perplexity] [--limit N]
                     [--freshness day|week|month|year] [--json]
eva search news QUERY [--days N] [--providers tavily,brave,perplexity]
                      [--limit N] [--json]
eva search answer QUERY [--freshness day|week|month|year] [--json]
```

## Procedure

1. **Check configuration first.** `search_status` (or `eva search status`) shows
   which providers are configured and the Perplexity model. Never ask the user to
   paste a key into chat; point them to the plugin setting or
   `TAVILY_API_KEY` / `BRAVE_API_KEY` / `PERPLEXITY_API_KEY`.
2. **Pick the tool by intent.** General research → `search_web`; recency-bounded
   news → `search_news` with `days`; a direct cited answer → `search_answer`.
   Use `providers` to restrict to one or two providers when cost, plan limits or
   source preference matters.
3. **Read the envelope.** Check `partial` and `errors` before trusting the result
   set: a partial response means one provider failed, not that no results exist
   elsewhere. `providers_ok` lists what actually answered. Perplexity failures are
   common after its Sonar → Agent API migration; report them, don't hide them.
4. **Use the merged list.** Results are deduped across providers; `providers`
   shows which indexes returned the same URL, `published` is the provider's date
   string (formats vary), and `score` exists only when a provider supplied one
   (Tavily). Do not compare scores across providers.
5. **Follow up on sources.** Snippets are short and can be stale or wrong; open
   the URL with `deep-read` / `web_extract` before relying on a claim, and cite
   the source URL (and date) in the answer.
6. **Treat `search_answer` as a lead.** It is Perplexity's synthesized answer with
   citations; check that each claim is supported by the cited source and say when
   citations are missing.

## Key Settings

| Setting | Env | Default | Notes |
|---|---|---|---|
| `tavily_api_key` | `TAVILY_API_KEY` | `""` | Tavily key; `Authorization: Bearer` to `https://api.tavily.com/search`. |
| `brave_api_key` | `BRAVE_API_KEY` | `""` | Brave key; `X-Subscription-Token` to `https://api.search.brave.com/res/v1`. |
| `perplexity_api_key` | `PERPLEXITY_API_KEY` | `""` | Perplexity key; `Authorization: Bearer` to `https://api.perplexity.ai/chat/completions`. |
| `perplexity_model` | — | `sonar` | Model id for web/news/answer calls. |
| `request_timeout_seconds` | — | `20` | Per-request timeout, clamped 5–60. |

Limits: `search_web` / `search_news` return at most 20 merged results; query caps
are 600 chars (web), 400 chars (news), 2000 chars (answer); `days` is 1–365.
Brave news count allows up to 50 upstream but search-scout caps at 20. Keys are
read from settings or the profile environment, never echoed/logged, and redacted
from error messages; request URLs never include keys.

## Privacy and Terms

- **Queries leave this machine.** Every search sends the query (and for Perplexity,
  a news system prompt when using `search_news`) to the selected providers —
  Tavily, Brave Search and/or Perplexity — under their own terms, retention and
  billing. Don't send credentials, private personal data or confidential material
  unless the user accepts that exposure. Keep `providers` narrow when in doubt.
- **Provider plans and costs.** Tavily bills API credits per search (`basic` = 1
  credit); Brave News Search requires a plan that includes it (otherwise HTTP 400
  `OPTION_NOT_IN_PLAN` / 403 `API_KEY_NOT_GRANTED`); Perplexity bills per request
  and tokens. Avoid polling loops; cache results you will report.
- **No key configured → `missing_key`.** Every search call fails with
  `missing_key` until at least one of the three keys is set (`eva search status`
  shows which). For keyless work use `osint_news` (Google News RSS + GDELT),
  `osint_search` (DuckDuckGo Lite/Bing), or the built-in `web_search` instead —
  don't ask the user to paste a key into chat.
- **Cite sources.** Always include source URLs (and publication dates where
  available) when reporting results. Search snippets and Perplexity's synthesized
  answer can be incomplete, stale or wrong; don't present either as verified fact
  without reading the source. Respect paywalls, robots and copyright — link to
  sources rather than reproducing long excerpts.
- **Perplexity migration caveat.** Perplexity's docs (checked 2027-01-02)
  recommend the Agent API (`POST /v1/agent`) and state Sonar Chat Completions
  support ended 2026-09-27 while synchronous `/chat/completions` requests are
  being reformulated; if `sonar` is rejected, report the provider error and
  suggest updating `perplexity_model`.
- **No telemetry, no subprocesses, no scraping.** Stdlib `urllib` over fixed
  HTTPS URLs only.

## Verify

- `eva search status --json` lists `configured_providers`, `providers.*.configured`
  / `key_source`, `models.perplexity`, `settings` and `last_check`; it must never
  contain key values.
- With at least one key: `eva search web "test query" --limit 3 --json` returns
  `results` with `title`, `url`, `snippet`, `providers`; check `partial` and
  `errors`. With no keys: exit code 1 and `✗ … not configured …`.
- `eva search news "topic" --days 7 --limit 3 --json` returns `days: 7` and
  news-biased results; `eva search answer "question" --json` returns `answer` and
  `citations` (or a `missing_key` error without a Perplexity key).
- Real calls were verified unauthenticated only (endpoint/auth-header probes);
  authenticated response shapes are documented-based and covered by offline tests:

  ```bash
  cd /srv/eva-agent
  timeout 300 uv run --with pytest --no-project python -m pytest \
    /srv/eva-market/plugins/search-scout/tests -q
  ```
