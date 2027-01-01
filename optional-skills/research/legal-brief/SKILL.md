---
name: legal-brief
description: "Prepare legal research briefs, not legal advice."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Legal, Research, Briefing, Contracts, Compliance]
    category: research
    related_skills: [deep-read, fact-check, document-to-action-items]
---

# Legal Brief Skill

Prepare the research a lawyer would want before answering: the facts as stated, the questions
they raise, what statutes, cases and official guidance actually say (fetched and cited), and a
reading list — clearly framed as preparation, never advice. Every legal proposition carries
its source and jurisdiction; anything jurisdiction-specific is flagged as such rather than
generalised. Deadlines are computed from stated dates and labelled arithmetic.

## When to Use

- "Research X contract clause / my rights in <jurisdiction>."
- Preparing a brief to take to a lawyer or paralegal.
- Summarising an official guidance page or a judgment.

## Prerequisites

- `web_search` / `web_extract` for official sources (statute text, court sites, regulator
  guidance); `deep-read` for long documents.
- `grounded-citations` and `fact-check` for claim discipline.

## How to Run

Facts → questions → sources → brief. The brief opens with its limits: information only, not
legal advice, jurisdiction stated.

## Quick Reference

| Block | Content |
|---|---|
| Facts | as user stated, dated, unknowns named |
| Questions | testable legal questions, numbered |
| Sources | statute/guidance/case, fetched and cited |
| Next step | human professional, with the brief attached |

## Procedure

1. **Frame the limits.** First line of the brief: jurisdiction, date, "research preparation,
   not legal advice". No exceptions, no softening.
2. **Facts as stated.** Parties, dates, documents, what happened — labelled "as provided".
   Gaps are listed as questions, never filled by assumption. Personal identifiers stay out of
   any shared copy.
3. **Questions, numbered.** Each is answerable by a source ("does <statute> require X in
   <place>?"). Vague worries become specific questions or are parked as such.
4. **Primary sources first.** Statute/regulation text and official guidance via `web_extract`;
   case law summaries from court sources; commentary last and labelled commentary. Every
   proposition cited with its source and checked date.
5. **Deadline arithmetic.** Limitation/filing/response dates computed in `terminal` from stated
   trigger dates, shown as arithmetic ("trigger + N days = <date>"), with the counting rule
   cited or flagged unknown.
6. **Deliver the brief.** Facts, questions, sourced findings, open gaps, and a suggested
   question list for the lawyer. One page-ish; long sources are summarised with links, not
   pasted.

## Pitfalls

- Never state a conclusion about the user's case ("you would win", "this is enforceable"):
  findings describe what sources say, full stop.
- Jurisdiction laundering (applying US rules to a Canadian question, Ontario to BC) is the
  cardinal sin; every source carries its jurisdiction tag.
- AI summaries of statutes miss amendments: fetched text with as-of date, or it is flagged.
- Urgent matters (court dates, police contact, safety) get routed to a human professional
  immediately, brief second.

## Verification

- Every legal claim cites a fetched primary source with jurisdiction and date, deadlines show
  their arithmetic, and the not-advice framing opens the document.
