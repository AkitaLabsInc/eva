---
title: "Trial Scout Ops — Search ClinicalTrials.gov trials and study details"
sidebar_label: "Trial Scout Ops"
description: "Search ClinicalTrials.gov trials and study details"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Trial Scout Ops

Search ClinicalTrials.gov trials and study details.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/trial-scout-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `clinical-trials`, `health`, `research`, `clinicaltrials`, `medical` |
| Related skills | [`clinic-coach`](../../optional/research/research-clinic-coach.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Trial Scout Ops

ClinicalTrials.gov study search and record lookup through the `trial-scout`
plugin (public API v2, keyless). Use it to find registered studies by
condition, term and location, and to read one study's normalized record.

## When to Use

- The user asks "are there clinical trials for …?", "what trials are
  recruiting near …?", or "is there a study of …?".
- The user names a trial (NCT id) or wants details on one: status, sponsor,
  phase, enrollment, sites, eligibility text, primary outcomes, contacts.
- A clinician-coaching, research or news workflow needs the registry record
  for a condition or intervention before a conversation with a care team.
- Checking whether a study's recruitment status or eligibility summary
  changed since it was last discussed.

Not for: medical advice, diagnosis, treatment recommendations, predicting
whether someone qualifies, finding unregistered/expanded-access programs
outside the registry, or contacting participants. The registry only covers
studies that sponsors have registered and kept current.

## Tools (`eva trial …`)

All three tools live on the `trial-scout` toolset. The plugin is keyless, uses
only stdlib `urllib`, and contacts only `clinicaltrials.gov` over HTTPS.

### `trial_status`

Arguments: none. No network.

Returns endpoints, limits, timeout, settings, disclaimer and caveats:
`{ok, plugin, version, keyless, sources, limits, settings, timeout_seconds,
not_medical_advice, disclaimer, caveats, notes}`.

`limits` includes `search_limit_max` (25), `status_filter`, `nct_id_format`,
`locations_top_search` (5), `locations_top_detail` (10),
`brief_summary_max_chars` (1200) and `eligibility_criteria_max_chars` (4000).
Run this first when you need to quote limits or the disclaimer.

### `trial_search`

Arguments: `condition` (sent as `query.cond`) and/or `term` (sent as
`query.term`) — at least one is required; optional `location` (`query.locn`);
optional `status` (default `RECRUITING`; one status, a comma-separated list, or
`ALL` to omit the status filter); optional `limit` (1–25; omit for the plugin's
`default_search_limit`, default 10).

Statuses: `RECRUITING`, `NOT_YET_RECRUITING`, `ACTIVE_NOT_RECRUITING`,
`COMPLETED`, `ENROLLING_BY_INVITATION`, `TERMINATED`, `SUSPENDED`,
`WITHDRAWN`, `UNKNOWN`, `AVAILABLE`. `ALL` must be used alone.

Queries `https://clinicaltrials.gov/api/v2/studies` with a field projection
(`NCTId,BriefTitle,OverallStatus,Phase,LeadSponsorName,EnrollmentCount,
Condition,InterventionName,StartDate,CompletionDate,StudyType,LocationCity,
LocationState,LocationCountry,LocationFacility,PrimaryCompletionDate`),
`pageSize=limit` and `countTotal=true`. Returns:

```json
{
  "ok": true,
  "condition": "type 2 diabetes",
  "location": "Toronto",
  "term": null,
  "status": "RECRUITING",
  "limit": 10,
  "count": 52,
  "returned": 3,
  "results": [
    {
      "nct_id": "NCT07754461",
      "title": "A Study to Test Whether Survodutide …",
      "status": "RECRUITING",
      "phase": "PHASE3",
      "study_type": "INTERVENTIONAL",
      "sponsor": "Boehringer Ingelheim",
      "enrollment": 600,
      "conditions": ["Type 2 Diabetes"],
      "interventions": ["Placebo", "Survodutide"],
      "start_date": "2026-08-24",
      "completion_date": "2028-05-01",
      "primary_completion_date": "2028-01-17",
      "locations_top": [
        {"facility": "MD Anderson Cancer Center", "city": "Houston",
         "state": "Texas", "country": "United States"}
      ],
      "locations_count": 153,
      "url": "https://clinicaltrials.gov/study/NCT07754461"
    }
  ],
  "attribution": "ClinicalTrials.gov — https://clinicaltrials.gov",
  "disclaimer": "Not medical advice. …"
}
```

- `count` is the registry's `totalCount`, not `returned`.
- `locations_top` is a capped (5), de-duplicated sample of registered sites;
  `locations_count` is the unique total.
- Missing scalars are `null`, missing lists `[]`. `phase` joins multiple
  phases with `, ` (e.g. `PHASE1, PHASE2`).
- Errors: `ToolError` with `reason: "invalid_query"` (no condition/term or too
  long) or `"invalid_status"`; transport failures `"http"`, `"network"`,
  `"too_large"`, `"bad_upstream_response"`.

### `trial_detail`

Arguments: `nct_id` — must be exact `NCT` + 8 digits (e.g. `NCT07754461`).
Malformed ids return `ToolError` `reason: "invalid_nct_id"` — never repair or
guess an id; ask the user for the exact one. Unknown ids return
`reason: "not_found"` (HTTP 404).

Reads `https://clinicaltrials.gov/api/v2/studies/{nct_id}` and returns:

`{nct_id, title, official_title, status, status_verified_date, phase,
study_type, sponsor, collaborators, enrollment, enrollment_type, conditions,
interventions: [{name, type}], design: {allocation, intervention_model,
primary_purpose, masking}, start_date, primary_completion_date,
completion_date, first_posted_date, last_update_posted_date, brief_summary,
brief_summary_truncated, brief_summary_chars, eligibility: {sex, minimum_age,
maximum_age, healthy_volunteers, std_ages, criteria, criteria_truncated,
criteria_chars}, primary_outcomes: [{measure, timeframe, description}],
primary_outcomes_total, primary_outcomes_truncated, locations_top (max 10),
locations_count, contacts_top (max 3: {name, role, phone, email}),
contacts_count, has_results, source_url, attribution, disclaimer}`.

- **Truncation is disclosed**: `brief_summary` is cut at 1200 chars,
  `eligibility.criteria` at 4000 chars, `primary_outcomes` at 5 and
  `locations_top` at 10. Always check `*_truncated` / `*_total` / `*_chars`
  before saying a field is complete. If the full criteria matter, open
  `source_url` and tell the user it continues on ClinicalTrials.gov.
- `has_results` mirrors whether the registry lists posted results.
- Errors: `"invalid_nct_id"`, `"not_found"`, `"http"`, `"network"`,
  `"too_large"`, `"bad_upstream_response"`.

## CLI

```text
eva trial status [--json]
eva trial search [CONDITION] [--term TEXT] [--location TEXT] [--status STATUS] [--limit N] [--json]
eva trial detail NCT_ID [--json]
```

CLI failures exit `1` with `✗ …`; success exits `0`. `eva trial` prints usage.

## Caveats and Disclaimer

- **Registry data is self-reported** by study sponsors and investigators. It
  can lag behind reality, be incomplete, contain errors, or change at any
  time. Treat statuses and dates as "as registered", not as verified facts.
- **Recruiting status is not availability**: `RECRUITING` means the registry
  says the study is recruiting; a specific site may be closed, full or not
  enrolling at the moment. Confirm with the study team.
- **Eligibility criteria must be confirmed with study staff.** The registry
  text is a summary (and may be truncated here); only the study team can
  determine whether a person qualifies. Never tell the user they are eligible
  or ineligible based on this text.
- **Not medical advice.** Do not recommend for or against participation,
  treatments, or changes in care. Encourage the user to discuss options with a
  qualified clinician and the study's contact. In urgent situations, direct
  the user to emergency care.
- Contact details in `contacts_top` are the study's public registry contacts;
  do not treat them as personal contact information or scrape them in bulk.
- Search ordering is ClinicalTrials.gov's relevance order; a larger `count`
  does not mean better matches. Widen with `status=ALL` or drop `location`
  when a filtered search returns nothing — but say that you widened it.

## Coverage and Quirks

- The API rejects `ALL` in `filter.overallStatus`; the plugin omits the filter
  locally instead. Unknown statuses (e.g. `ENROLLING`) are rejected locally
  with `invalid_status`.
- `fields` is a closed projection: adding a field name the API does not know
  returns HTTP 400 (`Parameter 'fields' contains invalid field name`). The
  plugin's projection is fixed, so search hits lack modules not in the list.
- Live response for search: `{totalCount, studies: [{protocolSection: {...}}],
  nextPageToken?}`. Detail adds `derivedSection` and `hasResults`. Pagination
  uses `pageToken`/`nextPageToken`, which this plugin does not expose (limit is
  capped at 25 and only the first page is fetched).
- An unknown NCT id answers HTTP 404 with a plain-text body; invalid parameters
  answer HTTP 400 with a plain-text message that the plugin surfaces.
- No API key, account, telemetry, subprocesses or local files; requests are
  live and uncached. Keep call frequency modest.

## Verify

```bash
eva trial status --json                              # endpoints, limits, disclaimer
eva trial search "type 2 diabetes" --location Toronto --limit 5 --json
eva trial search --term "CAR-T" --status ALL --limit 5 --json
eva trial detail NCT07754461 --json                   # known recruiting study
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/trial-scout/tests -q
```

Live probe (2027-01-02): `GET https://clinicaltrials.gov/api/v2/studies` with
`query.cond=diabetes&query.locn=Toronto&filter.overallStatus=RECRUITING&pageSize=3&countTotal=true&fields=…`
returned HTTP 200 JSON `{totalCount: 52, studies: [3], nextPageToken}`; single
study `GET https://clinicaltrials.gov/api/v2/studies/NCT07754461` returned
`{protocolSection, derivedSection, hasResults}`; an unknown id returned HTTP
404 plain text; `filter.overallStatus=ALL` returned HTTP 400
(`Invalid value in parameter 'overallStatus'`), confirming `ALL` must omit the
filter.
