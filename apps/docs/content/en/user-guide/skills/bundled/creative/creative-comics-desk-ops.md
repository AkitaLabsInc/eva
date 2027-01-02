---
title: "Comics Desk Ops — xkcd latest, lookup and random comics; CC BY-NC attribution"
sidebar_label: "Comics Desk Ops"
description: "xkcd latest, lookup and random comics; CC BY-NC attribution"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Comics Desk Ops

xkcd latest, lookup and random comics; CC BY-NC attribution.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/creative/comics-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `xkcd`, `comics`, `humor`, `fun`, `media`, `creative` |
| Related skills | [`brainstormer`](../../bundled/creative/creative-brainstormer.md), [`humanizer`](../../bundled/creative/creative-humanizer.md), [`quiz-desk-ops`](../../bundled/creative/creative-quiz-desk-ops.md), [`songwriting-and-ai-music`](../../bundled/creative/creative-songwriting-and-ai-music.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Comics Desk Ops

xkcd comics through the `comics-desk` plugin: latest comic, lookup by number and a
random pick. Keyless, read-only, no cache.

## When to Use

- "Show me the latest xkcd." → `comics_latest`.
- "What's xkcd #1 / #614 / #2500?" → `comics_get` with `num`.
- "Give me a random xkcd." → `comics_random` (1..latest, retries missing numbers).
- A quick fun break, a comic to open a meeting or newsletter, or a light example in a
  conversation — always with attribution.

Not for: searching xkcd by keyword, title or transcript — **xkcd has no search API**.
Only `https://xkcd.com/info.0.json` (latest) and
`https://xkcd.com/{num}/info.0.json` (one comic) exist. To find a comic, browse known
numbers or search locally over comics you have already fetched; never imply a search
route exists.

## Tools (toolset `comics-desk`)

| Tool | Arguments | Returns |
|---|---|---|
| `comics_status` | none (no network) | `{ok, plugin, version, verified_at, checked_at, latest_verified_num, latest_verified, coverage, limits, attribution, license, sources, settings, caveats}`. |
| `comics_latest` | none | `{ok, source:"xkcd", fetched_at, latest:true, num, title, date, alt, img, url, explain_url, transcript?, news?, link?}` from `https://xkcd.com/info.0.json`. |
| `comics_get` | `num` (integer >= 1) | Same shape from `https://xkcd.com/{num}/info.0.json`. Missing numbers (e.g. #404) return `ToolError` reason `not_found`. |
| `comics_random` | none | Latest-lookup then a random `num` in 1..latest; returns the comic shape plus `{random:true, latest_num}`. Retries up to 3 picks if a pick is missing. |

Comic fields: `num`, `title`, `date` (`YYYY-MM-DD`), `alt`, `img`, `url`
(`https://xkcd.com/{num}/`), `explain_url`
(`https://www.explainxkcd.com/wiki/index.php/{num}`, community wiki). `transcript`
(optional) is omitted when xkcd returns an empty string; `news` and `link` appear only
when non-empty. Handlers return `hermes_sdk.ToolError` (never raise) with reasons
`invalid_num`, `not_found`, `http`, `network`, `too_large`, `bad_upstream_response`,
`error`.

CLI (all accept `--json`; errors print `✗ …` and exit 1):

```bash
eva comics status --json
eva comics latest --json
eva comics get 614 --json
eva comics random --json
```

## Source (live-checked 2027-01-02)

- `GET https://xkcd.com/info.0.json` → HTTP 200 JSON: `num`, `title`, `safe_title`,
  `alt`, `transcript`, `img`, `year`, `month`, `day`, `news`, `link`. Live values:
  `num` 3345, `title`/`safe_title` `"Cover"`, `year` `"2027"`, `month` `"1"`, `day`
  `"1"`, `transcript` `""`, `img https://imgs.xkcd.com/comics/cover.png`. Latest number
  at check: **3345**.
- `GET https://xkcd.com/1/info.0.json` → HTTP 200: `num` 1, `title` `"Barrel - Part 1"`,
  `year` `"2006"`, `month` `"1"`, `day` `"1"`, non-empty `transcript`, `img`
  `https://imgs.xkcd.com/comics/barrel_cropped_(1).jpg`.
- `GET https://xkcd.com/404/info.0.json` and
  `GET https://xkcd.com/9999999/info.0.json` → **HTTP 404**. #404 intentionally does not
  exist; `comics_get` maps HTTP 404 to `ToolError` reason `not_found`.
- `GET https://xkcd.com/3345/` → HTTP 200 (human page);
  `GET https://www.explainxkcd.com/wiki/index.php/3345` → HTTP 200 (community wiki).
- `GET https://xkcd.com/license.html` → HTTP 200 linking to
  `https://creativecommons.org/licenses/by-nc/2.5/`.
- **No search API.** There is no endpoint for title, keyword or transcript search — do
  not invent one or present local filtering as an xkcd search feature.

## Caveats

- **Attribution is required; noncommercial only.** xkcd is by Randall Munroe, licensed
  **CC BY-NC 2.5**. Credit `xkcd` and link to https://xkcd.com/ when sharing a comic,
  image, alt text or transcript; commercial reuse needs permission.
- **`alt` is part of the joke.** Always show the alt text with the title/image; the comic
  is often incomplete without it.
- **Transcripts are optional.** Many comics return `transcript: ""` (the latest did on
  2027-01-02); some older ones contain reader-written text. Do not treat an absent
  transcript as official or guaranteed.
- **Not every number exists.** Numbers start at 1 and run to the current latest, but
  missing numbers (notably #404) return 404. `comics_random` retries up to 3 missing picks
  before returning `not_found`.
- **`explain_url` is a community wiki.** explain xkcd is reader-maintained, not an
  official xkcd page, and may lag or be missing for new/obscure comics.
- **Live, uncached:** every call reflects xkcd at that moment; nothing is archived
  locally. Not affiliated with or endorsed by xkcd or Randall Munroe.

## Workflow

1. Call `comics_latest` for "today's xkcd" and present `title`, `alt`, `img` and the
   `url`; offer `explain_url` for context rather than summarizing the joke yourself.
2. Call `comics_get` when the user names a number; if it returns `not_found`, tell them
   which number is missing (e.g. #404) and suggest `comics_latest` for the current max.
3. Call `comics_random` for a surprise pick; mention the range `1..latest_num` and show
   attribution (`xkcd` / CC BY-NC 2.5).
4. For "find a comic about X", state plainly that xkcd has no search API and offer to
   browse nearby numbers or work from titles the user provides.
