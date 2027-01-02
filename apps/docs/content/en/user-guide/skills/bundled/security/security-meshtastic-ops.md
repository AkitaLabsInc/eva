---
title: "Meshtastic Ops — Use when sending or receiving Meshtastic radio messages"
sidebar_label: "Meshtastic Ops"
description: "Use when sending or receiving Meshtastic radio messages"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Meshtastic Ops

Use when sending or receiving Meshtastic radio messages.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/meshtastic-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `meshtastic`, `lora`, `radio`, `messages`, `swarm` |
| Related skills | [`sentinel-ops`](../../bundled/security/security-sentinel-ops.md), [`reticulum-ops`](../../bundled/security/security-reticulum-ops.md), [`swarm-ops`](../../bundled/autonomous-ai-agents/autonomous-ai-agents-swarm-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Meshtastic Ops

Meshtastic is a general message/control layer for Eva: it works in a local simulator by default
(`transport: sim`), and can talk to a real radio through the optional `meshtastic` Python package
over serial or TCP. LoRa is one transport here, not the point; messages, nodes, channels and
swarm envelopes all live in one local SQLite store.

## When to Use

- Send a message, alert, command or status to a node, channel or `^all` broadcast.
- Read recent inbound/outbound traffic and nodes heard.
- Exchange swarm envelopes (task, ack, status, alert, pos, telemetry, cmd, file).
- Configure the transport or troubleshoot why nothing leaves.

## Tools (`eva meshtastic …`)

- `mesh_send` — `to` (node id, known long/short name, or `^all`), `text`, optional `channel`,
  `kind` (text/alert/status/cmd/telemetry/position), `priority` (emergency/high/normal/low),
  `want_ack`, `payload`. Stored queued → sent → delivered (or failed).
- `mesh_messages` — filter by `direction`, `kind`, `status`, `channel`, `since`, `since_id`, `limit`.
- `mesh_nodes` — nodes heard with names, hw_model, role, SNR, battery, lat/lon.
- `mesh_channels` — configured channel names and default.
- `mesh_swarm` — `action`: `send` (`to`, `type`, `payload`, `ttl`, `priority`), `ack` (`to`,
  `about` envelope uid, `status`), `inbox`/`outbox` (filters `type`, `status`, `since`),
  `status` (counts by direction/type).
- `mesh_status` — transport, availability, counts, queue, DB path.

CLI: `eva meshtastic status | send | messages | nodes | channels | swarm | sim inject | listen`.

## Transports (settings under `plugins.entries.meshtastic.settings`)

- `transport: sim` (default) — nothing leaves the host. Use
  `eva meshtastic sim inject --from "!a1b2" --text "Ping" --long-name "Field One" --lat 43.1 --lon -79.1`
  to feed inbound packets and test rules/bridges offline.
- `transport: serial` + `serial_port` — real radio via `SerialInterface` (requires `meshtastic`).
- `transport: tcp` + `tcp_host` / `tcp_port` (default 4403) — `TCPInterface` to meshtasticd.
- Incoming with a real radio: `eva meshtastic listen --seconds 30` stores packets heard during the
  window; schedule it or run it during diagnostics. Default channel and `node_name` are settings.

## Swarm Envelopes

Compact JSON carried in the message body: `{id, type, from, to, ttl, t, data}` with types
`msg, task, ack, status, alert, pos, telemetry, cmd, file`. Use `mesh_swarm action=send` to build
and send one; incoming bodies that parse as envelopes are auto-detected and appear in `inbox`.
Ack with `action=ack about=<uid> status=ok|done|fail`. Keep payloads small: LoRa airtime is shared.

## Guardrails and Etiquette

- Never put secrets, keys or personal data in messages; LoRa broadcasts are public over the air.
- Prefer `priority: normal`; reserve `emergency`/`high` for real events. Avoid loops: dedupe by
  uid is built in, but don't auto-reply to auto-replies.
- Simulator by default: an unattached radio cannot send; failures are stored as `status: failed`
  with the error attached — report them plainly rather than claiming delivery.
- Confirm before changing channel/PSK settings; keep a copy of the old config.

## Verify

- `eva meshtastic status` — transport available? counts sane?
- `eva meshtastic messages --limit 5` — recent traffic.
- `eva meshtastic nodes` — peers heard.
