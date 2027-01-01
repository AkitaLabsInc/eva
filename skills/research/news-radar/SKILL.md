---
name: news-radar
description: "Watch the web for topics and digest only what is new."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [News, Monitoring, Digest, Research]
    category: research
    related_skills: [competitor-news-monitor, deep-read, morning-brief]
---

# News Radar Skill

Keep a standing watch on named topics and report only what is genuinely new since the last
digest: a short, cited summary grouped by topic, with duplicates and re-runs of old stories
filtered out. It is the general-purpose sibling of `competitor-news-monitor` (companies) —
this one watches topics, people, technologies or places. It reads and summarises; it never
posts, comments or acts on a story.

## When to Use

- "Keep an eye on <topic> and digest it weekly."
- A scheduled tick asks for the news-radar digest.
- "Anything new on <topic> since last time?"

## Prerequisites

- `web_search` / `web_extract` for collection; `read_file` / `write_file` for the watch state
  file under the profile home.
- `cronjob_manage` for the recurring tick (shape as in `competitor-news-monitor`).

## How to Run

Setup once (topics, sources, cadence, materiality bar), then a tick: search since the stored
cutoff, deduplicate by canonical URL and story, summarise only the new material items, advance
the cutoff, report. Silence is a valid tick outcome when nothing material arrived.

## Quick Reference

| Piece | Where |
|---|---|
| Watch contract | `news-radar/<slug>.json` (topics, sources, threshold, cutoff) |
| Tick output | digest grouped by topic, citations attached |
| Dedup key | canonical URL + story fingerprint |

## Procedure

1. **Freeze the topics.** Exact phrases, names and aliases; geography/language if relevant;
   what counts as material (launch, incident, decision, major release) versus noise (opinion,
   rewrites). Write the contract file.
2. **Schedule.** Create the cron tick pointing at this skill and the contract file. Pick a
   cadence the sources can feed; daily topics drown in weekly digests and vice versa.
3. **Collect since the cutoff.** Search with the cutoff date from the contract, overlapping by
   a day for late indexing. Record failures as unknown coverage, never as "no news".
4. **Deduplicate.** Drop items whose canonical URL or story fingerprint was already reported;
   a wire story republished on five sites is one item with the strongest source cited.
5. **Summarise the material only.** For each new item: two sentences max, primary-source link,
   publication date. Group by topic. If nothing clears the bar, the digest is one line saying
   so — do not pad it with filler.
6. **Advance the cutoff** only after a successful collection, and store which URLs were
   reported so the next tick cannot repeat them.

## Pitfalls

- A failed source means unknown, not quiet: say which source failed in the digest footer.
- Opinion columns and aggregator rewrites are not news; cite the primary source or drop it.
- Do not summarise from search snippets — extract the page (or say it could not be read).
- Publication date and event date differ; report the publication date.

## Verification

- No reported URL appears in two consecutive digests; every item cites a fetched page; the
  cutoff in the contract advanced exactly once per successful tick.
