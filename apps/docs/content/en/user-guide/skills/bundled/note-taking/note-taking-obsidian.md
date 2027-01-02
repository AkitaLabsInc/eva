---
title: "Obsidian — Read, search, create, and edit notes in the Obsidian vault"
sidebar_label: "Obsidian"
description: "Read, search, create, and edit notes in the Obsidian vault"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Obsidian

Read, search, create, and edit notes in the Obsidian vault.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/note-taking/obsidian` |
| Version | `1.1.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Obsidian`, `Notes`, `Markdown`, `Vault` |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Obsidian Vault

_Adapted from Teknium (teknium1) (MIT); Eva edition supports FreeBSD, NetBSD and Adamantium-based hosts._

Use this skill for filesystem-first Obsidian vault work: reading notes, listing notes, searching note files, creating notes, appending content, and adding wikilinks.

## Vault path

Use a known or resolved vault path before calling file tools.

The documented vault-path convention is the `OBSIDIAN_VAULT_PATH` environment variable, for example from `$EVA_HOME/.env`. If it is unset, use `~/Documents/Obsidian Vault`.

File tools do not expand shell variables. Do not pass paths containing `$OBSIDIAN_VAULT_PATH` to `read_file`, `write_file`, `patch`, or `search_files`; resolve the vault path first and pass a concrete absolute path. Vault paths may contain spaces, which is another reason to prefer file tools over shell commands.

If the vault path is unknown, `terminal` is acceptable for resolving `OBSIDIAN_VAULT_PATH` or checking whether the fallback path exists. Once the path is known, switch back to file tools.

## Procedure

1. Locate candidates with `search_files` using the resolved vault path and `target="files"`. Limit the search to Markdown. Exclude vault settings and trash. If two notes share a basename, use the relative path or ask which one the user meant.
2. For a topic search, search titles, aliases and body text. When Memory Atlas is enabled for this vault, use `terminal` with `eva atlas node "Project Aurora" --json` to find existing links and backlinks. Read the original note with `read_file` before treating the index as current.
3. For a new note, check that the destination is unused and match its neighboring notes' frontmatter. Use `write_file` only for the new path. For an append or edit, use `patch` with a unique heading and surrounding text. Keep block IDs, embeds, aliases and newline style. Re-read after a conflict instead of overwriting a simultaneous edit.
4. Verify the target section and any referencing note. A link to `[[Project Aurora#Timing|the new date]]` needs both the intended file and a Timing heading. When a refresh is requested, run `eva atlas ingest --root "<resolved vault>" --no-archive` and recheck the backlink. Report whether the on-disk file and the index were both refreshed.

## Wikilinks

Obsidian links notes with `[[Note Name]]` syntax. When creating notes, use these to link related content.
