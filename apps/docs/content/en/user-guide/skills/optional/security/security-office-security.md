---
title: "Office Security — Use when handling office access, visitors, or incidents"
sidebar_label: "Office Security"
description: "Use when handling office access, visitors, or incidents"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Office Security

Use when handling office access, visitors, or incidents.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/security/office-security` |
| Path | `optional-skills/security/office-security` |
| Version | `1.1.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `security`, `office`, `access-control`, `incident-response` |
| Related skills | [`home-security`](../../bundled/security/security-home-security.md), [`host-administration`](../../bundled/devops/devops-host-administration.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Office Security Skill

The `office-security` plugin is a local record and decision layer for physical office security:
badge-swipe decisions, door alarms, visitor and escort handling, muster roll-call, site modes,
escalation plans, incidents with evidence chain of custody, and Markdown reports. It supports a
security operator or office manager; it does not replace emergency services, a guard force, or
legal counsel. **The plugin never dials emergency services — a human places every call.**

## When to Use

- A badge swipe is questioned (denied, wrong door, expired, lost, anti-passback) or a door needs a remote lock/unlock.
- A visitor arrives, overstays, needs an escort, or the visitor log must be checked.
- The site is closing, arming after hours, switching modes (lockdown, shelter, secure), or a closing check fails.
- A door alarm fires (forced, held open, tamper) and needs triage and escalation.
- A panic alarm, emergency, or evacuation requires the call tree, dial-plan number, dispatcher script, or muster.
- An incident must be recorded, evidence secured, or an incident/audit report produced.

## Prerequisites

- The `office-security` plugin is installed and enabled, and a site configuration has been imported with `office_import` (CLI: `eva officesec import site.yaml`). The config supplies site timezone, doors and access rules, schedules, badges, keyholders with phones, muster points and the dial plan.
- Operator authority: only import configs, change modes/statuses, lock doors or send device commands when the site operator asked. Lockdown can trap people; confirm before using it.
- Use `terminal` for the `eva officesec …` CLI. Tool calls use the `office_*` tools in the `officesec` toolset.
- Badge holders, visitors, phone numbers and reports are personal data. Keep them out of untrusted channels.

## Verify a test installation

Record the device driver and whether a voice gateway is configured before reporting readiness. A simulated state change proves only the local workflow. A webhook acknowledgment proves receipt. Separately verify any physical result through an authorized operator.

For an offline drill, use a disposable profile, fictional site data and a local test receiver with no forwarding or dialing capability. Keep live contacts, credentials and controllers out of the fixture. Use a test door controller ping to check the device request. A plan alone must send no voice request. Test confirmation only inside that isolated fixture. An invalid confirmation must send nothing. One valid confirmation should produce one receipt, and a repeated confirmation must produce no second request.

Report the driver, receipt count and remaining unverified steps. Never infer a connected call, a responder on the way or a hardware change from a successful test.

## How to Run

Start every task from the live state: `office_site` (CLI: `eva officesec status`). It shows the active mode, unlocked and alarmed doors, sensor faults, badge counts, who is on site, visitor counts, active alarms and open incidents.

Use the tool or CLI that matches the job:

| Need | Tool | CLI |
| --- | --- | --- |
| Import / re-import config | `office_import` | `eva officesec import PATH` |
| Site dashboard | `office_site` | `eva officesec status` |
| Swipe decision | `office_badge_swipe` | `eva officesec swipe BADGE DOOR [--direction in\|out\|auto]` |
| Door states, schedule sweep | `office_doors` | `eva officesec doors [--door ID] [--schedule-check] [--apply]` |
| Who is on site, badge roster | `office_presence` | `eva officesec presence` · `badges` · `badge-status BADGE STATUS` · `badge-add HOLDER` |
| Visitors (add, NDA, check-in/out) | `office_visitors` | `eva officesec visitors [list\|add\|check-in\|check-out\|nda\|overdue\|get] [VISITOR] …` |
| Muster roll-call | `office_muster` | `eva officesec muster [start\|mark\|status\|close] [PERSON] [--point P]` |
| Mode / closing checklist | `office_mode` | `eva officesec mode [MODE]` · `checklist [--lights-off]` |
| Door sensor events | `office_door_event` | — |
| Panic button | `office_panic` | `eva officesec panic [--kind K] [--location L] [--lockdown]` |
| Escalation plan only | `office_escalate_plan` | `eva officesec escalate [--kind K] [--incident ID]` |
| Record human-confirmed call | `office_confirm_authority_call` | `eva officesec confirm-call TOKEN --confirmed-by NAME` |
| Door command | `office_device_command` | — |
| Event journal | `office_events` | `eva officesec events [--kind K] [--door D] [--since T] [--limit N]` |
| Incident + evidence + custody | `office_incident` | `eva officesec incident ACTION …` · `evidence-add` · `custody` |
| Markdown report | `office_report` | `eva officesec report [--incident ID] [--since T] [--until T]` |

**Swipe denial reasons** (read them literally, in this order): `unknown_badge`, `lost`, `suspended`, `revoked`, `expired`, `mode_restricted`, `no_clearance`, `not_in_schedule`, `escort_required`, `anti_passback_violation`. `no_clearance` means the badge's group is not allowed at that door **or** its clearance is below the door's minimum.

**Modes**: `normal` (doors follow their rules), `lockdown` (all doors locked; only badges in the mode's `allow_groups` may pass), `shelter` (exterior doors locked, interior doors follow their rules), `secure` (all doors locked), `after_hours` (each door uses its `after_hours_groups` and ignores schedules).

## Procedure

1. **Read the dashboard first.** `office_site` → confirm the mode, unlocked/alarmed doors, active alarms, open incidents and visitor counts before acting. Check freshness: every tool accepts an explicit `now`; events and state are stored in UTC, schedules in the site timezone.
2. **Badge access.** Evaluate with `office_badge_swipe` (direction `auto` flips from the badge's last direction at that door). An allowed swipe logs `access_allowed`, updates presence, and unlocks the door for `unlock_seconds`. On denial, explain the reason and route to security; do not re-swipe repeatedly to force a pass. Lost/suspended/revoked: `office_presence` `action: badge_status` with a note (mark `lost` the moment it is reported). Expired: refer to the badge admin. `escort_required`: record an escort at reception first. `anti_passback_violation`: treat as tailgating/passback and report it. `not_in_schedule`: follow the after-hours procedure; change mode only with authority. Use `action: badge_get` to see static door eligibility.
3. **Visitors and escorts.** Add with `office_visitors` `action: add` (name, host, escort, company, purpose, expiry; `nda: true` or a later `action: nda` records the signed NDA). Check in only after the NDA is recorded — `check_in` issues a temporary badge (`VIS-…`), adds the visitor to presence, and warns `no_escort_assigned` when no escort is named. Check out at the end of the visit (`check_out` revokes the badge and removes presence). Review `overdue` regularly and at closing. Visitors are not allowed through a door unless the door's rule allows the `visitors` group and any `escort_required` condition is met. Never lend staff badges.
4. **After hours and closing.** Get visitors out, confirm sensors online, switch `office_mode` `action: set` to `after_hours` (this sends lock commands and arms the after-hours mode). Run `office_mode` `action: closing_check`; pass `lights_off: true` only after visually verifying the lights are off. Fix every item in `failed` and re-run until `passed: true`. For scheduled doors, `office_doors` with `schedule_check: true` reports `would_unlock` / `would_lock`; add `apply: true` only when authorised (for example a scheduled sweep). `lock` and `after_hours` overrides hold doors locked, so a sweep cannot open them.
5. **Forced, held-open and tamper events.** Treat as a possible intrusion until disproven: check `office_doors` (active alarms, door state) and `office_events` around the time, ask a person on site or camera to verify, and escalate with `office_escalate_plan` if needed. A `forced` event on a door unlocked within its window is a normal opening (`normal_opening: true`); after the window it alarms. `closed` clears the door's alarms. Repeated alarms inside a rule's cooldown return `alarm_raised: false` with `suppressed_rules` — that is de-duplication, not evidence the door is fine. Open an incident for anything suspicious.
6. **Panic and emergency response.** Life safety first: a human calls the emergency number (the plugin never dials). `office_panic` (kind, location, note, optional `lockdown: true` only if safe and authorised) logs a critical alarm, optionally switches to lockdown, and returns the dial-plan number, the ordered keyholder call tree with timers, a dispatcher script and a single-use confirm token. Read the script, call keyholders in the listed order, and only after a human has confirmed/taken responsibility for the call run `office_confirm_authority_call` with the token and `confirmed_by`. Confirming before anyone has called is false record-keeping. If the token expired or was used, build a fresh plan.
7. **Muster / roll-call.** Collect people at a configured muster point and run `office_muster` `action: start` (`point` id or name). Start snapshots everyone currently on site from presence: employees, contractors and checked-in visitors. Mark people as they arrive with `action: mark` (badge id, visitor id or exact name); unknown names are recorded as extras, an ambiguous name needs an id. `status` lists the missing by category; report missing people to responders immediately; `close` finalises. Presence is from badge and visitor records only — it can miss tailgating and people without badges, so pair it with a physical sweep.
8. **Incidents, evidence and reports.** Open an incident promptly with `office_incident` `action: open` (kind, title, severity, location, description, reported_by). Keep the timeline factual: times, people, what was seen, not conclusions. Add evidence with `action: evidence` (description, optional file `path` hashed with SHA-256 and sized, collected_by, location); every handoff goes in with `action: custody` (custodian, who handed it over, note). Do not edit or move originals. Close with a resolution and `closed_by`; evidence may still be added after closing. Generate a Markdown incident report or an audit report with `office_report`; share it keeping the chain-of-custody section intact.
9. **Keyholder hygiene.** The call tree is ordered by priority and every keyholder needs a phone number. Review it quarterly and after role changes; update the config and re-import. Keep phone numbers out of untrusted channels and public reports (the audit report does not print them). Confirmation tokens are single-use, single-purpose and expire (default 600 s); never share them outside the response.
10. **Audits.** Run `office_report` (audit, `since`/`until`) for a period: review denials by reason, door events, alarms raised vs still active, mode changes, visitor activity, incidents and closing checks. Reconcile active alarms and unresolved incidents; check the badge roster for expired, suspended and lost badges and for stale `allow_groups`; check overdue visitors; verify the closing checklist was run and passed. Log follow-up items as incidents or timeline notes.

## Pitfalls

- Never state that the plugin called emergency services. Plans and tokens only prepare a human call; `office_confirm_authority_call` records a person's confirmation and, only if a voice gateway is configured, asks it to place the call.
- Do not confirm an authority call to "test" the flow: the confirmation is consumed and logged as a real human-confirmed dial.
- The plugin's check order decides the denial reason: status (`lost`/`suspended`/`revoked`) and expiry are checked before mode and rule checks. Re-checking with another badge does not fix a rule mismatch.
- Mode changes do not unlock doors unless the mode override says `unlock`; locking modes send lock commands, so confirm the site is safe before a lockdown.
- `closing_check` fails when `lights_off` is unknown — attest it only after looking. `after_hours_armed` requires `after_hours`, `secure` or `lockdown`.
- A visitor who swipes out at a door leaves presence but still shows as on site until `check_out`; check them out at reception.
- Re-importing config replaces config badges but keeps runtime status overrides and runtime/visitor badges; it never clears events, incidents or visitors.
- Schedules end-exclusive; a window ending before it starts crosses midnight; holidays close the whole local day; without a timezone everything is UTC.
- Windows/ACL details vary: the plugin is advisory, and the door hardware driver decides whether a command is actually honoured — check `unlock.issued` / `commands[].ok` and the door state, not just the tool call result.
- Incident reports are records of logged activity, not legal advice. Do not paste visitor or badge personal data into channels outside your organisation's policy.

## Privacy and Legal Cautions

Badge holder names, visitor records, presence logs, phone numbers and incident files are personal information. Keep the SQLite database and reports on trusted storage, restrict who can call the plugin, and apply your retention policy. Follow local privacy, employment, video-surveillance and evidence-handling law; consult counsel or a data protection officer before sharing reports outside the response or using them in employment decisions. The plugin is a record-keeping aid — it does not authorise surveillance, searches or detentions.

## Verification

- After import: `office_site` reports `configured: true`, the right site/timezone/counts, and `office_events` shows `config_imported`.
- After a swipe: the returned `allowed`/`reason`, `event_seq`, `unlock.issued` and `door_state` agree with `office_doors` and `office_events --kind access_allowed|access_denied`.
- After a mode change: `overrides` match the mode's door map, every `commands[].ok` is true, and the closing check passes only when armed, locked, clear of visitors, sensors online and lights attested.
- After an escalation: exactly one `authority_call_confirmed` event for the token, `plugin_dialed: false`, and the voice gateway (if configured) reported in the result.
- After evidence: the report's SHA-256 matches `sha256sum` of the original file, and the custody chain lists every transfer.
- After a muster: `complete: true` only when every expected person is marked; the missing list by category matches the responders' account.
