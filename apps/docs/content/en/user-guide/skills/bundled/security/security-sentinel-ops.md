---
title: "Sentinel Ops — Use when events, zones, rules or incidents need triage"
sidebar_label: "Sentinel Ops"
description: "Use when events, zones, rules or incidents need triage"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Sentinel Ops

Use when events, zones, rules or incidents need triage.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/sentinel-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `sentinel`, `events`, `zones`, `rules`, `incidents`, `automation` |
| Related skills | [`meshtastic-ops`](../../bundled/security/security-meshtastic-ops.md), [`reticulum-ops`](../../bundled/security/security-reticulum-ops.md), [`home-security`](../../bundled/security/security-home-security.md), [`office-security`](../../optional/security/security-office-security.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Sentinel Ops

Sentinel is the general event spine: anything can report what happened (cameras, plate/face/object
recognisers, trackers, radios, sensors, a webhook, a person), and rules turn matching events into
incidents and queued notifications. It is not tied to LoRa or any one source — radios are just
another source and notification channel.

## When to Use

- An app or person needs to record something that happened (`sentinel_emit`) or ask what happened.
- You need zones (circle, polygon or plain tag) and a point-in-zone lookup.
- A recurring condition should open an incident and/or queue a notification for a transport.
- Someone asks for a timeline, incident review or cleanup of old events.

Install Akita Labs’ event store with `eva plugins install eva-sentinel`. The shorter catalog name `sentinel` belongs to a separate community app. Check the plugin README before upgrading an early Akita installation.

## Tools (`eva sentinel …`)

- `sentinel_emit` — record an event: `source`, `kind`, `summary`, `severity` (debug/info/notice/
  warning/critical), optional `zone`, `details` object, `at`, `dedupe_key`. Returns `id`,
  `rules_fired`, `incident_ids`, `notification_ids`; duplicate `dedupe_key` within the window
  returns the first event with `deduplicated: true`.
- `sentinel_events` — filter by `source`, `kind` (glob allowed), `zone`, `severity`/`min_severity`,
  `text`, `since`/`until`, `limit`, `order`.
- `sentinel_zones` — `action`: `list`, `get`, `add`, `remove`, `match` (circle needs `lat`, `lon`,
  `radius_m`; polygon needs `points` as `[lat, lon]` pairs; `tag` needs no shape).
- `sentinel_rules` — `action`: `list`, `get`, `add`, `remove`, `enable`, `disable`. `match` keys:
  `sources`, `kinds`, `zones`, `severities`, `min_severity`, `text_any`, `details`.
  `actions`: `incident` (`title`, `severity`, `tags`, `notes`) and/or `notify` (list of
  `channel`, `to`/`recipient`, `subject`, `body`). Templates use `{source}`, `{kind}`,
  `{severity}`, `{zone}`, `{summary}`, `{at}` and detail keys. `cooldown_seconds` stops floods.
- `sentinel_incidents` — `list`, `get` (with linked event timeline), `open`, `update` (status
  open/acknowledged/resolved, note, tags), `resolve`.
- `sentinel_notifications` — `list` (filter `channel`, `status`) or `ack` (one id or all queued).
- `sentinel_status` — counts, zones, rules, retention and DB path.

CLI: `eva sentinel status | emit | events | zones | rules | incidents | notifications | prune`.

## Workflow

1. Define the zone (`sentinel_zones action=add`), then the rule (`sentinel_rules action=add`).
2. Sources call `sentinel_emit`; check `rules_fired` and `incident_ids` in the receipt.
3. A transport app (Meshtastic, Reticulum, Eva Inbox or a custom channel) reads queued
   notifications and acknowledges them after delivery.
4. Operators review incidents, add notes, and resolve with a reason.
5. `eva sentinel prune` removes expired unlinked events and acked notifications; incident-linked
   events are kept.

## Rules Cheat Sheet

```json
{
  "name": "Gate plate after hours",
  "match": {"sources": ["plate-reader"], "kinds": ["plate.*"], "zones": ["north-gate"]},
  "actions": {
    "incident": {"title": "Plate {plate} at {zone}", "severity": "warning", "tags": "gate"},
    "notify": [{"channel": "meshtastic", "to": "^all", "subject": "Gate",
                "body": "{plate} seen in {zone} at {at}"}]
  },
  "cooldown_seconds": 60
}
```

## Modes and Patterns

- **Perimeter**: zones + rules on motion/person/vehicle kinds; `min_severity: warning`.
- **Allowlist / watchlist**: match `details` keys (e.g. `{"list": "watch"}`) from the source app.
- **Quiet hours**: emit with a source-level schedule; Sentinels rules stay deterministic.
- **Incident timeline**: link events to an incident via a rule, then append operator notes while
  investigating and resolve with the outcome.
- **Fan-out**: one rule queues several notifications (inbox + meshtastic + reticulum) — each
  transport handles its own channel.

## Guardrails

- Sentinel never sends anything itself; notifications are queued for a transport.
- Don't put secrets (keys, tokens, full personal data) in summaries or details; details are
  stored and may be shown in reports.
- Use neutral placeholders in examples; keep host-specific ids in local config, not skills.
- Pruning is deliberate: run `eva sentinel prune --json` to see what would be removed first.

## Verify

- `eva sentinel status` — counts and rule health.
- `eva sentinel events --limit 5` — recent activity.
- `eva sentinel incidents --status open` — open work.
