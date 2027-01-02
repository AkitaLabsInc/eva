---
title: "Book Scout Ops — Find books on Open Library and Project Gutenberg"
sidebar_label: "Book Scout Ops"
description: "Find books on Open Library and Project Gutenberg"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Book Scout Ops

Find books on Open Library and Project Gutenberg.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/book-scout-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `books`, `open-library`, `project-gutenberg`, `reading`, `research` |
| Related skills | [`deep-read`](../../bundled/research/research-deep-read.md), [`essay-review`](../../bundled/productivity/productivity-essay-review.md), [`search-scout-ops`](../../bundled/research/research-search-scout-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Book Scout Ops

Book discovery through the `book-scout` plugin: Open Library catalog search,
work/edition/author records, and the Project Gutenberg catalogue via Gutendex
(keyless). Use it to find books by title or author, inspect a work's
bibliographic record, and get readable ebook links.

## When to Use

- The user asks "who wrote …?", "what year did … come out?", "is there an
  ebook of …?", or wants books like a title they already have.
- The user names an author and wants their bibliography, birth/death dates or
  top works (`book_author`).
- A reading, research or citation workflow needs ISBNs, publishers, edition
  details or cover images for a work (`book_detail`).
- Checking whether a Project Gutenberg ebook is available to read and in which
  formats (`read_url` / `formats`).
- Finding a book's Open Library page or work key to link from notes.

Not for: buying books, paywalled full-text search, downloading ebook files
(the plugin returns URLs only and never fetches them), or literary criticism —
hand that to `essay-review`, `music-reviewer` or `book-scout` companions.

## Tools (`eva book …`)

All four tools live on the `book-scout` toolset. The plugin is keyless, uses
only stdlib `urllib`, and contacts only `openlibrary.org`,
`covers.openlibrary.org`, `archive.org` and `gutendex.com` over HTTPS.

### `book_status`

Arguments: none. No network.

Returns `{ok, plugin, version, keyless, sources, limits, settings,
timeout_seconds, attribution, caveats, notes}`. `sources` lists every endpoint
(Open Library search/work/editions/author/author-search/author-works, covers,
Gutendex search and book), `limits` lists caps
(`search_limit_max` 25, `default_search_limit`, `query_max_chars` 256,
`gutenberg_page_size` 32, `description_max_chars` 1200, `bio_max_chars` 1200,
etc.), and `attribution` holds the Open Library and Project Gutenberg notes.

### `book_search`

Arguments: `query` (required), optional `limit` (1–25, default from
`default_search_limit` = 10), optional `source` = `all` (default),
`openlibrary` or `gutenberg`.

- `source: "all"` queries both sources and interleaves results round-robin,
  then caps to `limit`. Each result is:

```json
{
  "source": "openlibrary",
  "id": "/works/OL893414W",
  "key": "/works/OL893414W",
  "title": "Dune",
  "authors": ["Frank Herbert"],
  "year": 1965,
  "isbn": ["0575068566", "9780340960196", "059309932X", "0441010628", "9606232239"],
  "isbn_total": 8,
  "subjects": ["Dune (Imaginary place)", "Fiction", "Science fiction", "…"],
  "subjects_total": 21,
  "language": "eng",
  "languages": ["eng", "fre", "ger"],
  "cover_url": "https://covers.openlibrary.org/b/id/11481354-M.jpg",
  "read_url": "https://archive.org/details/dune0000herb",
  "editions": 156,
  "source_url": "https://openlibrary.org/works/OL893414W"
}
```

- Gutendex results use the same keys: `id`/`key` are the ebook number as a
  string (`"1342"`), `year` is `null`, `isbn` is `[]`, `editions` is `null`,
  `read_url` is the best format link (HTML → EPUB → plain text) and
  `source_url` is `https://www.gutenberg.org/ebooks/1342`.
- Envelope: `{ok, query, source, limit, count, counts, returned, results,
  partial, errors, attribution}`. `count` is the sum of `counts` (not
  de-duplicated between the two sources); Open Library's `numFound` is a
  search-engine estimate.
- **Partial failure is explicit**: under `source: "all"` if one source errors
  the other's results are returned with `partial: true` and an `errors` entry
  `{source, reason, message}`; if both fail a `ToolError` is returned. With a
  single source selected, its error is the `ToolError` directly.
- Search result `isbn`/`subjects` are capped at 5 in the result with
  `isbn_total`/`subjects_total` disclosing the upstream count.
- Errors: `invalid_query` (empty or >256 chars), `invalid_source`,
  `network`, `http`, `too_large`, `bad_upstream_response`.

### `book_detail`

Arguments: `id` — an Open Library work key (`/works/OL893414W`, `OL893414W`,
`works/OL893414W`, or the full `https://openlibrary.org/works/OL893414W` URL) or
a Project Gutenberg number (`1342`); optional `source` = `openlibrary` |
`gutenberg` to pin the source (otherwise inferred: work key → Open Library,
digits → Gutendex).

Open Library detail returns `{source, id, key, title, authors, authors_detail,
authors_total, first_publish_year, description, description_truncated,
description_chars, subjects, subjects_total, publishers, publishers_total, isbn,
isbn_total, edition_count, editions, language, languages, cover_url, read_url,
links, links_total, source_url, attribution}`.

- It reads the work JSON, the first 10 editions (`/editions.json?limit=10`) and
  resolves up to 3 author records (`/authors/OL…A.json`), best-effort: a failed
  author lookup keeps `{key, name: null, ...}` in `authors_detail` and omits the
  name from `authors`.
- `description` is capped at 1200 chars (`description_truncated`,
  `description_chars`); `subjects` at 15 (`subjects_total`); `publishers` at 5
  (`publishers_total`); `isbn` at 10 (`isbn_total`); `editions` at 5
  (`edition_count` is the true total); `links` at 5 (`links_total`).
- `first_publish_year` is Open Library's work value when present, otherwise the
  earliest 4-digit year parsed from the sampled edition `publish_date` values —
  a lower bound over that sample, not a guaranteed first edition (live work
  records sampled on 2027-01-02 carried no `first_publish_year` field).
- `read_url` is `null` for work detail (work JSON carries no Internet Archive
  id; search hits do).
- Errors: `invalid_id`, `invalid_source`, `not_found`, `http`, `network`,
  `too_large`, `bad_upstream_response`.

Gutendex detail returns `{source, id, key, title, authors, authors_detail,
description, description_truncated, description_chars, summaries_total,
subjects, subjects_total, bookshelves, bookshelves_total, translators, formats,
cover_url, read_url, copyright, media_type, download_count, editions, source_url,
attribution}` where `authors_detail` is
`[{name, birth_year, death_year}]`, `formats` is the MIME → URL map and
`read_url` prefers HTML → EPUB → plain text. Gutendex records have no
`first_publish_year`, `publishers`, `isbn` or `edition_count`.

### `book_author`

Arguments: exactly one of `author_id` or `query`, plus optional `limit`
(1–25, default `default_search_limit` = 10) and `include_works` (default true).

- With `author_id` (`/authors/OL79034A`, `OL79034A`, `authors/OL79034A`, or the
  full `https://openlibrary.org/authors/OL79034A` URL): fetches the author record
  and, unless `include_works: false`, the top works
  (`/authors/{id}/works.json?limit=10` by default). Returns `{source, id, key,
  name, personal_name, role, bio, bio_truncated, bio_chars, birth_date,
  death_date, alternate_names, alternate_names_total, photo_url, links,
  links_total, work_count, works_top, source_url, attribution}`. `role` is Open
  Library's author `title` field (e.g. `novelist`). `bio` is capped at 1200
  chars with disclosure; `alternate_names` at 10; `links` at 5; `works_top`
  lists up to 10 works by default (the `limit` argument sets the cap, max 25).
  `photo_url` is the covers author image only when the record lists a positive
  photo id; `work_count` is the works payload `size`.
- With `query`: Open Library author search (`/search/authors.json?q=&limit=`)
  returns `{ok, query, limit, count, returned, results, attribution}` where each
  result is `{source, id, key, name, birth_date, death_date, top_subjects,
  top_work, work_count, photo_url, source_url}`. `count` is `numFound`;
  `top_subjects` is capped at 5; `photo_url` is `null` because the author
  search endpoint carries no photo flag.
- Both or neither of `author_id`/`query` → `ToolError` `reason:
  "invalid_request"`. Malformed keys → `reason: "invalid_id"`.

## CLI

```text
eva book status [--json]
eva book search QUERY [--source all|openlibrary|gutenberg] [--limit N] [--json]
eva book detail ID [--source openlibrary|gutenberg] [--json]
eva book author [AUTHOR_ID] [--query NAME] [--limit N] [--no-works] [--json]
```

CLI failures exit `1` with `✗ …`; success exits `0`. `eva book` prints usage.

## Attribution, Copyright and Caveats

- **Open Library attribution**: when presenting Open Library records, say
  "Open Library — https://openlibrary.org" and link the work/author page.
  Open Library is a community-edited catalogue run by the Internet Archive:
  titles, authors, subjects, covers, ISBNs and descriptions can be incomplete,
  duplicated or wrong, and search totals are search-engine estimates. Open
  Library's API guidelines ask clients to identify themselves with a descriptive
  User-Agent and keep request rates modest (roughly 1 request/second
  unidentified, 3/second with a contact email). This plugin sends
  `Eva Book Scout/0.1 (contact@example.invalid)` and makes only the requests a
  single tool call needs.
- **Project Gutenberg public-domain note**: Project Gutenberg ebooks are
  generally public domain **in the United States only**. Copyright laws vary by
  country — check the ebook's page before redistributing, quoting at length or
  reusing the text. Gutendex is a third-party JSON API over the Project
  Gutenberg catalogue, not an official Project Gutenberg service; its
  availability and latency vary.
- Cover, read, link and source URLs are third-party links returned as data. The
  plugin never downloads covers or ebook files and does not verify those URLs
  resolve.
- Gutendex queries here are filtered to English (`languages=en`), so
  non-English Project Gutenberg ebooks do not appear; Gutendex book records
  also carry no publish year, ISBN, publisher or edition count.

## Coverage and Quirks

- Open Library search `fields` is a projection; unrequested fields (e.g.
  `ia`, `publisher`) are absent from hits. `numFound` is an estimate and varies
  with the query.
- Open Library work records sampled on 2027-01-02 did not include
  `first_publish_year`; only search docs did. Detail derives a fallback year
  from the sampled editions — treat it as a lower bound, not an exact first
  edition.
- Open Library `language` codes are MARC 3-letter codes (`eng`, `fre`);
  Gutendex uses ISO 639-1 (`en`). The plugin returns upstream codes as-is and
  does not translate between them.
- Gutendex canonical paths use a trailing slash (`/books/`, `/books/{id}/`);
  `/books` answered HTTP 301 to `/books/` when probed live on 2027-01-02, so
  the plugin requests the trailing-slash URLs directly.
- Gutendex uncached responses were very slow on 2027-01-02 (a `?search=dune`
  request took ~90 s; several timed out at 30–60 s) while cached pages answered
  instantly. Treat Gutendex timeouts as a transient upstream condition and
  prefer `source: "openlibrary"` or a retry; `source: "all"` reports it as
  `partial: true`.
- No API key, account, telemetry, subprocesses or local files; requests are
  live and uncached. Keep call frequency modest.

## Verify

```bash
eva book status --json
eva book search "dune frank herbert" --source openlibrary --limit 5 --json
eva book search "pride" --source gutenberg --limit 5 --json
eva book detail /works/OL893414W --json
eva book detail 1342 --json
eva book author /authors/OL79034A --json
eva book author --query "frank herbert" --limit 5 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/book-scout/tests -q
```

Live probe (2027-01-02): Open Library
`GET https://openlibrary.org/search.json?q=dune+frank+herbert&limit=3&fields=key,title,author_name,first_publish_year,isbn,cover_i,publisher,subject,language,edition_count,ia`
returned HTTP 200 `{numFound: 131, docs: [3]}`; `GET
https://openlibrary.org/works/OL893414W.json` returned the work with
`{key, title, description, authors, subjects, covers, links}` and
`/works/OL893414W/editions.json?limit=2` returned `{entries: [2], size: 156}`;
`GET https://openlibrary.org/authors/OL79034A.json` returned the author and
`/authors/OL79034A/works.json?limit=3` returned `{entries: [3], size: 149}`.
Gutendex `GET https://gutendex.com/books/?search=pride&languages=en&page=1`
returned `{count: 38, results: [32]}` and `/books/1342/` returned the single
book record.
