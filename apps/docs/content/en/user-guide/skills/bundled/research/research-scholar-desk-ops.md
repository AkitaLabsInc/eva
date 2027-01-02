---
title: "Scholar Desk Ops — Search scholarly literature via OpenAlex, PubMed and Europe PMC"
sidebar_label: "Scholar Desk Ops"
description: "Search scholarly literature via OpenAlex, PubMed and Europe PMC"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Scholar Desk Ops

Search scholarly literature via OpenAlex, PubMed and Europe PMC.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/scholar-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `research`, `literature`, `openalex`, `pubmed`, `europepmc`, `citations` |
| Related skills | [`book-scout-ops`](../../bundled/research/research-book-scout-ops.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`essay-review`](../../bundled/productivity/productivity-essay-review.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Scholar Desk Ops

Scholarly literature search through the `scholar-desk` plugin: OpenAlex, PubMed
E-utilities and Europe PMC (keyless, stdlib urllib only). Use it to find papers,
fetch normalized metadata and short abstracts, and look up OpenAlex authors and
their most-cited works.

## When to Use

- "What does the literature say about &lt;topic>?" or "find recent papers on …".
- Finding a paper by title/author and getting its DOI, PMID, venue, year,
  citation count and open-access link.
- Comparing citation counts across OpenAlex, PubMed and Europe PMC, or searching
  by publication-year range (`from_year`/`to_year`).
- Fetching a paper's metadata and short abstract from an OpenAlex id/DOI, PubMed
  PMID or Europe PMC id (`scholar_detail`).
- Resolving an author's OpenAlex identity, institution, works count and total
  citations, or listing their most-cited works (`scholar_author`).
- Building a candidate reading list before `deep-read` or `fact-check`.

Not for: downloading full text or bypassing paywalls (metadata and links only),
systematic-review-grade exhaustive search (each source is a capped query, not a
protocol), citation-graph analysis, medical/legal advice, or bibliographic
record correction. Verify publisher pages for authoritative metadata.

## Tools (toolset `scholar-desk`)

All tools are keyless and make no request in `scholar_status`.

### `scholar_status`

No arguments, no network. Returns `{ok, plugin, version, keyless, verified_on,
sources, limits, settings, timeout_seconds, user_agent, polite_pool, attribution,
caveats, notes}`. `sources` lists every endpoint; `polite_pool` explains the
OpenAlex mailto/keyless-budget note and NCBI request-rate guidance; `caveats`
summarizes coverage, citation-count and paywall limits.

### `scholar_search`

Arguments:

- `query` (required, 1–256 chars).
- `source`: `all` (default), `openalex`, `pubmed`, `europepmc`. `all` queries all
  three, merges and deduplicates by DOI (case-insensitive) and PMID.
- `from_year` / `to_year`: optional inclusive publication-year bounds
  (1800–2100; `from_year <= to_year`).
- `sort`: `relevance` (default) or `cited` (OpenAlex `cited_by_count:desc`,
  Europe PMC `sort=CITED desc`; PubMed has no citation count and cannot be
  citation-sorted — `sort_applied: false` with a note).
- `limit`: 1–25 (omit for `default_search_limit`, default 10; values are clamped
  at the store boundary).

Returns `{ok, plugin, query, source, from_year, to_year, sort, sort_applied,
limit, count, counts, returned, results, partial, errors, notes, verified_on}`.
`counts` are upstream totals per source; `count` is their sum and is **not**
deduplicated. Each result is:

```json
{
  "source": "openalex|pubmed|europepmc",
  "id": "W4396721167 | 43266477 | PPR1396414",
  "title": "…",
  "authors": ["first five author names"],
  "authors_total": 48,
  "year": 2024,
  "venue": "Nature",
  "doi": "10.1038/s41586-024-07487-w",
  "pmid": "38718835",
  "cited_by": 21670,
  "open_access": true,
  "open_access_url": "https://…",
  "url": "https://doi.org/10.1038/s41586-024-07487-w"
}
```

- Under `source: "all"`, `relevance` merges round-robin in order OpenAlex →
  PubMed → Europe PMC then dedupes; `cited` merges all, dedupes, then sorts
  `cited_by` descending with nulls last. Duplicate records fill missing fields
  (e.g. a PubMed PMID or citation count) into the retained record.
- Under `source: "all"`, a failing source is reported in `errors`
  (`[{source, reason, message}]`) with `partial: true` and results from the
  remaining sources; if every selected source fails, the ToolError is returned.
- Source-specific query details:
  - OpenAlex: `GET https://api.openalex.org/works?search=&per-page=&filter=
    from_publication_date:YYYY-01-01,to_publication_date:YYYY-12-31,type:article
    &sort=relevance_score:desc|cited_by_count:desc&select=…` (optional
    `mailto=`). Search is filtered to `type:article`.
  - PubMed: `esearch.fcgi?db=pubmed&term=&retmax=&retmode=json` (plus
    `mindate`/`maxdate`/`datetype=pdat` for years) followed by
    `esummary.fcgi?db=pubmed&id=…&retmode=json`. PubMed results have
    `cited_by: null` and `open_access: null` (unknown).
  - Europe PMC: `search?query=&format=json&pageSize=&resultType=core` (adds
    `(FIRST_PDATE:[… TO …])` for years and `sort=CITED desc` for cited).
- Errors: `invalid_query`, `invalid_source`, `invalid_sort`, `invalid_year`,
  `rate_limit` (HTTP 429), `network`, `http`, `not_found`, `too_large`,
  `bad_upstream_response`.

### `scholar_detail`

Arguments: `id` (OpenAlex work id `W…`, DOI `10.…` or `https://doi.org/…`,
PubMed PMID digits, or Europe PMC id such as `PPR…`/`PMC…`), optional `source`
(`openalex` | `pubmed` | `europepmc`). Without `source`, inference is: DOI or
OpenAlex id/URL → `openalex`; digits → `pubmed`; `PPR…`/`PMC…`/letter+digits →
`europepmc`; anything else → `invalid_id` (pass `source` to force).

Returns normalized metadata at top level: `{ok, plugin, source, id, title,
authors, authors_total, year, venue, doi, pmid, abstract_short,
abstract_truncated, abstract_chars, cited_by, topics, concepts, open_access,
open_access_url, url, type, publication_date, verified_on}` plus source extras:

- OpenAlex: `https://api.openalex.org/works/{id_or_doi}`; abstract is rebuilt
  from `abstract_inverted_index`; `concepts` and `topics` are top 5 names;
  `open_access` is `open_access.is_oa`, `open_access_url` is `oa_url`.
- PubMed: `esummary.fcgi` metadata plus `efetch.fcgi?db=pubmed&id=&
  rettype=abstract&retmode=xml` for the abstract and MeSH `topics` (capped at 5);
  also `volume`, `issue`, `pages`. A failed/malformed efetch degrades to
  `abstract_short: null` with an `abstract_note` (metadata still returned).
- Europe PMC: `EXT_ID:{id}` or `DOI:"…"` search; also `pmcid`,
  `publication_date`.
- `abstract_short` is capped at 2000 characters with `abstract_truncated` and
  `abstract_chars`; missing abstracts are `null`.
- Unknown ids → `not_found`; bad ids → `invalid_id`.

### `scholar_author`

Arguments: exactly one of `author_id` (OpenAlex `A5086198262` or
`https://openalex.org/A5086198262`) or `query` (name), plus `limit` (1–25,
default from settings) and `include_works` (default true, author_id branch only).

- `author_id`: `GET https://api.openalex.org/authors/{id}` (optional mailto)
  plus, unless `include_works: false`, `GET https://api.openalex.org/works?
  filter=author.id:{id}&sort=cited_by_count:desc&per-page=&select=…`. Returns
  `{ok, plugin, source, id, name, institution, institutions, works_count,
  cited_by_count, orcid, topics, top_works, url, limit, verified_on}` where
  each top work is `{id, title, year, cited_by, doi, venue, url}`.
- `query`: `GET https://api.openalex.org/authors?search=&per-page=` returns
  `{ok, plugin, source, query, limit, count, returned, results, verified_on}`;
  each result has the same author fields with `top_works: []`.
- Exactly one of `author_id`/`query` is required (`invalid_request` otherwise).

## CLI

```text
eva scholar status [--json]
eva scholar search QUERY [--source all|openalex|pubmed|europepmc] [--from-year N] [--to-year N] [--sort relevance|cited] [--limit N] [--json]
eva scholar detail ID [--source openalex|pubmed|europepmc] [--json]
eva scholar author [AUTHOR_ID] [--query NAME] [--limit N] [--no-works] [--json]
```

CLI failures exit `1` with `✗ …`; success exits `0`. `eva scholar` prints usage.
(Static check found no conflict for the `scholar` root; if one ever appears, the
command group can fall back to `scholar-desk`.)

## Citation and Peer-Review Caveats

- **Citation counts vary** by source, indexing and snapshot date. OpenAlex and
  Europe PMC counts do not necessarily match; PubMed returns no count here, so
  `cited_by` is null and cannot be used for citation sorting. Treat counts as
  rough signals, never as quality measures.
- **Preprints are not peer reviewed.** Europe PMC includes preprints (`PPR…`
  records) and OpenAlex can include non-article works (though search is filtered
  to `type:article`). Check the venue, DOI and article type before calling
  something peer-reviewed; a journal name or citation count is not proof of
  peer review.
- **OpenAlex misspellings exist**: phrasing, punctuation and spacing in OpenAlex
  metadata can differ from publisher pages (including titles such as "AlphaFold
  3"); verify against the DOI/publisher record before quoting.
- **Not all literature**: OpenAlex skews multidisciplinary with uneven
  non-English coverage; PubMed is biomedical; Europe PMC is life-sciences
  oriented. No search is exhaustive, and upstream `count` values are estimates
  (and are not deduplicated in `counts`).
- **Author ambiguity**: names repeat, change and vary; OpenAlex author ids and
  ORCIDs disambiguate. Author-level `cited_by_count` is not comparable across
  fields or career lengths.
- **Abstracts are truncated** at 2000 chars with disclosure; some records have
  no abstract. The `topics`/`concepts` labels are algorithmic OpenAlex
  classifications, not author keywords.
- **No paywall bypass**: the plugin returns only metadata and links exposed by
  the upstream APIs. It does not download full text or verify that returned
  links resolve; follow publisher/DOI links and respect licences.
- OpenAlex's live notice (2027-01-02) says keyless requests share one free
  daily budget per network IP and `mailto` does not raise it; HTTP 429 surfaces
  as `rate_limit` — back off rather than retrying in a loop.

## Live-Verified Endpoints (2027-01-02)

- OpenAlex search (`large language models`, 2024–2026, article, cited) returned
  `{meta: {count, per_page, page}, results: [...]}` with `id`, `doi`, `title`,
  `display_name`, `publication_year`, `cited_by_count`, `authorships`,
  `primary_location.source.display_name`, `open_access{is_oa, oa_url}`, `type`.
- OpenAlex work by `doi:10.1038/s41586-024-07487-w` returned `abstract_inverted_index`,
  48 `authorships`, 3 `topics`, 3 `concepts`; it also carries `ids.pmid`.
- OpenAlex authors search (`Yoshua Bengio`) returned
  `{meta: {count: 3}, results: [...]}` with `last_known_institutions`,
  `works_count`, `cited_by_count`, `orcid`; `/authors/A5086198262` and
  `/works?filter=author.id:A5086198262&sort=cited_by_count:desc` returned
  HTTP 200. OpenAlex `/works/doi:…` works; a missing W id returns HTTP 404.
- PubMed esearch returned `{esearchresult: {count, idlist}}`; esummary returned
  `{result: {uids, <pmid>: {title, authors, source, fulljournalname, pubdate,
  articleids}}}`; efetch `rettype=abstract&retmode=xml` returned
  `PubmedArticle` XML with labelled `AbstractText` and `MeshHeadingList`.
  Unknown PMIDs appear in esummary with `error: "cannot get document summary"`.
- Europe PMC search returned `{hitCount, resultList: {result: [...]}}`; core
  records carry `abstractText`, `authorList`, `journalInfo`, `pubYear`,
  `citedByCount`, `isOpenAccess` and `fullTextUrlList`. Both `EXT_ID:…` and
  `DOI:"…"` queries resolved.

## Verify

```bash
eva scholar status --json
eva scholar search "large language models" --source openalex --limit 3 --json
eva scholar search "large language models" --source all --sort cited --limit 5 --json
eva scholar detail 10.1038/s41586-024-07487-w --json
eva scholar detail 43266477 --json
eva scholar detail 25516281 --source europepmc --json
eva scholar author A5086198262 --json
eva scholar author --query "Yoshua Bengio" --limit 5 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --no-project --with pytest --python \
  /srv/eva-home/installs/c4b83665aad36203/environments/287b8834ab3840bbada057fcf608c3c9/venv/bin/python3.14 \
  python -m pytest /srv/eva-market/plugins/scholar-desk/tests -q
```

Attribution: OpenAlex (https://openalex.org, CC0 data), PubMed/NCBI
(https://pubmed.ncbi.nlm.nih.gov/), Europe PMC (https://europepmc.org/).
