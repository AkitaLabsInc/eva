---
title: "Soul Check — Verify the sealed soul archive still restores cleanly"
sidebar_label: "Soul Check"
description: "Verify the sealed soul archive still restores cleanly"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Soul Check

Verify the sealed soul archive still restores cleanly.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/soul-check` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Soul`, `Backup`, `Restore`, `Integrity`, `Eva` |
| Related skills | [`host-administration`](../../bundled/devops/devops-host-administration.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Soul Check Skill

Prove that Eva's sealed soul archive is still good: locate the newest
`eva-<hostname>-<date>-soul.tar.gz`, verify it, and restore it into a scratch location (on
FreeBSD, inside a throwaway jail) without ever touching the live profile. A passed check means
"if this machine died tonight, the restore path works" — with the evidence to say so.

## When to Use

- Weekly or after any large config/memory change.
- Before an upgrade or a migration ("is my soul actually backed up?").
- After a restore, to confirm the new location is itself exportable.

## Prerequisites

- `terminal` for the soul commands below.
- The archive directory (default from the soul export configuration) readable; the passphrase
  only via its configured key file or stdin — never typed into chat or logs.
- On FreeBSD, the `jailbox` plugin for the scratch-jail variant (see `jailed-build`).

## How to Run

Verify, restore to scratch, compare, report. The live profile is read-only throughout; the
scratch copy is deleted after the comparison.

## Quick Reference

| Step | Command shape |
|---|---|
| Find newest | `eva soul list` (or the archive directory listing) |
| Verify | `eva soul verify <file>` |
| Scratch restore | `eva setup --import <file>` into a scratch home |
| Cleanup | remove the scratch home; confirm live profile untouched |

## Procedure

1. **Locate.** List the archives and take the newest by timestamp. Report its name, size and
   age. If there is no archive, say so plainly and stop — a missing soul backup is the finding.
2. **Verify.** Run the soul verify command on that file. A checksum or format failure is an
   exception: report the exact error, do not attempt a restore "to see".
3. **Restore to scratch.** Restore into a fresh scratch directory (on FreeBSD: a jailbox
   sandbox with the archive mounted read-only). Never restore over the live home.
4. **Compare.** In the scratch copy, confirm the essentials came back: `config.yaml` parses,
   `memories/` and `skills/` counts are non-zero and plausible, and the profile identity
   matches. Report counts, not contents.
5. **Clean up.** Delete the scratch copy (and destroy the jail). Confirm the live profile's
   mtimes are unchanged.
6. **Report.** One line: archive name, size, age, verify result, restore comparison, cleanup
   done. Any failure is named with its stage — locate, verify, restore, compare.

## Pitfalls

- Never restore into the live profile, even "just to check". Scratch or jail, always.
- Never print a passphrase, key or sealed contents in the report.
- A successful unzip is not a successful restore; the comparison step is the proof.
- If disk space is tight, restore only the metadata/manifest check and say the full restore
  was skipped for space — do not delete the archive to make room.

## Verification

- Verify exit code 0, scratch restore succeeds, comparison counts match the live profile, and
  the scratch copy is gone afterwards.
