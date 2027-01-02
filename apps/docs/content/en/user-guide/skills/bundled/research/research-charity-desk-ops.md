---
title: "Charity Desk Ops — Look up US nonprofits and their Form 990 filings"
sidebar_label: "Charity Desk Ops"
description: "Look up US nonprofits and their Form 990 filings"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Charity Desk Ops

Look up US nonprofits and their Form 990 filings.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/charity-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `charity`, `nonprofits`, `propublica`, `irs`, `form-990`, `due-diligence`, `research` |
| Related skills | [`fact-check`](../../bundled/research/research-fact-check.md), [`legal-brief`](../../optional/research/research-legal-brief.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`search-scout-ops`](../../bundled/research/research-search-scout-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Charity Desk Ops

US nonprofit lookup through the `charity-desk` plugin: the keyless ProPublica
Nonprofit Explorer API v2, built on IRS Exempt Organizations data (Business
Master File and Form 990 / 990-EZ / 990-PF filings). Find an organization and
its EIN, read its profile, and inspect reported financial figures filing by
filing — for donor due diligence, research and background checks.

## When to Use

- "Is this charity real / what is its EIN?", "Where is it based?", "What does
  its NTEE code mean?" → `charity_search`, then `charity_detail`.
- Comparing US nonprofits by name/city, or finding an organization's EIN to use
  with the IRS Tax Exempt Organization Search or state registries.
- Reviewing a charity's Form 990 filing history and self-reported revenue,
  expenses, assets and liabilities before donating (`charity_detail`).
- Checking whether a named organization has filings at all, or only PDF filings
  without extracted figures.

Not for: non-US charities, legal/tax/accounting advice, charity ratings, grant
decisions, downloading or analysing the 990 PDFs (the plugin returns URLs
only), or sending donations.

## Tools (`eva charity …`)

All three tools live on the `charity-desk` toolset. The plugin is keyless, uses
only stdlib `urllib`, and contacts only `projects.propublica.org` (API); the
Nonprofit Explorer page URL is returned as a link and never fetched.

### `charity_status`

Arguments: none. No network. Returns `{ok, plugin, version, toolset, keyless,
verified_on, source, endpoints, coverage, limits, timeout_seconds,
attribution, caveats, notes}`. `limits` includes `default_search_limit` 10,
`max_search_limit` 25, `api_results_per_page` 25, `max_query_chars` 200,
`ein_digits` 9, `search_page_zero_indexed` true, `max_page` 1000. `caveats` is
the due-diligence list; `notes` holds live-verification findings (2027-01-02).

### `charity_search`

Arguments: `query` (required; name, city or keywords, 1–200 chars), optional
`state` (2-letter USPS code), `page` (zero-indexed, 0–1000, default 0; the API
returns 25 rows per page), `limit` (1–25, default 10 — trims the rows kept from
that page).

- Calls `GET /api/v2/search.json?q=&page=&state[id]=`.
- Returns `{ok, query, state, page, limit, count, total_results, num_pages,
  cur_page, api_per_page, results, notes, attribution, fetched_at}`. Each
  result is `{ein, name, city, state, ntee_code, url}`:

```json
{
  "ein": "142007220",
  "name": "Pro Publica Inc",
  "city": "New York",
  "state": "NY",
  "ntee_code": "A20",
  "url": "https://projects.propublica.org/nonprofits/organizations/142007220"
}
```

- **Search hits carry no financial data.** Use `charity_detail` with the EIN.
- EINs are returned zero-padded to 9 digits (API integers trim leading zeros;
  the plugin uses `strein` or `zfill(9)`).
- `limit` trims one API page; to see more than 25 rows use `page`. Pages are
  zero-indexed.
- An out-of-range page (ProPublica answers HTTP 404 with a JSON body containing
  `organizations: []`, `total_results`, `num_pages`, `cur_page`) is returned as
  `count: 0`, `results: []` with an explicit note — not an error. Other 404s
  remain `not_found` errors.
- `state` is validated against USPS codes because the live API **silently
  ignores an invalid `state[id]`** (it returned unfiltered results for `XX`).
- Errors: `invalid_query`, `invalid_state`, `invalid_page`, `invalid_limit`,
  `not_found`, `rate_limited`, `http_error`, `network_error`,
  `invalid_response`, `response_too_large`.

### `charity_detail`

Arguments: `ein` — 9 digits, with or without the `XX-XXXXXXX` hyphen format.

- Calls `GET /api/v2/organizations/{ein}.json`. There is no separate filings
  call: `/organizations/{ein}/filings.json` returns HTTP 404 — filings come back
  embedded in the organization response.
- Returns `{ok, ein, name, address, city, state, zip, ntee_code, subsection,
  subsection_code, ruling_date, filings, filing_count, filings_with_figures,
  filings_pdf_only, url, notes, attribution, fetched_at}`. Each filing is
  `{year, tax_period, form, pdf_url, revenue, expenses, assets, liabilities}`:

```json
{
  "ein": "142007220",
  "name": "Pro Publica Inc",
  "address": "155 AVE AMERICA 13 FL",
  "city": "New York",
  "state": "NY",
  "zip": "10013-0000",
  "ntee_code": "A20",
  "subsection": "501(c)(3)",
  "subsection_code": 3,
  "ruling_date": "2008-02-01",
  "filings": [
    {
      "year": 2024,
      "tax_period": 202412,
      "form": "990",
      "pdf_url": "https://projects.propublica.org/nonprofits/download-filing?path=...",
      "revenue": 64268632,
      "expenses": 45741720,
      "assets": 108058174,
      "liabilities": 10000765
    }
  ],
  "filing_count": 3,
  "filings_with_figures": 2,
  "filings_pdf_only": 1,
  "url": "https://projects.propublica.org/nonprofits/organizations/142007220"
}
```

- `filings` merges `filings_with_data` (financial figures) and
  `filings_without_data` (PDF-only), newest `tax_prd` first. `form` maps
  `formtype` 0 → `990`, 1 → `990-EZ`, 2 → `990-PF` (and normalizes
  `formtype_str` like `990EZ` → `990-EZ`). PDF-only filings keep `null`
  revenue/expenses/assets/liabilities — the plugin never invents figures.
- `address` is the single street line ProPublica returns; `zip` is the
  separate ZIP field. `subsection` is derived for readability from
  `subsection_code` (1–29 → `501(c)(n)`, 92 → `4947(a)(1)`); the raw code is
  kept as `subsection_code`.
- An unknown EIN gets HTTP 200 with a placeholder `organization` `{id: 0,
  ein: 0, name: "Unknown Organization"}`, which the plugin maps to a
  `not_found` `ToolError` (no `status` key). An organization with no filings
  returns `filings: []` and a note.

## CLI

```text
eva charity status [--json]
eva charity search <query> [--state XX] [--page N] [--limit N] [--json]
eva charity detail <ein> [--json]
```

CLI failures exit `1` with `✗ …`; success exits `0`. `eva charity` prints
usage.

## Due-Diligence Caveats (read before relying on figures)

- **Source and coverage.** Data comes from IRS filings via ProPublica Nonprofit
  Explorer. Coverage is U.S. tax-exempt organizations in the IRS Business
  Master File and Form 990/990-EZ/990-PF filings; foreign charities, small
  organizations not required to file, and non-filers may be absent. Data lags
  the fiscal year.
- **Self-reported, not audited.** Revenue, expenses, assets and liabilities are
  as reported by the organization on its IRS return. They may be amended,
  restated, misclassified or missing. The plugin does not verify, audit or rate
  them. `null` means no extracted value — never estimate or fabricate it, and
  never treat a missing year as zero.
- **PDF-only years.** `filings_without_data` rows have a `pdf_url` but no
  figures; read the PDF (rate-limited link) if the numbers matter. ProPublica's
  extraction can also omit individual fields.
- **Search is fuzzy.** Matches are ranked by ProPublica's relevance score;
  similar names are common (chapters, affiliates, defunct entities). Confirm the
  match by EIN, city/state and the filing history before using it. Beware EIN
  leading zeros (`012345678` ≠ `12345678`).
- **Subsection ≠ deductibility answer.** `501(c)(3)` organizations are
  generally charitable and donations may be deductible; other subsections
  (e.g. `501(c)(4)`) are generally not. This is not tax advice — the donor's
  situation and the organization's current IRS status control.
- **Not legal, tax, accounting or charity-rating advice**, and not a substitute
  for due diligence: verify the EIN with the IRS Tax Exempt Organization Search
  (apps.irs.gov/app/eos), read the official 990 and audited financials, check
  state charity registration and charity-financial ratings, and be alert to
  name-squatting or fake-charity scams.
- ProPublica documents the API as a work in progress and subject to change;
  usage is subject to ProPublica's Data Terms of Use. Its filing PDF download
  links are rate limited.

## Verify

```bash
eva charity status --json
eva charity search "propublica" --limit 5 --json
eva charity search "propublica" --state NY --json
eva charity detail 142007220 --json
eva charity detail 14-2007220 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/charity-desk/tests -q
```

Live probe (2027-01-02 UTC, from this host):

- `GET /api/v2/search.json?q=propublica` returned HTTP 200 `{total_results: 6,
  organizations: [{ein: 142007220, strein: "14-2007220", name: "Pro Publica
  Inc", sub_name, city: "New York", state: "NY", ntee_code: "A20",
  raw_ntee_code, subseccd: 3, has_subseccd, have_filings, have_extracts,
  have_pdfs, score}, ...], num_pages: 1, cur_page: 0, page_offset: 0,
  per_page: 25, search_query: "propublica", selected_state: null, ...}`.
- Adding `state[id]=NY` returned HTTP 200 with `total_results: 1`,
  `selected_state: "NY"`. `state[id]=XX` returned all 6 results with
  `selected_state: null` (silently ignored). `page=2` beyond `num_pages: 1`
  returned HTTP 404 with body `{total_results: 6, organizations: [],
  num_pages: 1, cur_page: 2, page_offset: 50, per_page: 25, ...}`.
- `GET /api/v2/organizations/142007220.json` returned HTTP 200
  `{organization: {...}, filings_with_data: [14 rows], filings_without_data:
  [4 rows], data_source, api_version: 2}`. `organization` carried `ein`, `name`,
  `address: "155 AVE AMERICA 13 FL"`, `city: "New York"`, `state: "NY"`,
  `zipcode: "10013-0000"`, `subsection_code: 3`, `ntee_code: "A20"`,
  `ruling_date: "2008-02-01"`. With-data rows carried `tax_prd: 202412`,
  `tax_prd_yr: 2024`, `formtype: 0`, `pdf_url`, `totrevenue: 64268632`,
  `totfuncexpns: 45741720`, `totassetsend: 108058174`, `totliabend: 10000765`;
  without-data rows carried only `tax_prd`, `tax_prd_yr`, `formtype`,
  `formtype_str: "990"` and `pdf_url`.
- `GET /api/v2/organizations/000000000.json` returned HTTP 200 with
  `organization: {id: 0, ein: 0, name: "Unknown Organization", ...}` (mapped to
  `not_found`). `GET /api/v2/organizations/142007220/filings.json` returned
  HTTP 404. The website page
  `https://projects.propublica.org/nonprofits/organizations/142007220`
  answered HTTP 403 to curl from this host (bot protection) while the API was
  200; the plugin links to it but never fetches it.
- Changelog: search page size dropped from 100 to 25 (2023-09-12); v1 API
  removed (2023-07-13); `page` is zero-indexed.
