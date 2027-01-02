---
title: "Cups Ops — Use when printing to paper printers via CUPS queues"
sidebar_label: "Cups Ops"
description: "Use when printing to paper printers via CUPS queues"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Cups Ops

Use when printing to paper printers via CUPS queues.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/cups-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, freebsd, netbsd, adamantium |
| Tags | `cups`, `printing`, `paper-printers`, `queues`, `lpstat`, `hardware` |
| Related skills | [`host-administration`](../../bundled/devops/devops-host-administration.md), [`eva`](../../bundled/autonomous-ai-agents/autonomous-ai-agents-eva.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# CUPS Ops Skill

Paper printing through CUPS with the `cups-printers` plugin: toolset `cups`
(`cups_*` tools) and `eva cups …`. Start read-only (`cups_status`,
`cups_list`, `cups_jobs`, `cups_info`); every mutating call needs explicit
user confirmation of the exact printer/file/job involved.

## Paper printers vs 3D printers — pick the right surface first

- **Paper/label printers via CUPS** → `eva cups …` / toolset `cups`
  (`cups_status`, `cups_print`, `cups_jobs`, …). Local CUPS client tools,
  queues, paper sizes (`media=`), duplex (`sides=`).
- **3D printers via OctoPrint/Moonraker** → `eva printers …` / toolset
  `printers` (`printer_start`, `printer_gcode`, …; skill `printers`).
  Filament, hotends and G-code live there.

If the request mentions a queue, paper, duplex, a stuck print job or
`lpstat`, it is CUPS. If it mentions a nozzle, bed temperature or a
`.gcode` file, it is the 3D plugin. Never cross the two.

## When to Use

- Print a document/PDF/label to a CUPS queue, or check what is queued.
- A job is stuck, printing garbage, or the printer is paused/disabled.
- Check a queue's paper/duplex defaults before printing (`cups_info`).
- Enable/disable a queue or change the system default printer.

## Prerequisites

- CUPS client tools on `PATH`: `lpstat`, `lp`, `cancel`, `cupsenable`,
  `cupsdisable`, `lpoptions`, `lpq`. NetBSD: pkgsrc `cups-base`
  (`/usr/pkg/bin`, config `/usr/pkg/etc/cups`, rc.d `cupsd`). Beware the
  base-system `/usr/bin/lp`/`/usr/bin/lpq` (LPD, not CUPS) — `/usr/pkg/bin`
  must win `PATH`, which `cups_status`'s binary report helps you verify.
- A queue must already exist (created via the CUPS web UI, `lpadmin`, or a
  `driverless`/`ipptool` discovery command run by the operator). This
  plugin manages queues; it does not discover or create them.
- USB printers need the device visible to the host running CUPS first
  (NetBSD `usblp(4)`/`ulpt(4)`, or USB passthrough into the CUPS host/VM).

## How to Run

1. **Triage the queue state first:** `cups_status` (scheduler reachable?
   default printer? binaries present?), then `cups_list` (enabled?
   idle/printing/disabled?) and `cups_jobs` (what is queued, whose, how big).
2. **Check defaults before printing:** `cups_info <printer>` shows the
   model, the `media` paper default and the `sides` default, plus the
   available choices. Print with the queue's real paper name
   (e.g. `media=iso_a4_210x297mm`), not a guessed one.
3. **Print only on confirmation:** before `cups_print`, tell the user the
   file, printer, copies and options and get an explicit yes — printing
   consumes paper/toner and cannot be un-printed. Then call with
   `confirm=true` (`eva cups print FILE --confirm`). The file must be
   under the profile home, plugin data dir or workspace; copies are 1–99;
   options are allowlisted (`media`, `sides`, `fit-to-page`, `number-up`, …).
4. **Verify the result:** the reply carries the CUPS job id; confirm it in
   `cups_jobs` and watch it drain from the queue.

## Queue Triage Workflow

| Symptom | Check | Likely cause / action |
| --- | --- | --- |
| `cups_status` unreachable, `lpstat` missing | binaries report | CUPS not installed — NetBSD: install pkgsrc `cups-base`, ensure `/usr/pkg/bin` precedes `/usr/bin` in `PATH` |
| Scheduler not running | `cups_status` detail | Start `cupsd` (rc.d/systemd) — an operator/host change, not a plugin call |
| Queue `disabled` in `cups_list` | `cups_info` state reasons | Re-enable with `cups_enable` (confirm first); check `printer-state-message` for paper-out/jam first |
| Job queued forever, printer idle | `cups_jobs` + `cups_info` | Queue disabled/paused, or backend/device error — surface the CUPS state, fix the cause, then re-enable; don't just resubmit |
| Wrong paper size / duplex | `cups_info` defaults and choices | Pass explicit `media=`/`sides=` on the print call, or ask before changing the queue default with `lpoptions` |
| Permission error on cancel/enable | verbatim CUPS stderr | CUPS decides — another user's job or an admin-only operation. Report it; do not retry as a loop |

## Stuck-Job Recovery

1. List the queue (`cups_jobs --printer <queue>`) and identify the exact
   job id (`<printer>-<number>`), owner and size.
2. If the job is the problem (garbage output, wrong file, endless spool),
   cancel that one job with `cups_cancel` after confirming with the user.
   Cancelling *all* jobs (`--all`) is a bigger hammer — say so explicitly
   before using it.
3. If the printer itself is wedged (disabled, `Paused`, error state),
   fix the physical cause (paper, cover, network/USB), then
   `cups_enable` it, and only then reprint — resubmitting into a wedged
   queue just grows the backlog.
4. Another user's job you may not cancel: CUPS returns `Forbidden`.
   Surface that verbatim and stop; ask the owner/operator instead of
   escalating privileges.

## Paper and Options Choices

- Read the valid paper names from `cups_info` (`media` choices) — CUPS
  names are printer-specific (`iso_a4_210x297mm`, `na_letter_8.5x11in`,
  or a tray name). Guessed names fall back to printer defaults silently.
- `sides=one-sided` vs `two-sided-long-edge` (book-style flip on the long
  edge) vs `two-sided-short-edge` (flip on the short edge, for landscape).
- `fit-to-page=true` rescales to the paper; leave it off when exact size
  matters (labels, forms). `number-up=2|4` puts multiple pages per sheet.
- Prefer passing options per-job on the print call over changing the
  queue default (`lpoptions -d` only changes the *default printer*;
  changing a queue's saved defaults is an operator `lpoptions -p …
  -o …` change, outside this plugin).

## Confirmation Rules

- **Always confirm before printing** — the user should hear file, printer,
  copies and any non-default options first. Same for `cups_cancel`
  (whose job? one or all?), `cups_enable`/`cups_disable` (affects everyone
  printing to that queue) and `cups_set_default`.
- Read-only calls (`status`, `list`, `info`, `jobs`) need no confirmation.
- The tools enforce this too: without `confirm=true` / `--confirm` they
  refuse before running anything. Never treat that refusal as a bug to
  work around — it is the designed gate.
- Do not print test pages, "just to check the printer works", without an
  explicit instruction naming the printer.

## Pitfalls

- NetBSD base `/usr/bin/lp` is the LPD client, not CUPS: if `lpstat` is
  missing but `lp` exists, CUPS is not installed (or `/usr/bin` is winning
  `PATH`). Trust `cups_status`, not `which lp`.
- `cupsdisable` holds jobs on the queue; it does not delete them. A
  "missing" print after re-enabling is usually the held backlog draining.
- A job id alone (`12`) is ambiguous across queues — always use the full
  `<printer>-<number>` id from `cups_jobs`, or pass the printer with it.
- Unknown paper/option names don't error; the printer quietly uses its
  defaults. Verify with `cups_info` choices instead of assuming.

## Verification

After any mutating call, re-read state: job visible/drained in
`cups_jobs`, queue `enabled`/`idle` in `cups_list`, new default in
`cups_status`. Report the job id and printer from the tool result, and any
CUPS stderr verbatim when something was refused.
