---
title: "Blocked Page Recovery — Use when a fetch fails: 403/429, paywall, WAF, bot wall"
sidebar_label: "Blocked Page Recovery"
description: "Use when a fetch fails: 403/429, paywall, WAF, bot wall"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Blocked Page Recovery

Use when a fetch fails: 403/429, paywall, WAF, bot wall.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/web/blocked-page-recovery` |
| Version | `1.1.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Research`, `Archives`, `Wayback`, `Paywall`, `WAF`, `Fallback` |
| Related skills | [`grounded-citations`](../../bundled/research/research-grounded-citations.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Blocked-Page Recovery

_Adapted from the original Hermes Agent skill set (MIT); Eva edition supports FreeBSD, NetBSD and Adamantium-based hosts._

Help the user find verifiable evidence when a public URL fails. Respect the publisher's access and rate limits. Preserve the source and date for every claim.

## When to Use

Use when `web_extract` returns an empty article, a temporary error or a page that does not contain the requested evidence. For private or restricted content, use a connected source the user is authorized to read or ask for the relevant file.

## Procedure

1. Record the requested claim, canonical URL, response status and date. Compare the title and a short passage with the expected article. An HTTP success can contain a consent notice or an error page.
2. For a rate limit, honor the retry interval. For an ordinary public page that needs rendering, use `browser_navigate` and `browser_snapshot` if available. Stop at a sign-in, payment or verification challenge.
3. Use `web_search` for an accessible first-party publication, public report, transcript or official feed that supports the same claim. Check author, date and scope. Cite the actual document read. A search snippet alone is insufficient.
4. For historical work, an authorized public snapshot can help establish what was visible on a particular date. Give the capture date and flag missing material. Never send private URLs, signed queries or internal documents to archive or proxy services.
5. When the user needs the current price, status or policy, verify a current source. If that fails, report the specific gap. Offer to read a supplied copy with `read_file`.

## Verification

State which page was unavailable, which evidence you could inspect and whether it supports the requested claim. Distinguish a direct quotation from a secondary report.

## Pitfalls

- A redirect stub, consent screen, generic search page or navigation menu can have a plausible length. Confirm the article title and a relevant passage.
- A later correction may supersede an older copy. Check for a notice on the publisher's public site.
- A signed or account-specific URL can contain private information. Keep it out of searches, logs and third-party services.
