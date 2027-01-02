---
title: "Word Desk Ops — Define words, synonyms, antonyms, rhymes and suggestions via word-desk"
sidebar_label: "Word Desk Ops"
description: "Define words, synonyms, antonyms, rhymes and suggestions via word-desk"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Word Desk Ops

Define words, synonyms, antonyms, rhymes and suggestions via word-desk.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/word-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `dictionary`, `thesaurus`, `synonyms`, `antonyms`, `rhymes`, `datamuse`, `writing`, `language`, `research` |
| Related skills | [`humanizer`](../../bundled/creative/creative-humanizer.md), [`essay-review`](../../bundled/productivity/productivity-essay-review.md), [`lyric-workshop`](../../optional/creative/creative-lyric-workshop.md), [`hook-labs`](../../optional/creative/creative-hook-labs.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Word Desk Ops

Keyless dictionary, thesaurus, rhymes and autocomplete through the `word-desk`
plugin (toolset `word`), backed by two free public APIs: the Free Dictionary
API (`https://api.dictionaryapi.dev`) for definitions and Datamuse
(`https://api.datamuse.com`) for related words and suggestions. Setting:
`request_timeout_seconds` (default 20, range 5-120). Both sources are keyless
today; Datamuse's API page says an API key is required in all requests starting
2027-02-01 (not implemented here — the key mechanism is unpublished).

## When to Use

- "What does 'serendipity' mean?" / "Define 'well-known', with an example and
  pronunciation" — `word_define`.
- "Give me synonyms / antonyms for 'happy'" — `word_related(kind="synonyms" |
  "antonyms")`.
- "What rhymes with 'orange'?" or "words meaning something like serendipity"
  — `word_related(kind="rhymes" | "means_like")`.
- Autocomplete for writing or naming: `word_suggest(prefix)`.
- Writing tasks: pair with `humanizer` for voice, `essay-review` for drafts,
  and `lyric-workshop`/`hook-labs` for songs and headlines.

Not for: authoritative legal, medical, technical or academic definitions
(confirm with a recognised dictionary/style guide), multi-word phrase lookups
(input is a single word), or offensive-content screening (no filtering is done
or claimed).

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `word_status` | none | `{ok, plugin, keyless, sources, attribution, disclaimer, timeout_seconds, limits, endpoints, caveats, verified, verified_notes, notes}`. No network call. |
| `word_define` | `word` (single word), `limit?` (1-10 definitions per part of speech, default 3) | `{ok, service, word, phonetic?, audio?, meanings:[{part_of_speech, definitions:[{definition, example?, synonyms?}]}], source_urls?, source, attribution, disclaimer, request_url}`. |
| `word_related` | `word`, `kind?` (`synonyms|antonyms|rhymes|means_like`, default `synonyms`), `limit?` (1-20, default 10) | `{ok, service, word, kind, count, results:[{word, score?}], source, attribution, disclaimer, request_url, note?}`. |
| `word_suggest` | `prefix`, `limit?` (1-10, default 5) | `{ok, service, prefix, count, results:[{word, score?}], source, attribution, disclaimer, request_url, note?}`. |

- **Word validation.** Words and prefixes must be 1-64 ASCII letters, hyphens
  or apostrophes starting with a letter (`serendipity`, `well-known`, `can't`);
  input is lower-cased. Multi-word phrases are rejected with `invalid_word` /
  `invalid_prefix`. `word` is a single English word; do not pass phrases.
- **Define normalization.** Meanings are merged by `partOfSpeech` across the
  API's entry array; `limit` caps definitions **per part of speech** (not
  total). Empty `example`/`synonyms`, missing `phonetic`/`audio`, and missing
  `source_urls` are omitted; `source_urls` are deduped. HTTP 404 (or an empty
  200 array) returns `ToolError` `not_found`.
- **Related mapping.** `synonyms→rel_syn`, `antonyms→rel_ant`, `rhymes→rel_rhy`,
  `means_like→ml` on Datamuse `/words`. Rows are trimmed to `limit`; `score` is
  kept only when Datamuse returns a finite number (some items, e.g. some
  rhymes, omit it) and only ranks results — it has no other meaning. An empty
  list is a successful `count: 0` with a `note`, not an error. Rhymes and
  `means_like` often include multi-word phrases (e.g. "orange" → "door hinge").
- **Suggest.** Calls `/sug?s=<prefix>&max=<limit>`. Datamuse may return
  spell-corrections or semantically similar terms, so every suggestion need not
  start with the prefix.
- **Errors.** Handlers return `hermes_sdk.ToolError` (never raise) with
  `details.reason`: `invalid_word`, `invalid_prefix`, `invalid_kind`,
  `invalid_limit`, `not_found`, `rate_limited` (plus `details.status` and
  `details.retry_after` when present), `invalid_request`, `http_error`,
  `network_error`, `response_too_large`, `invalid_response`, `invalid_url`,
  `internal_error`.
- **CLI.** `eva word status|define|related|suggest`; failures exit 1 with `✗ …`;
  `--json` prints the full payload. `eva word define <word> [--limit N]`,
  `eva word related <word> [--kind KIND] [--limit N]`,
  `eva word suggest <prefix> [--limit N]`.

## Sources and Live Checks (2027-01-02)

- **Free Dictionary API** — `GET https://api.dictionaryapi.dev/api/v2/entries/en/{word}`:
  `serendipity` and `happy` returned HTTP 200 arrays of entries with `word,
  phonetic, phonetics[{text, audio}], meanings[{partOfSpeech, definitions[
  {definition, example?, synonyms[], antonyms[]}], synonyms[], antonyms[]}],
  license, sourceUrls` (`happy`: 3 meanings, 8 adjective definitions, phonetic
  `/ˈhæpi/`, license CC BY-SA 4.0, Wiktionary source URL).
  `zzzznotawordxyz` returned **HTTP 404** `{"title":"No Definitions Found",
  "message":"Sorry pal, we couldn't find definitions for the word you were
  looking for.","resolution":"..."}`. No auth header was required; the site
  publishes no numeric rate limit.
- **Datamuse** — `GET https://api.datamuse.com/words?rel_syn=happy&max=5` →
  HTTP 200 `[{word:"blessed",score:1001}, ...]`; `rel_ant=happy&max=3` →
  `sad`, `distressed`, `unhappy`; `rel_rhy=orange&max=3` →
  `[{word:"door hinge",score:6,numSyllables:2}]`; `ml=serendipity&max=3` →
  `luck`, `godsend`, `trouvaille`; `sp=seren*&max=3` → `serenity`, `serene`,
  `serendipity`. `GET /sug?s=seren&max=5` → HTTP 200
  `[{word:"serenity",score:224065}, ...]`. Unknown/no-match queries return
  HTTP 200 `[]`.
- **Datamuse key deadline:** `https://www.datamuse.com/api/` states the API is
  free and keyless for up to 100,000 requests/day until 2027-02-01, and that
  **starting February 1, 2027 an API key will be required in all requests**,
  limited to 100,000 requests/day per API key. The page also says `score` has
  no interpretable meaning beyond ranking, `/words` `max` ≤ 1000 (default 100),
  `/sug` `max` ≤ 1000 (default 10), and multiword expressions may be returned.
  Datamuse has not published where/how to send a key, so this plugin sends none.

## Caveats

- **Not authoritative.** Definitions come from a free community/open-source API
  whose entries are largely Wiktionary content; synonyms/antonyms are WordNet-
  based and rhymes/`means_like` are statistical or associative. Results can be
  incomplete, dated, regional or wrong. Confirm legal, medical, technical,
  academic and publishing usage with a recognised dictionary or style guide.
- **Licensing.** Each definition response carries `source_urls` (and upstream
  `license`, often CC BY-SA 4.0). The plugin returns source URLs but does not
  verify or enforce licence terms; check attribution/share-alike obligations
  before republishing definitions or examples.
- **Datamuse key deadline (2027-02-01).** Keyless Datamuse worked on
  2027-01-02, but its docs require an API key from 2027-02-01 (100,000
  requests/day per key). The plugin does not send a Datamuse key because the
  mechanism is unpublished, so `word_related` and `word_suggest` will likely
  fail after that date until Datamuse documents key transport and the plugin is
  updated. Check `word_status` for the deadline and current caveat text.
- **No offensive-content filtering.** Definitions, examples, synonyms and
  suggestions are passed through verbatim from upstream and may include
  offensive, vulgar, slang or sensitive wording. The plugin does not filter,
  rate or censor content and makes **no** filtering claim; don't tell users
  results are filtered.
- **Scores and coverage.** Datamuse `score` is a relative ranking value only
  and may be absent; rhymes/`means_like` can include multi-word phrases;
  suggestions are popularity-ranked and may not share the prefix. Free
  community services have no SLA; occasional 429/5xx or latency variation is
  possible. `audio` and `source_urls` point to external sites and are not
  fetched or verified.
- **Network behaviour.** Stdlib `urllib` only: read-only HTTPS GETs to
  `api.dictionaryapi.dev` and `api.datamuse.com` with
  `User-Agent: EvaWordDesk/0.1 (contact@example.invalid)`, per-request timeout
  (default 20 s), 2 MiB response cap. No telemetry, subprocesses or disk writes.

## Workflow

1. **Check `word_status`** when source availability, limits, attribution or the
   Datamuse key deadline matters (offline).
2. **Define** with `word_define(word, limit)`; quote the part of speech,
   pronunciation and an example if useful, and include the source URL when the
   user needs to verify wording.
3. **Find related words** with `word_related(word, kind, limit)`: synonyms and
   antonyms are WordNet-based; rhymes/`means_like` are suggestions, so review
   them for fit rather than presenting them as exact equivalents. Handle empty
   results (`count=0` + `note`) as "nothing found", not an error.
4. **Autocomplete** with `word_suggest(prefix)` for naming/writing; remember
   Datamuse may stray from the literal prefix (spell-corrections/semantic
   neighbours).
5. **On 429**, wait `retry_after` seconds before retrying. On `not_found`,
   check spelling or try the base form of the word.
6. **Don't overclaim:** never say results were filtered or authoritative;
   surface the community-source caveat for consumer-facing definitions and the
   Datamuse key deadline when recommending related-word features for ongoing
   use.

## Verify

- `eva word status --json` — sources, limits, key deadline, caveats and probe
  notes (no network call).
- `eva word define serendipity --limit 2 --json`
- `eva word related happy --kind synonyms --limit 5 --json`
- `eva word related orange --kind rhymes --json`
- `eva word suggest seren --limit 5 --json`
- Error paths exit 1 with `✗ ...` (e.g. `two words`, `--kind bogus`,
  `--limit 99`, unknown word `zzzznotawordxyz`).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/word-desk/tests -q`
