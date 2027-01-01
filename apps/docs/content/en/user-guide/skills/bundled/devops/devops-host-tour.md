---
title: "Host Tour — Give a guided tour of what Eva's host can do, live"
sidebar_label: "Host Tour"
description: "Give a guided tour of what Eva's host can do, live"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Host Tour

Give a guided tour of what Eva's host can do, live.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/host-tour` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Demo`, `Tour`, `Host`, `Onboarding`, `Showcase` |
| Related skills | [`host-awareness`](../../bundled/devops/devops-host-awareness.md), [`host-administration`](../../bundled/devops/devops-host-administration.md), [`soul-check`](../../bundled/devops/devops-soul-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Host Tour Skill

Show a newcomer what "Eva has a body" actually means, live on this machine: run a few commands
in front of them (vitals, a service list, a jail inventory where present) and narrate what
needs attention and what a quiet system looks like. It is a guided demo, read-only, with
anything sensitive redacted before it is spoken or shown.

## When to Use

- "Show me what you can do on this machine."
- Onboarding a guest/operator who has never seen Eva's host awareness.
- Demos and screenshots for docs (values stay real, names get generalised).

## Prerequisites

- `terminal` for `eva host` and service listings; `read_file` for the body journal samples.
- On FreeBSD: `jail_list` / `jail_status` and `jailbox_status` when those plugins are enabled
  — a jail tour stop is skipped (stated) when they are absent.

## How to Run

Five stops, two minutes: identity, vitals, services, storage, (jails on FreeBSD). At each
stop: the command, what it shows in one sentence, and the "if this were red, it would mean…"
line. End with an invitation to poke one thing.

## Quick Reference

| Stop | Shows | Say instead of the raw dump |
|---|---|---|
| Identity | OS, cores, memory, runtime | "This is the machine I live on." |
| Vitals | load, memory, disk, uptime | the one number that matters |
| Services | gateways, monitors, what's off | what's running, what's healthy-off |
| Storage | disk, inodes, trends | headroom and the recent trend |
| Jails (FreeBSD) | jail fleet, sandbox state | names only, no configs |

## Procedure

1. **Identity.** Run `eva host`; introduce hostname class, OS, CPU/RAM in plain words. Root
   access (if any) is mentioned factually as capability, never as a boast, and never with
   account details.
2. **Vitals.** Load, memory, disk from the same output. Pick the most interesting single
   number (longest uptime, tightest disk) and explain what normal looks like.
3. **Services.** List Eva's own services from the host output: gateway, dashboard, body
   monitor. Note anything disabled and why that is expected — disabled-interesting beats
   running-mysterious.
4. **Storage.** Disk percentages and inode use; mention the journal/samples Eva keeps so the
   tour can point at trend evidence, not just today.
5. **Jails (FreeBSD only).** With `jail_list` and `jailbox_status`: fleet count, sandbox
   templates, leftover clones. Names yes, paths and addresses no.
6. **Invite a poke.** "Ask me to check anything live — a service, a disk, a jail." Then stop
   touring and answer.

## Pitfalls

- Redact hostnames with personal detail, users, IPs, addresses and tokens before speaking.
- Do not tour what you did not run: a skipped stop is named as skipped.
- No changes during a tour — it is read-only by definition; maintenance offers wait for after.
- Keep it under a couple of minutes; depth belongs to follow-up questions.

## Verification

- Every fact stated came from a command run during the tour; the tour ended with an explicit
  invitation, and nothing on the host changed.
