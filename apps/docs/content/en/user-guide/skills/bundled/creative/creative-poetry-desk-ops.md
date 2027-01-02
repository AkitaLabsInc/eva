---
title: "Poetry Desk Ops — PoetryDB poem discovery, reading and quotation caveats"
sidebar_label: "Poetry Desk Ops"
description: "PoetryDB poem discovery, reading and quotation caveats"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Poetry Desk Ops

PoetryDB poem discovery, reading and quotation caveats.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/creative/poetry-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `poetry`, `literature`, `writing`, `reading`, `poetrydb` |
| Related skills | [`brainstormer`](../../bundled/creative/creative-brainstormer.md), [`humanizer`](../../bundled/creative/creative-humanizer.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Poetry Desk Ops

Poetry discovery through the `poetry-desk` plugin (toolset `poetry-desk`):
`poetry_status`, `poetry_authors`, `poetry_search`, `poetry_random`. CLI:
`eva poetry status|authors|search|random`.

## When to Use

- Finding a classic poem by author, title or a remembered word.
- Reading a poem aloud, pulling verses for a card, toast, epigraph or post.
- Getting writing or reading inspiration from a random public-domain poem.
- Checking which authors are in the corpus before promising a poem exists.
- Not for current or copyrighted poetry: PoetryDB is a small public-domain /
  classic corpus, not a full anthology or a poetry search engine for new work.
  Use web search or a library for contemporary poets.

## Quick Reference

| Need | Tool | Arguments |
|---|---|---|
| Source/limits/licence notes | `poetry_status` | none (no network) |
| Authors in the corpus | `poetry_authors` | `query`? substring, `limit` 1–200 (default 200) |
| Poems by author/title/word | `poetry_search` | `author`?, `title`?, `text`? (at least one), `limit` 1–50 (default 20) |
| Random poem(s) | `poetry_random` | `count` 1–10 (default 1) |

`poetry_search` returns `{ok, provider, query, text_mode, limit, count,
limit_reached, poems, source_url, attribution}`. Each poem is normalized to:

```json
{"title": "Ozymandias", "author": "Percy Bysshe Shelley", "lines": ["..."], "linecount": 14}
```

- `author` and `title` are case-insensitive **substring** matches; combining
  them returns poems matching both (AND).
- `text` must be **one word** and matches whole-word in poem lines (PoetryDB
  `:word` mode). Multi-word `text` returns a `ToolError`
  (`reason: unsupported_text_query`) — search for one distinctive word instead.
- `lines[]` is plain text; empty strings mark stanza/section breaks.
- `linecount` excludes empty lines (so `len(lines)` can be larger).
- A missing match returns `ok: true` with `count: 0`, `poems: []` — not an
  error. `limit_reached: true` means the local limit may have cut results.

CLI: `eva poetry status [--json]`,
`eva poetry authors [--query TEXT] [--limit N] [--json]`,
`eva poetry search [--author TEXT] [--title TEXT] [--text WORD] [--limit N] [--json]`,
`eva poetry random [--count N] [--json]`.

## Procedure

1. **Check the source notes once.** `poetry_status` is free (no HTTP) and
   reports the corpus scope (129 authors on 2027-01-02), limits, licence and
   caveats.
2. **Confirm the author is present if a request names one.** `poetry_authors`
   with a substring `query` (e.g. `Dickinson`) is one request and avoids a
   misleading empty search for an author PoetryDB does not carry.
3. **Search with the most specific field available.** Title when known
   (`title="Ozymandias"`); author + title when a title is common
   (`author="Shakespeare", title="Sonnet 18"`); a single remembered word with
   `text` when only a phrase is known (e.g. `text="fly"`). Prefer `text` alone
   unless you also know the poet or title; one request per call.
4. **Read or quote from `poems`.** Present `lines` in order, preserving stanza
   breaks as blank lines. Use `title`, `author`, `linecount` for captions.
5. **Get a random poem for inspiration.** `poetry_random` with `count=1`
   (or up to 10) returns fresh normalized poems; don't request more than you
   will read — each call is one live request and poems vary in length.
6. **Share with attribution.** When quoting outside the conversation, credit:
   *Poetry data from PoetryDB (https://poetrydb.org), licensed under CC BY 4.0.*
7. **Handle failures honestly.** Network, rate-limit or upstream errors come
   back as ToolErrors with reasons (`network_error`, `rate_limited`,
   `upstream_unavailable`, `invalid_limit`, `invalid_query`,
   `unsupported_text_query`). Never invent a poem or a "quote" when a tool
   fails; report that PoetryDB could not be reached or that the poem is absent.

## Sourcing and Caveats

- **Source**: PoetryDB — &lt;https://poetrydb.org> · docs
  &lt;https://poetrydb.org/index.html> · reference
  &lt;https://github.com/thundercomb/poetrydb/blob/main/README.md>.
- **Licence**: the curated PoetryDB edition/database is **CC BY 4.0**; poem
  texts are public domain (Project Gutenberg and similar archives). Attribution:
  *Poetry data from PoetryDB (https://poetrydb.org), licensed under CC BY 4.0.*
- **Coverage is uneven and small.** 129 authors in the live `/author` probe on
  2027-01-02. Many poets and poems are absent; don't tell the user "no such
  poem exists" — say it is not in PoetryDB. Popular poems may also be only
  excerpts or have standardized titles.
- **Edition fidelity.** Lines are plain text with PoetryDB's editorial choices
  (titles standardized, punctuation/line breaks from its source edition, no
  scholarly apparatus). For publication, exams or attribution-sensitive use,
  check a print or scholarly edition before quoting as definitive.
- **Text search is whole-word and single-token.** Plain `/lines/<substring>`
  queries answered HTTP 503 in live probes on 2027-01-02; only `:word` mode is
  reliable. Author/title matches are substrings, so `author="Emily"` also
  returns Emily Bronte.
- **Random can repeat.** Separate `poetry_random` calls may return the same
  poem. The plugin caps `count` at 10 even though `/random/20` answered 200.
- **One request per call.** No caching and no automatic retries. Don't loop on
  errors; PoetryDB is a small volunteer service and can answer HTTP 503.

## Verification

- `eva poetry status --json` → `ok: true`, `source: "https://poetrydb.org"`,
  limits (`search_max_limit: 50`, `authors_max_limit: 200`,
  `random_max_count: 10`), licence containing `CC BY 4.0`, caveats mentioning
  the 129-author snapshot and the `/lines` HTTP 503 quirk.
- `eva poetry authors --query Dickinson --json` → matching author names,
  `count`/`total`.
- `eva poetry search --title Ozymandias --json` → normalized poem with
  `title`, `author`, `lines`, int `linecount`.
- `eva poetry search --text moon --limit 2 --json` → `text_mode: "word"` and up
  to 2 poems; `--text "two words"` → exit 1 with `✗` naming the single-word
  restriction.
- `eva poetry random --count 2 --json` → 2 normalized poems.
- Live endpoints checked 2027-01-02: `/author` (129 authors),
  `/author,poemcount/Emily%20Dickinson;3/title,author,lines,linecount`,
  `/lines,poemcount/moon:word;2/...`, `/author,title/Shakespeare;Sonnet/...`
  (154 poems), `/random/1|10|20` (200), `/random/50` (503), missing match
  `{"status": 404, "reason": "Not found"}` (HTTP 200).
- Offline tests:

  ```bash
  cd /srv/eva-agent
  timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project \
    --with pytest --with pydantic --python /usr/pkg/bin/python3.14 \
    python -m pytest /srv/eva-market/plugins/poetry-desk/tests -q
  ```
