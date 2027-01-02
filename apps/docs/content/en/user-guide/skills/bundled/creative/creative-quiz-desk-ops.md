---
title: "Quiz Desk Ops — Open Trivia DB quiz questions, categories and counts"
sidebar_label: "Quiz Desk Ops"
description: "Open Trivia DB quiz questions, categories and counts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Quiz Desk Ops

Open Trivia DB quiz questions, categories and counts.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/creative/quiz-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `quiz`, `trivia`, `opentdb`, `learning`, `games` |
| Related skills | [`brainstormer`](../../bundled/creative/creative-brainstormer.md), [`tutor-us`](../../optional/research/research-tutor-us.md), [`tutor-ca`](../../optional/research/research-tutor-ca.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Quiz Desk Ops

Trivia lookups through the `quiz-desk` plugin (toolset `quiz-desk`):
`quiz_questions`, `quiz_categories`, `quiz_count` and `quiz_status`. CLI:
`eva quiz status|categories|count|questions`.

## When to Use

- Building a trivia round, quiz night, icebreaker or game show set.
- Fetching multiple-choice or true/false questions by category and difficulty.
- Looking up Open Trivia DB category ids or how many questions a category holds.
- Checking the plugin's limits, rate limit and licence notes before planning a
  larger quiz.
- Not for fact-checked reference answers: Open Trivia DB is user-contributed
  trivia and may contain errors. Use web search or an authoritative source when
  accuracy matters.

## Quick Reference

| Need | Tool | Arguments |
|---|---|---|
| Source/limits/licence notes | `quiz_status` | none (no network call) |
| Category ids | `quiz_categories` | none |
| Question counts | `quiz_count` | `category_id` (required, int) |
| Questions | `quiz_questions` | `amount` 1–10, `category_id`?, `difficulty`?, `type`? |

`quiz_questions` defaults: `amount` from the `default_amount` setting (5);
`difficulty` omitted = any; `type` = `multiple` (`boolean` also available);
`category_id` omitted = any category. The tool returns `{ok, provider, questions,
count, note}` where each question is `{question, correct_answer,
incorrect_answers, all_answers, category, difficulty, type}`. Text is already
HTML-decoded and `all_answers` is a shuffled permutation of correct + incorrect
answers.

CLI: `eva quiz status [--json]`, `eva quiz categories [--json]`,
`eva quiz count --category-id ID [--json]`,
`eva quiz questions [--amount N] [--category-id ID] [--difficulty easy|medium|hard] [--type multiple|boolean] [--json]`.

## Procedure

1. **Check status once.** `quiz_status` is free (no HTTP) and reports limits,
   encoding, rate-limit and licence notes. The public API rate limit is about one
   request every 5 seconds per IP; `quiz-desk` makes one request per tool call and
   does not cache.
2. **Pick a category (optional).** Call `quiz_categories` to get `{id, name}` rows
   (24 categories, ids 9–32, as of 2027-01-02). If the user names a category, match
   it against the returned names and use its `id`. Skip this call if the user is
   happy with any category — it costs a rate-limit slot.
3. **Optionally check pool size.** `quiz_count` on a category returns
   `{total, easy, medium, hard}`; if the requested amount or difficulty looks thin
   (for example easy count &lt; amount), lower `amount`, change difficulty or drop the
   category so the API does not answer `response_code` 1.
4. **Fetch questions.** Call `quiz_questions` with `amount` (1–10), optional
   `category_id`, `difficulty` (`easy`/`medium`/`hard`) and `type` (`multiple`
   default, or `boolean`). Do not call it repeatedly in quick succession: every
   call is one request against the 5-second/IP limit.
5. **Use the shuffled options.** Present `all_answers` in order so the correct
   answer is not always first; keep `correct_answer` for grading. For a quiz game,
   read the question and options, wait for the answer, then reveal. For a study or
   review sheet, give the options and answer separately.
6. **Handle errors honestly.** `response_code` 1 → `no_results` (not enough
   questions for that query: reduce amount / broaden filters). Code 2 →
   `invalid_parameter`. Code 5 or HTTP 429 → `rate_limited`: wait about 5 seconds
   before retrying. Unknown category ids in `quiz_count` return an empty body and
   surface as `invalid_response` ("the category id may not exist"). Never invent
   questions when the tool fails.

## Sourcing and Attribution

- **Source**: Open Trivia Database, &lt;https://opentdb.com>. Endpoints used:
  `api.php` (questions), `api_category.php` (categories),
  `api_count.php?category=` (counts). Docs: &lt;https://opentdb.com/api_config.php>.
- **Licence**: Open Trivia DB's API page (checked 2027-01-02) states: *"All data
  provided by the API is available under the Creative Commons
  Attribution-ShareAlike 4.0 International License."* That is CC BY-SA 4.0.
- **Attribution**: when sharing questions outside the conversation, credit Open
  Trivia DB (link to &lt;https://opentdb.com>) and note that questions are
  user-contributed under CC BY-SA 4.0. Share-alike applies to redistributed
  question text.
- **Accuracy**: questions are user-contributed and may contain errors, outdated
  facts or ambiguous wording. Treat answers as trivia, not verified fact; flag
  uncertainty or verify disputed answers against an authoritative source. Never
  present an Open Trivia DB answer as a safety, medical, legal or financial fact.

## Rate Limits and Errors

- Open Trivia DB documents **one request every 5 seconds per IP**; rapid calls get
  HTTP 429 or `response_code` 5. `quiz-desk` does one request per tool call, has no
  automatic retry and no cache. If you hit `rate_limited`, wait ~5 seconds, then
  retry once; don't loop.
- `response_code` mapping: 1 `no_results`, 2 `invalid_parameter`, 3
  `token_not_found`, 4 `token_empty`, 5 `rate_limited`. `quiz-desk` never sends a
  session token, so codes 3–4 should not occur; if they do, retry without a token.
- `amount` is validated locally: 1–`max_amount` (default max 10). `difficulty` and
  `type` are validated as `easy|medium|hard` and `multiple|boolean`; `category_id`
  must be a positive integer.
- The plugin uses the API's default HTML-entity responses and decodes them with
  `html.unescape`; you do not need to decode `&#039;` or `&quot;` yourself.

## Pitfalls

- **Don't burn rate-limit slots.** Calling `quiz_status`, `quiz_categories`,
  `quiz_count` and several `quiz_questions` calls back-to-back will hit the
  5-second limit (HTTP 429). `quiz_status` is local, but every other tool call is
  one live request.
- **Category names are fuzzy.** `quiz_questions` takes `category_id`, not a name;
  look the id up with `quiz_categories` first.
- **Default type is multiple.** Unlike the raw API (which may return boolean
  questions when `type` is omitted), `quiz_questions` explicitly requests
  `type=multiple` unless you ask for `boolean`.
- **Small pools.** Some category/difficulty/type combinations have few questions;
  `response_code` 1 means the query is too narrow, not that the service is down.
- **No dedupe across calls.** Without session tokens, separate calls can repeat
  questions; pick distinct categories/amounts or dedupe by question text if
  variety matters.
- **Trivia is not fact.** Especially for history, science and current-affairs
  questions, sanity-check surprising claims before repeating them as fact.

## Verification

- `eva quiz status --json` → `ok: true`, `limits.default_amount: 5`,
  `limits.max_amount: 10`, `limits.public_api_max_amount: 50`, rate-limit text
  mentioning "5 seconds", and licence text containing "CC BY-SA 4.0".
- `eva quiz categories --json` → `count` and `categories` list of `{id, name}`
  sorted by id (24 categories, ids 9–32, verified 2027-01-02).
- `eva quiz count --category-id 9 --json` → `total`/`easy`/`medium`/`hard` counts
  (live check 2027-01-02: 469 / 215 / 177 / 77).
- `eva quiz questions --amount 2 --category-id 9 --difficulty easy --json` →
  `count: 2`, HTML entities decoded, each `all_answers` a permutation of
  `correct_answer` + `incorrect_answers`.
- Live endpoints checked 2027-01-02: `api_category.php` (200, 24 categories),
  `api_count.php?category=9` (200), `api.php` default HTML entities and
  `encode=url3986` (200). Rapid calls returned HTTP 429.
- Offline tests:

  ```bash
  cd /srv/eva-agent
  timeout 300 uv run --with pytest --no-project python -m pytest \
    /srv/eva-market/plugins/quiz-desk/tests -q
  ```
