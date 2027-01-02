---
title: "Entity Desk Ops — GLEIF LEI entity search, detail and relationships"
sidebar_label: "Entity Desk Ops"
description: "GLEIF LEI entity search, detail and relationships"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Entity Desk Ops

GLEIF LEI entity search, detail and relationships.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/entity-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `gleif`, `lei`, `legal-entity`, `due-diligence`, `company-registry`, `research`, `relationships` |
| Related skills | [`filings-watch-ops`](../../bundled/research/research-filings-watch-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`open-data-explorer-ops`](../../bundled/research/research-open-data-explorer-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Entity Desk Ops

Keyless Global Legal Entity Identifier (LEI) lookup through the `entity-desk`
plugin (toolset `entity`): legal-name search, single-record detail and reported
direct parent/children. No API keys; the only setting is
`request_timeout_seconds` (default 20, range 5-120).

## When to Use

- "What is the LEI for Apple Inc.?" / "Look up this company's GLEIF record."
- Due diligence: confirm a legal entity's registered name, legal and headquarters
  address, jurisdiction, legal form, status and registration dates.
- Corporate-structure leads: who does GLEIF report as this entity's direct parent
  or direct children?
- Sanity-checking an LEI quoted on an invoice, contract or filing.
- Not for ownership percentages, directors, financials, beneficial owners, good
  standing or litigation history — an LEI record carries none of those. Use company
  registries, filings and filings-watch-ops for those questions.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `entity_status` | none | `{ok, plugin, keyless, source, api_base, coverage, lei_format, limits, timeout_seconds, sources, caveats, verified, verified_notes, notes}`. No network call. |
| `entity_search` | `query` (legal name, required), `country?` (ISO2), `page?` (1-10000, default 1), `limit?` (1-25, default 10) | `{ok, service, query, country, page, limit, count, total, pages, results, source, request_url, note?}`; each result is `{lei, name, country, city, status, entity_status, registration_status, jurisdiction, url}`. |
| `entity_detail` | `lei` (20 alphanumeric chars, required) | `{ok, service, source, lei, name, legal_address, headquarters_address, jurisdiction, legal_form, entity_status, registration_status, initial_registration, last_update, next_renewal, managing_lou, category, registered_as, registered_at, conformity_flag, other_names, url, request_url}`. |
| `entity_relationships` | `lei` (required), `limit?` (1-25, default 25) | `{ok, service, source, lei, name, parent, children, children_total, truncated, limit, url, request_url, note?}`; `parent` is `{lei, name?}` or `null`, `children` is `[{lei, name?}]`. |

- **LEI format.** 20 alphanumeric characters, case-insensitive input upper-cased;
  only the format is validated, not the ISO 7064 mod-97-10 check digits.
- **Search filter.** Uses GLEIF `filter[entity.legalName]` plus optional
  `filter[entity.legalAddress.country]`; bracketed keys are sent percent-encoded by
  `urllib.parse.urlencode` (GLEIF answered 200 for both encoded and literal brackets
  on 2027-01-02). Results are in GLEIF's order, which is *not* a ranked identity
  match: `Apple` returned APPLE TREE, APPLE IMPRESSION, APPLE FABRICS first, while
  `Apple Inc.` returned Apple Inc. first. Unknown country codes return zero rows,
  not an error.
- **Field mapping.** `legal_address` / `headquarters_address` are `{lines, city,
  region, country, postal_code}` (from GLEIF `addressLines` / `city` / `region` /
  `country` / `postalCode`); `legal_form` is `{id, other}` or `null`. `status` in a
  search result is an alias of `entity_status` (GLEIF `entity.status`, e.g. ACTIVE,
  INACTIVE); `registration_status` is GLEIF `registration.status` (ISSUED, LAPSED,
  RETIRED…). `conformity_flag` is GLEIF `attributes.conformityFlag`
  (CONFORMING / NON_CONFORMING); GLEIF's current records showed no
  `conformingLegislationJurisdiction` field.
- **Relationships.** The plugin confirms the LEI record first, then reads
  `/direct-parent` and `/direct-children?page[size]=N&page[number]=1` (max 25).
  GLEIF answers `direct-parent` with HTTP 404 `errors[0].detail = "Related resource
  not found"` when no parent is reported — that becomes `parent: null` plus a
  `note`. Any other 404 is reported as `endpoint_unavailable`; unknown LEIs return
  `not_found`; other endpoint/network failures return their own `ToolError`.
  `children_total` comes from `meta.pagination.total`; `truncated=true` when more
  children exist than the cap.
- **Errors.** Handlers return a `ToolError` (never raise) with `details.reason`
  (`invalid_lei`, `invalid_query`, `invalid_country`, `invalid_limit`,
  `invalid_page`, `not_found`, `rate_limited`, `http_error`, `network_error`,
  `invalid_response`, `endpoint_unavailable`, `internal_error`) and `details.status`
  when upstream answered.
- **CLI.** `eva entity status|search|detail|relationships`; failures exit 1 with
  `✗ …`; `--json` prints the full payload.

## Due-Diligence Workflow

1. **Resolve the identity.** Search the exact legal name (add `country` when the
   name is common), open every plausible hit with `entity_detail`, and pick the
   record whose name, address and jurisdiction match the counterparty — never
   assume the first search row is the entity.
2. **Check freshness.** Read `entity_status` and `registration_status` together
   with `next_renewal` and `last_update`. ACTIVE + ISSUED with a future renewal is
   the normal current state; LAPSED, RETIRED, INACTIVE or an overdue renewal means
   the record is stale or the entity is no longer reporting. Report the dates you
   saw rather than a bare "active".
3. **Anchor to the official registry.** `jurisdiction` (e.g. `US-CA`, `DE`) plus
   `registered_as` and `registered_at` (GLEIF registration-authority code) tell you
   which company register to check. LEI data does not prove good standing, filing
   compliance, ownership or authority to sign.
4. **Treat relationships as leads.** `parent`/`children` are accounting-consolidation
   reports, not a beneficial-ownership chart: an entity may file a reporting
   exception, a parent may report a different consolidation chain, and subsidiaries
   are often absent. Never state "X owns Y" from `entity_relationships` alone.
5. **Cite.** Quote the LEI, `url`, `verified` date and any status/date fields used;
   tell the user which facts came from GLEIF and which still need registry proof.

## Caveats

- **Not a company registry.** An LEI record is an identity record. It does not show
  directors, owners, share capital, financials, charges, lawsuits or good standing.
- **Coverage varies.** Only entities that obtained an LEI appear; many small
  companies, trusts, unincorporated bodies and government units have none. Absence
  from search is not evidence an entity does not exist.
- **Self-reported data.** Records are supplied by the entity and validated by its
  managing LOU; names, addresses and status can lag reality. `managing_lou` is the
  LEI issuer, not an auditor or guarantor.
- **Search is literal-ish name matching.** Partial names return unrelated entities
  and diacritics/transliterations/punctuation affect matches; try the registered
  legal name, alternate spellings and `other_names`.
- **Relationships are incomplete by design.** Absence of a parent (or a reporting
  exception) does not prove independence; children lists can lag mergers or be
  capped at our 25-row limit (check `children_total`/`truncated`).
- **Live-verified 2027-01-02.** GLEIF API v1 answered 200 for the endpoints above;
  `/lei-records?page[size]=201` returned 400 (max page size 200); a missing LEI
  returned 404 `Resource lei-records with id … does not exist.` Field shapes and
  probe details are listed in `entity_status.verified_notes`.
- **Network behaviour.** Stdlib `urllib` only; HTTPS GETs to `api.gleif.org/api/v1/`
  with `User-Agent: EvaEntityDesk/0.1 (contact@example.invalid)`, per-request
  timeout, 4 MiB cap. No keys, telemetry, subprocesses or disk writes.

## Verify

- `eva entity status --json` — endpoints, limits, caveats (no network call).
- `eva entity search "Apple Inc." --country US --limit 3 --json`
- `eva entity detail HWUPKR0MPOU8FGXBT394 --json`
- `eva entity relationships 5493001KJTIIGC8Y1R12 --limit 5 --json`
- `eva entity relationships HWUPKR0MPOU8FGXBT394 --limit 3 --json` (no reported
  parent; 8 children, truncated).
- Error paths exit 1 with `✗ ...` (e.g. an invalid LEI or unknown LEI).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/entity-desk/tests -q`
