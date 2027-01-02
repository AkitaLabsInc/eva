---
title: "Local Iot Ops — Control local Tasmota, Shelly and WLED devices safely"
sidebar_label: "Local Iot Ops"
description: "Control local Tasmota, Shelly and WLED devices safely"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Local Iot Ops

Control local Tasmota, Shelly and WLED devices safely.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/local-iot-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `iot`, `smart-home`, `tasmota`, `shelly`, `wled`, `local-network`, `automation`, `research` |
| Related skills | [`home-security`](../../bundled/security/security-home-security.md), [`unifi-network`](../../bundled/devops/devops-unifi-network.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Local IoT Ops

Direct LAN control of Tasmota, Shelly and WLED devices through the `local-iot` plugin.
Tools address devices only by `device_id` from a configured registry; hosts must be
private/local IPv4 addresses or `.local`/`.localhost` names. No cloud, no keys, no
telemetry. Matter/Zigbee/Hue/Tuya stay with the existing Home Assistant and MQTT
plugins.

## When to Use

- Turn a registered lamp, relay or LED strip on/off: "turn off the desk lamp".
- Set brightness on a Tasmota dimmer, Shelly dimmer or WLED strip.
- Set a WLED strip's colour (and optionally an effect id).
- Check what is currently on, or whether configured devices are reachable
  (`iot_state`, `iot_devices` with `probe=true`).
- Verify the registry and private-network policy before attempting control
  (`iot_status`).

Not for: device discovery, pairing, firmware updates, cloud devices, scenes/presets,
sensors, or anything not already in the `devices` registry. If a device is missing
from `iot_status`, ask the user to add it to the registry — never guess hosts or try
arbitrary IPs.

## Tools (`eva iot …`)

Toolset: `local-iot`. CLI: `eva iot status|devices|state|power|brightness|color`
(all accept `--json`; errors print `✗ …` and exit 1).

- `iot_status` — device count/ids/kinds/names, settings (`request_timeout_seconds`,
  `use_https`, `dry_run`), invalid-entry count and safety policy. No hosts or
  credentials. No network.
- `iot_devices` — `probe` (bool, default false). Lists registry entries:
  `{device_id, kind, name, host, port, scheme, has_credentials}`. With `probe=true`
  each device also gets `state` (normalized, or `reachable: false` with `error`);
  one failing device does not fail the list.
- `iot_state` — `device_id`. Returns normalized state:
  `{device_id, kind, name, reachable, power, brightness?, color?, effect?,
  raw_summary?, error?}`. `power` is `true`/`false`; `brightness` 0-100; `color`
  `[r,g,b]`; `effect` `{id, name}` (WLED only). Unreachable devices return
  `reachable: false` with `error` (not a ToolError). Unknown id → ToolError.
- `iot_power` — `device_id`, `on` (bool). **State-changing.** Tasmota `Power On/Off`,
  Shelly `Switch.Set`/`Light.Set`, WLED `POST /json/state`.
- `iot_brightness` — `device_id`, `brightness` 0-100. **State-changing.** Tasmota
  `Dimmer`, Shelly `Light.Set` (dimmable Light outputs only), WLED `bri`
  (mapped 0-255). Relay-only devices return an `unsupported` ToolError.
- `iot_color` — `device_id`, `rgb` `[r,g,b]` (0-255 each), optional `effect` (0-255,
  WLED fx id). **State-changing.** WLED only: sets segment 0 primary colour
  (`seg[0].col`) and, if given, effect id. Non-WLED devices → `unsupported`
  ToolError. WLED keeps an active effect; pass `effect: 0` for solid colour.

Control results: `{ok, dry_run, device_id, kind, action, requested, state, warning?}`.
The state is re-read after the change; if that re-read fails the result keeps
`ok: true` with `state: null` and a `warning`. `dry_run` enabled → `{ok, dry_run:
true, sent: false, ..., note}` and nothing is sent.

## Settings and Registry Example

`plugins.entries.local-iot.settings`:

- `devices` (JSON array, default `[]`) — the only allowlist. Example with neutral
  RFC1918 addresses:

```json
[
  {"id": "desk-lamp", "kind": "tasmota", "host": "192.168.1.50", "port": 80,
   "name": "Desk Lamp", "username": "", "password": ""},
  {"id": "den-relay", "kind": "shelly", "host": "192.168.1.70",
   "name": "Den Relay", "username": "", "password": ""},
  {"id": "desk-strip", "kind": "wled", "host": "192.168.1.60",
   "name": "Desk Strip"}
]
```

- `id` required: letters/digits/`_`/`.`/`-`, starts alphanumeric, max 64. Tools
  accept only this id.
- `kind` required: `tasmota`, `shelly` or `wled`.
- `host` required: private/local IPv4 (`10/8`, `172.16/12`, `192.168/16`, `127/8`,
  `169.254/16`) or `localhost` / `*.localhost` / `*.local`. Public IPs, IPv6,
  arbitrary hostnames and URL-shaped hosts are rejected at parse time.
- `port` optional (default 80; 443 with `use_https`).
- `name` optional (defaults to id). `username`/`password` optional; never echoed
  (only `has_credentials` is shown).
- `request_timeout_seconds` (default 5, 1-30), `use_https` (default false, TLS
  verification stays on), `dry_run` (default false).

## Supported Kinds and Limitations

- **Tasmota** — `Status 0` full state (fallback `State` → `Power` → `Dimmer`),
  `Power On/Off`, `Dimmer 0-100`. Normalizes `POWER`/`POWERn`, `Dimmer`, `Color`
  (`r,g,b`, hex, or `HSBColor` fallback), energy/Wi-Fi/firmware summary. No colour
  setting, no effect. A same-host `Referer` header is sent because Tasmota v15.5.0+
  enforces it (`SetOption128`); prefer the device IP or its own hostname in the
  registry. `Status 10` is sensor data per Tasmota docs, not power state.
- **Shelly** — Gen2+ RPC: `Shelly.GetStatus` (+ `Shelly.GetDeviceInfo`),
  `Switch.Set`, `Light.Set` (`on`, `brightness` 0-100; no colour parameter in the
  API). Picks the lowest-id `light` component if present, else lowest-id `switch`;
  only that output is controlled. Gen1 fallback (only on HTTP 404 from
  `/rpc/Shelly.GetStatus`): `/status`, `/relay/0?turn=`, `/light/0?turn=` and
  `/light/0?brightness=`. RGBW components and relay brightness are unsupported.
  Optional HTTP Basic/Digest auth from registry credentials.
- **WLED** — `GET /json` (state + info + effect names; falls back to `/json/state`
  on 404), `POST /json/state` with `on`, `bri` 0-255, `seg[0].col`,
  `seg[0].fx`. Colour/effect apply to segment 0. Brightness 0-100 maps to
  `bri = round(pct*255/100)`. WLED's JSON API has no auth — trusted LAN only.
- **Elsewhere** — Matter, Zigbee, Hue, Tuya: use the Home Assistant or MQTT plugins.
  No discovery, scenes, sensors or multi-channel control here.

## Safety

- **Explicit state changes only.** No hooks, polling, schedules or automatic
  actions. Only call `iot_power`, `iot_brightness` or `iot_color` when the user
  actually asked for a change; reads are safe.
- **Confirm physical actions first.** Before switching heaters, doors, locks,
  garage doors, appliances or anything that could affect people, pets or property,
  confirm with the user and restate which device (`name`/`device_id`) and action
  you are about to take. When unsure, set `dry_run: true` (or use the setting) to
  preview `{action, requested}` without sending.
- **Private-network-only guard.** Registry-only ids, private/local hosts only, no
  override, redirects refused, 256 KiB response cap, 1-30 s timeout. If a host is
  rejected in `config_errors`, report it — do not work around it.
- **Never ask for or print credentials.** Passwords stay in plugin settings; results,
  errors and CLI output never contain URLs, query strings or passwords. Don't put
  credentials in chat.
- **Errors are honest.** State-changing tools return a ToolError with
  `{reason: ...}` on failure (`unreachable`, `timeout`, `auth`, `unsupported`,
  `protocol`, `device_error`, …). If a control call fails or the state re-read
  warns, report it rather than claiming the device changed. Actual state comes from
  the returned `state`.
- **No physical hardware verified in development** — endpoints were checked against
  public Tasmota/Shelly/WLED docs and offline tests. If a device returns an
  unexpected shape (`protocol` error), report the device id and firmware instead of
  retrying blindly.

## Verify

- `eva iot status --json` — configured count/ids/kinds, timeout, dry_run and policy
  (no hosts/credentials).
- `eva iot devices --json` — registry rows; add `--probe` to read state per device.
- `eva iot state desk-lamp --json` — normalized state for one id.
- `eva iot power desk-lamp on --json` — state-changing; check `state.power` in the
  reply (use `dry_run: true` in settings to preview).
- `eva iot brightness desk-strip 40 --json` / `eva iot color desk-strip 255 0 128 --effect 0 --json`.
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/local-iot/tests -q`.
