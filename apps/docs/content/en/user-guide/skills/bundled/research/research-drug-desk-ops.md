---
title: "Drug Desk Ops — Look up drugs, shortages, labels and interaction text"
sidebar_label: "Drug Desk Ops"
description: "Look up drugs, shortages, labels and interaction text"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Drug Desk Ops

Look up drugs, shortages, labels and interaction text.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/drug-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `drugs`, `medication`, `health-canada`, `dailymed`, `rxnorm`, `drug-shortages`, `research` |
| Related skills | [`clinic-coach`](../../optional/research/research-clinic-coach.md), [`recall-watch-ops`](../../bundled/research/research-recall-watch-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Drug Desk Ops

Medication information through the `drug-desk` plugin: Canadian drug product
registry rows (Health Canada DPD), Canadian shortage/discontinuation reports
(Health Product Shortages Canada), U.S. FDA label sections (NLM DailyMed) and
drug-interaction label text (RxNorm + openFDA). Informational only — not
medical advice, no dosing advice.

## When to Use

- The user asks what a Canadian drug product is, which company markets it, or
  wants to resolve a Drug Identification Number (DIN) or brand name.
- The user asks whether a drug is in shortage in Canada or wants current
  shortage/discontinuation reports.
- The user wants a label's uses, contraindications, warnings, adverse reactions
  or interaction text for a U.S. FDA-approved product (DailyMed).
- The user asks "can I take X with Y?" — use `drug_interactions` to gather the
  FDA label Drug Interactions text, then tell them to confirm with a pharmacist;
  do not invent severity grades or a pairwise verdict.
- A clinic-prep, recall or fact-check workflow needs cited medication facts
  (`clinic-coach`, `recall-watch-ops`, `fact-check`).

Not for: dosing advice, diagnosis, treatment decisions, prescribing,
emergency care, drug-level interpretation, or veterinary/compounding advice.
For emergencies or suspected overdose, direct the user to local emergency
services or a poison centre.

## Tools (`eva drug …`)

All five tools live on the `drug-desk` toolset. Stdlib `urllib` only; HTTPS,
per-request timeout, descriptive User-Agent, JSON cap 4 MiB / XML cap 6 MiB.
Handlers return `ToolError` (never raise); CLI failures exit `1` with `✗ …`.

### `drug_status`

No arguments, no network. Returns `{ok, plugin, version, keyless_sources,
auth_required_sources, countries, coverage, sources, limits, settings,
timeout_seconds, disclaimers, caveats, notes}`. `settings` reports only whether
shortage credentials are configured and their source (`settings` or
`environment`) — never values. Call this first when unsure what is configured.

### `drug_search`

Arguments: `query` (required: name, brand or 8-digit DIN), `source`
(`all` default, `canada`, `us`), `limit` (1–25; omit for
`default_search_limit`, default 10).

- `canada` → Health Canada DPD `drugproduct/?brandname=<name>` or
  `?din=<8 digits>` (always filtered; never the full ~47,000-product dump).
- `us` → DailyMed `spls.json?drug_name=&pagesize=&page=1`.
- `all` queries both and interleaves hits round-robin up to `limit`; an 8-digit
  DIN skips DailyMed with a note.
- Returns `{ok, query, source, count, results, source_counts, totals, errors,
  note, disclaimer}`. DPD rows carry `{name, brand_names, din, ingredient, company,
  status, drug_code, class_name, descriptor, last_update_date, source, source_url}`;
  DailyMed hits carry `{name, brand_names, din, ingredient, company, status, setid,
  title, published_date, spl_version, source, source_url}`.
- DPD rows leave `ingredient` and `status` null (the `drugproduct` endpoint does
  not return them) and have no `setid`/`title`/`published_date`/`spl_version` keys;
  DailyMed hits carry `setid`/`title`/`published_date`/`spl_version` and null
  `din`/`drug_code`/`class_name`. `company` on DailyMed is parsed from the trailing
  `[MANUFACTURER]` in the label title.
- With `source="all"`, a failure of one source is reported in `errors` while the
  other source's hits are still returned. With `source="canada"` or `"us"`, the
  upstream failure is raised as the ToolError reason (`network`, `http`, …).
- Zero matches → `ToolError` `not_found`; empty query → `invalid_query`; bad
  source → `invalid_source`.

### `drug_shortages`

Arguments: `query` (optional name/brand or 8-digit DIN), `limit` (1–50,
default 20).

- Source: Health Product Shortages Canada `api/v1` (the old
  `drugshortagescanada.ca/api/v1/drugshortages` endpoint redirects and answers
  HTTP 404 since the January 2026 site move). It requires a free, verified
  account: `POST /login` with email + password returns an `auth-token` header,
  then `GET /search` with that header (rate limit 1000 requests/hour).
- Configure `shortages_api_email` and either the `DRUG_DESK_SHORTAGES_PASSWORD`
  profile secret (preferred; `optional_env`) or `shortages_api_password`.
- Without credentials → `ToolError` `auth_required` (explains the setup and the
  retired old endpoint). Rejected login/token → `auth_failed`. HTTP 429 →
  `rate_limited`.
- Uses `term=<query>` (or `din=<8 digits>`) plus `orderby=id&order=asc` as the
  API docs require for multi-report pulls. Returns `{ok, query, count, total,
  limit, offset, page, total_pages, shortages, source, source_url, attribution,
  note, disclaimer}`. Each report: `{id, drug, company, strength, dosage_form,
  status, type, din, start_date, estimated_end, tier, updated_date, source,
  source_url}`; missing fields are null.
- No matches → `not_found`.

### `drug_label`

Arguments: `query` (drug name; searches DailyMed and opens the top match),
`setid` (DailyMed SPL UUID to open a specific label instead), `limit` (1–10,
default 5, search matches).

- Reads `spls.json?drug_name=…` then `spls/{setid}.xml`; DailyMed's detail
  `.json` answers HTTP 415 and `Accept: application/xml` answers HTTP 406, so
  the plugin sends `Accept: */*` and parses XML with ElementTree.
- Returns `{ok, query, setid, title, manufacturer, effective_date, uses_short,
  sections, section_keys, truncated, matches, match_count, source, url,
  attribution, disclaimer}`.
- `sections` (when present): `boxed_warning`, `indications_and_usage`,
  `contraindications`, `warnings_and_cautions`, `adverse_reactions`,
  `drug_interactions`, `dosage_forms_and_strengths`, `description`,
  `clinical_studies`, `how_supplied`. Text comes from section `<text>` nodes
  (including nested sub-sections, excluding `<title>` headings), capped at 1,500
  chars per section and 6,000 total; `truncated` flags any cut.
- **`dosage_and_administration` is deliberately not returned** — do not supply
  dosing from this tool; direct the user to the label or a pharmacist.
- `url` is the citable DailyMed page
  (`https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=…`).
- Unknown drug/setid → `not_found`; malformed setid → `invalid_setid`; no
  query and no setid → `invalid_query`. U.S. labeling can differ from Canadian
  product monographs.

### `drug_interactions`

Arguments: `names` (2–8 drug names) **or** `rxcuis` (2–8 RxCUIs), not both.

- Names resolve via RxNorm `rxcui.json?name=`; the first RxCUI is used and any
  extra IDs appear in `rxcui_candidates`. RxCUIs resolve to names via
  `rxcui/{cui}/properties.json`.
- **NLM retired the RxNav drug-drug interaction API on 2024-01-02.**
  `/REST/interaction/list.json?rxcuis=…` returns HTTP 404 `Not found` (verified
  2027-01-02). The plugin therefore fetches each drug's FDA label
  `drug_interactions` (or `drug_interactions_table`) section from openFDA
  (`api.fda.gov/drug/label.json`, `limit=5`, first label that actually carries
  interaction text) and reports `pairwise_available: false` plus an explanatory
  `note`.
- Returns `{ok, drugs, interactions, missing, errors, pairwise_available,
  source, note, disclaimer}`. Each interaction is `{severity: null, description,
  drugs: [name], drug, rxcui, source, label_set_id, label_url, kind}`.
  `severity` is always null — label sections carry no severity grade. Do not
  present this as a complete interaction checker or assign severity yourself.
- Text is HTML-stripped, entity-decoded and capped at 1,200 chars. Drugs with
  no label/section appear in `missing` (`no_label`,
  `no_drug_interactions_section`, `rxnorm_name_unresolved`, or an upstream
  reason); all-empty → `not_found`, all-request-failed → the upstream reason.
- If RxNorm resolution fails but openFDA works by name, the tool still returns
  label text with `rxcui: null`, `resolved: false` and entries in `errors`.

## CLI

```text
eva drug status [--json]
eva drug search QUERY [--source all|canada|us] [--limit N] [--json]
eva drug shortages [QUERY] [--limit N] [--json]
eva drug label [QUERY] [--setid UUID] [--limit N] [--json]
eva drug interactions --names A,B [--json]
eva drug interactions --rxcuis 11289,5640 [--json]
```

`--names` and `--rxcuis` accept comma lists and may be repeated. CLI failures
exit `1` with `✗ …`.

## Source and Licence Notes (verified live 2027-01-02)

- **Health Canada DPD** (`https://health-products.canada.ca/api/drug/`):
  keyless; documented endpoints include `drugproduct/`, `activeingredient/`,
  `form/`, `company/`, `status/`, `packaging/`, `route/`, `schedule/`,
  `therapeuticclass/`, `veterinaryspecies/` (docs:
  `https://health-products.canada.ca/api/documentation/dpd-documentation-en.html`).
  There is **no `/brand/` endpoint** — brand lookups use
  `drugproduct/?brandname=`. The plugin only uses `drugproduct/` with a filter.
  Direct TCP from the Eva host to `health-products.canada.ca` timed out on 443
  and 80 when probed on 2027-01-02; the paths and shapes were confirmed against
  the live service via a remote fetch. If DPD is unreachable from the host,
  `drug_search(source="all")` still returns DailyMed hits plus an `errors` entry.
- **NLM DailyMed** (`https://dailymed.nlm.nih.gov/dailymed/services/v2/`):
  keyless; SPL metadata search + XML labels; U.S. FDA-approved labeling.
- **NLM RxNorm** (`https://rxnav.nlm.nih.gov/REST/`): keyless; name/RxCUI
  resolution. Interaction endpoints are retired (HTTP 404).
- **openFDA** (`https://api.fda.gov/drug/label.json`): keyless; 240 requests/min
  and 1,000/day per IP without a key. Used only for Drug Interactions text.
- **Health Product Shortages Canada** (`https://healthproductshortages.ca/api/v1`):
  account required (free, verified email; 1000 requests/hour); docs at
  `https://healthproductshortages.ca/blog/52`. Data is submitted by
  manufacturers. The site's HTML pages sit behind Cloudflare bot verification;
  `drug_shortages` uses only the `/api/v1` JSON endpoints.
- Plugin code is MIT. Health Canada data is published under the Open Government
  Licence – Canada 2.0 (attribute Health Canada); do not imply endorsement by
  Health Canada, NLM, FDA or the manufacturers.
- Shortage reports and labels are third-party content: quote them as source
  data, keep the `source_url`/`url`, and flag when fields are null rather than
  filling gaps.

## Medical Safety

**Informational only — not medical advice. No dosing advice.** Always tell the
user to verify with a pharmacist or physician and the official product label or
monograph before acting on any medication detail; the label/monograph is
authoritative. Never:

- calculate, adjust or suggest a dose, schedule, taper or substitution;
- tell someone a drug is "safe" or "unsafe" for them, or that an interaction
  is absent because `missing`/`interactions` is empty;
- present the openFDA label text as a pairwise interaction verdict or severity
  rating;
- use DailyMed U.S. labeling as if it were the Canadian product monograph
  (formulations, indications and warnings can differ);
- treat a shortage report as proof a pharmacy has or lacks stock — reports are
  manufacturer-submitted and can lag; confirm with the pharmacy.

Pregnancy, breastfeeding, children, renal/hepatic impairment, allergies,
polypharmacy and suspected overdose all require a clinician or poison centre,
not this plugin.

## Privacy and Credentials

- Don't ask for or repeat personal health information; a drug name, DIN or
  RxCUI is enough.
- Shortage credentials belong in plugin settings (`shortages_api_email`) and
  the `DRUG_DESK_SHORTAGES_PASSWORD` profile secret. Never echo, log or display
  the password; `drug_status` shows only booleans/source.
- In an interactive session, if a user pastes a password, do not repeat it —
  point them to `optional_env` / plugin settings and redact it in any summary.
- Requests go only to the hosts above over HTTPS; no telemetry, subprocesses,
  local files or caching.

## Coverage and Quirks

- DPD covers Canadian products (~47,000 approved/marketed/dormant/cancelled);
  it is a registry, not a clinical reference. `ingredient` and `status` are
  null in search rows because `drugproduct/` omits them — do not infer them.
- DailyMed search returns U.S. labels; many strengths/manufacturers share a
  name. `query` opens the top hit and lists `matches`; use `setid` to open a
  different match. SPL text can be long — sections are capped and marked `…`.
- An 8-digit numeric query is a DIN only for Canada (`source="all"` skips US).
  Do not pad, shorten or "repair" a DIN; the plugin passes it through as given.
- RxNorm name lookup is approximate and can return multiple RxCUIs; the first
  is used and extras are listed. For precision, pass `rxcuis`.
- `drug_shortages` requires credentials; do not loop retries on `auth_required`
  — tell the user what to configure. On `rate_limited`, wait before retrying.
- Keep call volume modest: `drug_search` = 1–2 requests, `drug_label` = 2,
  `drug_interactions` = 2 per drug + 1 per drug, `drug_shortages` = 2.

## Verify

```bash
eva drug status --json
eva drug search metformin --source us --limit 2 --json
eva drug search 02230711 --source canada --json
eva drug label Lipitor --limit 2 --json
eva drug interactions --names warfarin,ibuprofen --json
eva drug shortages --json          # auth_required until an account is configured
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/drug-desk/tests -q
```

Live probe (2027-01-02): DailyMed search/label XML, RxNorm `rxcui.json` and
properties, and openFDA label search returned HTTP 200; `spls/{setid}.json`
returned 415 and `Accept: application/xml` returned 406; RxNav
`interaction/list.json` returned 404 `Not found`; `drugshortagescanada.ca`
redirected to `healthproductshortages.ca` and answered 404; DPD paths/shapes
were confirmed via remote fetch while direct host TCP timed out.
