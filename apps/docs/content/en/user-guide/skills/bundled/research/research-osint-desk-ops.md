---
title: "Osint Desk Ops — Deep OSINT search: federated web/news, government datasets, archives, entity rabbit holes"
sidebar_label: "Osint Desk Ops"
description: "Deep OSINT search: federated web/news, government datasets, archives, entity rabbit holes"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Osint Desk Ops

Deep OSINT search: federated web/news, government datasets, archives, entity rabbit holes.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/osint-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `osint`, `research`, `news`, `government-data`, `deep-search` |
| Related skills | [`search-scout-ops`](../../bundled/research/research-search-scout-ops.md), [`gdelt-desk-ops`](../../bundled/research/research-gdelt-desk-ops.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`flightradar`](../../bundled/research/research-flightradar.md), [`vessel-watch-ops`](../../bundled/research/research-vessel-watch-ops.md), [`seaway-bridges`](../../bundled/productivity/productivity-seaway-bridges.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# OSINT Desk Ops

Deep open-source research through the `osint-desk` plugin (toolset `osint-desk`):
`osint_status`, `osint_search`, `osint_news`, `osint_wiki`, `osint_govdata`,
`osint_archive`, `osint_github` and `osint_deep`, plus the
`eva osint status|search|news|wiki|govdata|archive|github|deep` CLI (all with
`--json`). This skill is the *companion* to the plugin: pick the right tool,
corroborate across independent sources, and report an evidence dossier — not a
vibe. For narrow jobs prefer the specialists: `search-scout-ops` for
Tavily/Brave/Perplexity federated search, `gdelt-desk-ops` for pure GDELT,
`deep-read` for fetching one page/PDF in full, `fact-check` for a single
claim verdict, `flightradar` / `vessel-watch-ops` / `seaway-bridges` for live
aircraft, vessels and locks (this desk consumes those as leads; it does not
replace them).

## When to Use

- **Deep research** — a topic, company, product or controversy where one search
  result page will not be enough and you need multiple independent sources.
- **Entity / company / person public-record checks** — who is this organisation,
  what is it linked to, what do public records, registries and reputable press
  actually say? (Public sources only — see Privacy below.)
- **Breaking-news corroboration** — is this story real, who else is reporting
  it, and what do primary/government sources say? (`osint_news` + `osint_search`,
  then `deep-read` the actual articles.)
- **Government dataset hunting** — is there a CKAN dataset (Canada Open
  Government / US open data portals) behind this claim, statistic or dataset
  request? (`osint_govdata`.)
- **Archived-page recovery** — a link is dead, changed or never existed in its
  current form; recover a Wayback snapshot and quote it *as an archive*, with
  its capture date. (`osint_archive`.)
- **Entity rabbit holes** — one name leads to subsidiaries, people, places,
  events, awards, jurisdictions. Expand deliberately with `osint_wiki`
  relations instead of free-associating (`osint_wiki` + `osint_deep`).
- **Code / project provenance** — has this tool, repo or claim been seen on
  GitHub, and by whom? (`osint_github`.)

Not for: private-person doxxing, credential handling, paywall circumvention,
live AIS/flight truth, or asserting modelled/estimated figures as fact.

## Rabbit-Hole Protocol

Follow in order; do not skip to the dossier until the corroboration step passes.

1. **Start wide.** Run `osint_search` and `osint_news` on the broadest honest
   phrasing of the question (name + alias + topic). Note what each source
   *independently* says; note disagreements rather than averaging them away.
2. **Extract seed entities.** From the wide pass, list the named entities:
   people, organisations, places, events, dates, domains, repo names. Keep the
   list short (start with the 3–7 that carry the question).
3. **Expand via `osint_wiki` relations.** For each seed entity, walk
   Wikipedia/Wikidata relations (subsidiaries, founders, seats, predecessor/
   successor, located-in, part-of) to a bounded depth. Record each hop as
   `A —relation→ B` with the source page; stop when hops stop adding evidence
   relevant to the question, not when the graph runs out.
4. **Corroborate across at least two independent sources.** A claim is only
   reportable when two sources that did not copy each other support it —
   e.g. a government/primary record plus reputable press, or two outlets with
   different reporting. Syndicated copies of one wire story count as **one**
   source. If only one source supports it, label it single-source.
5. **Prefer government / primary records.** Where a claim touches regulation,
   spending, court/registry facts, datasets or official statements, prefer
   `osint_govdata`, a regulator/company filing, or the organisation's own
   publication over commentary about it. Primary beats secondary beats snippet.
6. **Archive snapshots.** For any web source you rely on that could change or
   vanish, check `osint_archive` (Wayback CDX / Internet Archive) and record
   the snapshot URL + capture timestamp. Quote archived text as archived, with
   its date — never as if it were live today.
7. **Build a timeline.** Order corroborated events chronologically (`fetched_at`
   vs event date kept distinct). Flag gaps, contradictions and dead ends in the
   timeline instead of smoothing them over.

Use `osint_deep` when you want the plugin to assemble the combined evidence
dossier in one call; use the individual tools when you need to control depth,
cost or source mix. A dossier assembled by `osint_deep` still needs the
corroboration and timeline judgement above — it is evidence gathering, not a
verdict.

## Tools — Quick Reference

CLI: `eva osint status|search|news|wiki|govdata|archive|github|deep`, every
subcommand also accepts `--json`. Exact argument names/semantics live in
`osint_status` output and the tool schemas — check them before first use in a
new environment rather than guessing flags.

| Tool | CLI | Purpose | Key needed? |
| --- | --- | --- | --- |
| `osint_status` | `eva osint status` | Endpoint/provider inventory, which tiers are configured (Brave/Tavily/GitHub token), limits, caveats. No network secrets. | No |
| `osint_search` | `eva osint search` | Federated web search: DuckDuckGo Lite keyless baseline with automatic Bing HTML fallback (redirect-unwrapped) when DuckDuckGo yields no rows, optionally Brave/Tavily when configured. Title/URL/snippet leads — fetch full pages with `deep-read` before relying on a claim. | No (DDG/Bing); Brave/Tavily keys optional |
| `osint_news` | `eva osint news` | News search via GDELT + Google News RSS: headlines, outlet, dates, links. A lead list, not article text; corroborate in step 4. | No |
| `osint_wiki` | `eva osint wiki` | Wikipedia/Wikidata entity lookup and relation expansion (the rabbit-hole expander). Bounded depth; record each hop. | No |
| `osint_govdata` | `eva osint govdata` | Canada/US CKAN dataset search: dataset id/title, portal, resources. A dataset's existence is not proof its numbers say what a secondary source claims — open the resource. | No |
| `osint_archive` | `eva osint archive` | Wayback CDX + Internet Archive lookup: captures for a URL, closest snapshot, timestamps. | No |
| `osint_github` | `eva osint github` | GitHub code/repo/user search for provenance and public claims about code/projects. | No token works, rate-limited; token raises limits |
| `osint_deep` | `eva osint deep` | Combined evidence dossier across the above in one call. Still apply the Rabbit-Hole Protocol and Verification Checklist yourself. | No (degrades to keyless tiers) |

## Key Tiers — Honesty About What Works

Run `osint_status` first and report tiers as they actually are; never imply a
paid tier ran when only the keyless tier did.

- **Works keyless (no settings keys):** DuckDuckGo Lite web search, GDELT +
  Google News RSS news, Wikipedia/Wikidata, Canada/US CKAN, Wayback CDX +
  Internet Archive, and GitHub at unauthenticated limits. `osint_deep`
  assembles a dossier from these alone.
- **Needs a settings key (optional upgrades):** Brave Search and Tavily inside
  `osint_search` (`brave_*` / `tavily_*` settings or `BRAVE_API_KEY` /
  `TAVILY_API_KEY` env). Without them those providers are simply absent — not
  failed, not hidden. Their absence is reported, not silently zero.
- **GitHub token (optional):** raises GitHub rate limits and unlocks fuller
  search; without it expect aggressive rate limiting and partial results.
  Never ask the user to paste any key/token into chat — point them to the
  plugin settings or environment variable, and verify via `osint_status`
  (`configured` flags, key *source*, never key values).

If a tier is unconfigured, say "keyless tier only (Brave/Tavily not
configured)" in the report so the user knows the evidence ceiling.

## Caveats

- **DuckDuckGo HTML fragility.** The keyless search tier scrapes DuckDuckGo
  Lite HTML: markup changes, bot walls, throttling and result drift are
  expected failure modes, not bugs in your query. On breakage: fall back to
  `osint_news` (GDELT/Google News RSS), `osint_wiki`/`osint_govdata` for the
  entity, or a configured Brave/Tavily tier via `search-scout-ops`; then
  document the workaround in this skill the same turn (see Self-Update Rule).
- **GDELT / query biases.** GDELT coverage skews by language, outlet
  syndication and its own indexing; `hybridrel`-style ranking and headline
  counts are signals, not a census. Google News RSS reflects Google's
  clustering and freshness choices. Absence of a result means "not found by
  this query/index", never "did not happen".
- **GDELT is rate-limit prone (HTTP 429).** On 2027-01-02 GDELT answered 429 to
  this host (and a direct curl) for 25+ minutes after a short burst; the
  gdelt-desk plugin 0.1.1 now paces calls and cools down after a 429. `osint_news`
  takes `source=auto|gdelt|google` (default auto): when GDELT 429s in auto mode the
  call still returns Google rows with `partial: true` and an `errors[]` entry — read
  it, and state GDELT was rate-limited in your report. If GDELT is known to be in a
  cooldown, pass `source=google` and use a `when:1h`-style query slice instead of
  waiting. Never keep polling GDELT on 429.
- **Google News time slicing is a query operator, not an argument.** `osint_news`
  passes `timespan` to GDELT only; to slice Google's feed to the last hour put
  `when:1h` inside the query string (`query="<topic> when:1h"` — a topic term is
  required, plain `when:1h` returns nothing). Hour presets work; minute forms such as
  `when:25m` or `when:30m` are not operators and are matched as literal text.
- **Modelled / reported data is not truth.** AIS vessel positions, flight
  tracks, news reports, and modelled/estimated figures (track forecasts,
  dataset estimates, wiki infobox values) are reports or models with error
  bars: delayed, spoofable, incomplete or simply wrong sometimes. Cross-check
  against a second independent type of source (official notice, primary
  record, archive) before asserting them; label estimates as estimates.
- **Attribution rules.** Every reported claim names its source (publisher or
  dataset/portal + URL) and when it was fetched (`fetched_at`). Distinguish
  event date from publication date from fetch date. Quote sparingly and link
  rather than reproducing long excerpts; respect paywalls, robots and
  copyright — an archive snapshot is provenance, not a licence to republish.
- **Privacy: public sources only.** This desk is for public records about
  public matters. Do not hunt for or publish private individuals' home
  addresses, phone numbers, emails, account IDs or other non-public personal
  data; do not assemble dossiers on private people beyond what a legitimate
  public-record check (e.g. a named public official/company officer acting in
  that role) strictly requires. No credential handling: never request, accept,
  echo or store passwords, API keys, tokens or codes in chat, reports or
  skills; queries themselves leave this machine to the selected providers —
  keep queries free of confidential/private data unless the user accepts that
  exposure.
- **Search snippets are leads.** Snippets, headlines and `osint_deep` summaries
  can be stale, truncated or wrong. Open the source (`deep-read`) before a
  claim carries weight in your answer.

## Author's Self-Update Rule

If a source breaks during a task — DuckDuckGo Lite markup/bot wall, a GDELT
or RSS endpoint change, CKAN/Wayback/GitHub behaviour change, a newly
unconfigured tier — **document the workaround in this skill in the same turn**
(patch the Caveats/Key-Tiers section with what broke, how you detected it, and
what you used instead), keeping both copies in sync. A workaround that exists
only in chat does not exist. Do not silently route around a broken source and
leave the next run to rediscover it.

## Verification Checklist

Before reporting, confirm every item; report failures as failures.

- [ ] `osint_status` (or `eva osint status --json`) checked first; key tiers
      reported honestly (keyless ranks as keyless; no key values shown).
- [ ] Every factual claim names its source + URL and a `fetched_at` timestamp;
      event date, publication date and fetch date are not conflated.
- [ ] Each load-bearing claim is corroborated by at least two independent
      sources, or explicitly labelled single-source / uncorroborated.
- [ ] Government/primary records were preferred where available (`osint_govdata`,
      filings, official publications); secondary commentary is labelled as such.
- [ ] Rabbit-hole hops are recorded as sourced relations (`A —relation→ B`),
      bounded in depth, and stopped when they stopped adding evidence.
- [ ] Archived material is cited with snapshot URL + capture timestamp, and
      quoted as archived-at-that-date, never as current.
- [ ] Timeline is chronological, with contradictions and gaps shown.
- [ ] **Dead ends are reported as dead ends**: no-result queries, dead links,
      unconfigured tiers, rate limits and broken sources are stated plainly —
      not dressed up as negative findings ("not found" ≠ "false").
- [ ] Privacy rule held: public sources only, no private-person data, no
      credentials requested/handled, queries contained no confidential data.
- [ ] Any source breakage found en route is documented in this skill
      (both copies) the same turn, per the Self-Update Rule.

## Related Skills

- `search-scout-ops` — Tavily/Brave/Perplexity federated search and cited answers.
- `gdelt-desk-ops` — pure keyless GDELT DOC 2.0 news discovery and its limits.
- `deep-read` — fetch and brief a specific page/PDF/repo in full.
- `fact-check` — verdict on a single claim from assembled evidence.
- `flightradar` — live aircraft positions/tracks (reported positions, not truth).
- `vessel-watch-ops` — AIS vessel lookup and area traffic.
- `seaway-bridges` — Seaway lock/bridge status and vessel arrivals.

## Verify the Plugin

- `eva osint status --json` — provider/key-tier inventory, limits, caveats; no secrets.
- `eva osint search "test query" --json` — keyless DDG baseline returns results
  (or a clearly reported fragility/rate-limit error); Brave/Tavily appear only
  when configured.
- `eva osint news "topic" --json` — GDELT/Google News RSS leads with outlet + date.
- `eva osint wiki "<entity>" --json` — entity summary + relations within depth cap.
- `eva osint govdata "<dataset topic>" --json` — CKAN hits with portal + dataset id.
- `eva osint archive "<url>" --json` — Wayback/IA captures with timestamps.
- `eva osint github "<query>" --json` — repo/code hits; unauthenticated limits apply without a token.
- `eva osint deep "<question/entity>" --json` — combined dossier; check its
  per-source attribution and `fetched_at` fields against the checklist above
  before quoting any of it.
