---
title: "Reticulum Ops — Use when sending LXMF or Reticulum messages and identities"
sidebar_label: "Reticulum Ops"
description: "Use when sending LXMF or Reticulum messages and identities"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Reticulum Ops

Use when sending LXMF or Reticulum messages and identities.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/reticulum-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `reticulum`, `rns`, `lxmf`, `radio`, `messaging` |
| Related skills | [`sentinel-ops`](../../bundled/security/security-sentinel-ops.md), [`meshtastic-ops`](../../bundled/security/security-meshtastic-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Reticulum Ops

Reticulum (RNS/LXMF) is the store-and-forward, off-grid messaging layer. The app works in a local
simulator by default (`transport: sim`); with the optional `rns` + `lxmf` Python packages and
`transport: rns` it creates/loads a local identity and exchanges LXMF messages over the interfaces
you configure. Every message and known identity is kept in one local SQLite store.

## When to Use

- Send an LXMF message to a destination hash or a known identity display name.
- Check messages, add/remove peers, or announce the local identity.
- Diagnose whether Reticulum is installed/configured or still in simulator mode.

## Tools (`eva reticulum …`)

- `rns_send` — `destination` (hex hash or known identity display name), `body` (≤4000 chars),
  `title`, `kind` (text/alert/status/cmd/swarm), `priority`. Returns the stored message with
  status sent/failed.
- `rns_messages` — filter by `direction`, `kind`, `status`, `since`, `since_id`, `limit`.
- `rns_identities` — `action`: `list`, `add` (`identity` hash, `name`, `trusted`), `remove`.
- `rns_announce` — register the local identity (name `identity_name`, default `eva`) and
  announce it when `transport: rns`.
- `rns_status` — transport, availability, local identity hash/name, message counts, DB path.

CLI: `eva reticulum status | announce | send | messages | identities | sim inject | listen`.

## Transports (settings under `plugins.entries.reticulum.settings`)

- `transport: sim` (default) — local store only. Feed inbound with
  `eva reticulum sim inject --from <hash> --body "text" --title "t"`.
- `transport: rns` — optional `rns` + `lxmf` packages: creates `identity` in plugin data,
  registers an LXMF delivery identity, sends opportunistic LXMF, receives while
  `eva reticulum listen --seconds 30` runs (or a scheduled listener).
- `rns_config_dir` selects a Reticulum configdir; empty uses the library default.
- Destinations must be hex hashes (16–64 hex chars) or added identity names; unknown names are
  rejected rather than guessed.

## Practices

- Never send secrets or personal data over unencrypted or open channels; prefer trusted
  destinations and short, specific messages.
- Keep an identity backup (the `identity` file in plugin data) — losing it changes your address.
- Announce sparingly; announces flood the mesh if looped.
- Report failures honestly: `status: failed` carries the error, and sim transport never pretends
  a message reached a network.

## Verify

- `eva reticulum status` — transport/library state, local hash, counts.
- `eva reticulum identities --json` — known peers.
- `eva reticulum messages --limit 5` — recent in/out traffic.
