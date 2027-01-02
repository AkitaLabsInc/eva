---
name: skill-finder-ops
description: "Use when a skill library is too big for the prompt."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [skills, bm25, retrieval, prompt, routing]
    category: devops
    related_skills: [eva]
---

# Skill Finder Ops

Skill Finder ranks the profile's installed skills against the user's message with BM25 over each
SKILL.md (name, description, category, bounded body) and adds a short hint block to the turn
(`turn.before_start` → `AddContext`), so the agent can call `skill_view` on the right skill
instead of carrying every description in the prompt.

## Tools

- `skill_find {query, limit=5, include_disabled=false}` → ranked hits
  (`name, category, description, enabled, score, path`).
- `skill_finder_status` → skills indexed, enabled count, settings, index stats.

## CLI

```bash
eva skill-finder find QUERY [--limit N] [--json]
eva skill-finder status [--json]
```

## Settings (`plugins.entries.skill-finder.settings`)

| key | default | meaning |
|---|---|---|
| `hint_count` | 3 | hints added per turn (0 disables the hook) |
| `body_chars` | 1200 | SKILL.md body chars indexed per skill |
| `min_score` | 0.0 | drop hits under this BM25 score |

## Caveats

- Lexical BM25 only — synonyms/paraphrase may miss. Hints are suggestions: the agent still calls
  `skill_view`.
- `/` slash commands, subagents and blank turns are skipped; hints go on the user message via
  AddContext, not the system prompt.
- The index is in-memory per process and revalidated from skill metadata + file mtime/size.
