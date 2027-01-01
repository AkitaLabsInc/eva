---
title: "Page Archivist — Capture web pages before they change, with provenance"
sidebar_label: "Page Archivist"
description: "Capture web pages before they change, with provenance"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Page Archivist

Capture web pages before they change, with provenance.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/web/page-archivist` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Archive`, `Web`, `Wayback`, `Preservation`, `Research` |
| Related skills | [`blocked-page-recovery`](../../bundled/web/web-blocked-page-recovery.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Page Archivist Skill

Capture a web page (or a small set) into a local, dated archive with provenance, so a later
"what did it say then?" can be answered from evidence. It works down the recovery ladder from
`blocked-page-recovery` when the live page resists, and it keeps live captures clearly
separated from snapshots. It archives; it does not republish other people's content beyond
the user's own keeping.

## When to Use

- "Save this page before it changes / disappears."
- Building an evidence bundle for research or a dispute.
- Periodic capture of a changelog/status page that matters.

## Prerequisites

- `web_extract` for live captures; `terminal` for checksumming and filing with the bundled
  conventions below.
- `blocked-page-recovery` for fetched-copy routes (Wayback, archive.today, Jina).

## How to Run

Capture, checksum, file with provenance sidecar. Room for error: a capture without the URL,
fetch date and route is not an archive, it is a loose file.

## Quick Reference

| Item | Rule |
|---|---|
| Directory | `archive/<YYYY-MM-DD>/<host>-<slug>/` |
| Sidecar | `provenance.json`: url, fetched_at, route, http status |
| Integrity | `sha256` of the body file recorded in the sidecar |

## Procedure

1. **Fetch live first.** `web_extract` the URL. Record the HTTP status and fetch timestamp.
   A live capture is labelled `live` in provenance — the gold standard.
2. **Fall back down the ladder.** On 403/429/paywall, use `blocked-page-recovery`: Wayback
   snapshot, archive.today, Jina (only with its key set), API pivot, browser last. The
   provenance records the actual route and snapshot date, never upgraded to "live".
3. **Normalise the body.** Save the extracted markdown/text as `body.md` (or the raw HTML when
   the user needs fidelity). Images: note their URLs in the sidecar; downloading binaries is
   opt-in.
4. **Fingerprint.** Compute the SHA-256 of the saved body (`terminal`: `shasum -a 256` or
   `sha256sum` where available) and store it in `provenance.json` with url, fetched_at, route,
   status and final URL after redirects.
5. **File it.** `archive/<date>/<host>-<slug>/body.md` + `provenance.json`. One directory per
   capture; re-captures get new dated directories, never overwrites.
6. **Report.** Path, route, snapshot date if any, and the checksum's first characters. Offer a
   diff against an earlier capture of the same URL when one exists.

## Pitfalls

- A snapshot presented as the live page is a false record: provenance is never cosmetic.
- Respect robots/paywalls for republication; private keeping for personal research is the
  use case here, and bulk mirroring of a site is out of scope.
- Redirects and consent walls change content; record the final URL actually fetched.
- Personal data on a page (emails, phone numbers) stays in the archive file; never repeat it
  in the chat report.

## Verification

- `provenance.json` exists, its checksum recomputes over `body.md`, and the route/date fields
  match how the body was actually obtained.
