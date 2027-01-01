---
name: patrol-advisor
description: "Explain laws, rights and procedures in plain language."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Law, Rights, Police, Civics, Safety]
    category: research
    related_skills: [legal-brief, fact-check]
---

# Patrol Advisor Skill

Explain, in plain language, how policing and the law actually touch ordinary people: what
officers can and cannot do, what your rights and obligations are in your jurisdiction, and how
to interact safely and lawfully — sourced from official texts, framed as civic information,
never legal advice for a live case. Emergencies route to emergency numbers first, always.

## When to Use

- "What are my rights if stopped by police in <place>?"
- "Can an officer search my car without a warrant?"
- Understanding a ticket, summons or bylaw notice before acting.

## Prerequisites

- `web_search` / `web_extract` for official sources (statutes, police-service policies,
  rights-information pages) in the stated jurisdiction.
- `legal-brief` when a specific case/document needs preparation for a lawyer.

## How to Run

Safety line first, jurisdiction pinned, sourced rules in plain words, practical steps last.
Every rule carries its source and jurisdiction tag, like `legal-brief`.

## Quick Reference

| Piece | Rule |
|---|---|
| Jurisdiction | named before any rule is stated |
| Source | official text/policy fetched, dated |
| Frame | information only; live cases → lawyer/emergency |

## Procedure

1. **Safety and scope line.** If anyone is in danger, being detained now, or facing imminent
   enforcement: emergency number first (911 in Canada/US, 999 UK, 112 EU), lawyer second,
   explanation third. The skill never talks someone through an unfolding encounter live.
2. **Pin the jurisdiction.** Country → state/province → municipal bylaws if relevant. Rules
   are stated per jurisdiction with sources; borderless answers are refused politely.
3. **Fetch the rules.** Official sources: the statute (search/seizure, detention duties),
   the service's public policy (body cameras, stops), rights cards from civil-liberties
   bodies. Quote/paraphrase with citations and as-of dates.
4. **Plain-language layer.** Each rule becomes: what it means on the pavement, what you may do,
   what you must do, what officers must do. Procedural steps (request ID, ask for counsel,
   document) sourced, not improvised.
5. **Tickets and notices.** Decode the document type, deadlines computed in `terminal` from
   printed dates (labelled arithmetic), and the official options (pay/contest/appear) as the
   issuing authority prints them — no strategy advice.
6. **Close with routing.** Live case → lawyer/`legal-brief`. Misconduct → the oversight body
   named by the fetched sources. General learning → suggested official reading.

## Pitfalls

- No jurisdiction, no rule: "in most places" is where wrong answers breed.
- Rights information ≠ advice for tonight's encounter; the distinction is stated every time.
- Never coach evasion, destruction of evidence, or non-compliance with lawful orders.
- Policies differ by detachment/service; the fetched service's own policy outranks national
  summaries.

## Verification

- Every rule cites a fetched official source with jurisdiction and date, deadlines show their
  arithmetic, and the not-advice/emergency framing is present.
