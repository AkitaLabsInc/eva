---
title: "Mavlink Ops — Use when controlling PX4, ArduPilot or ArduRover vehicles"
sidebar_label: "Mavlink Ops"
description: "Use when controlling PX4, ArduPilot or ArduRover vehicles"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Mavlink Ops

Use when controlling PX4, ArduPilot or ArduRover vehicles.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/mavlink-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `mavlink`, `px4`, `ardupilot`, `ardurover`, `drone`, `rover` |
| Related skills | [`uav-vision-ops`](../../bundled/security/security-uav-vision-ops.md), [`camera-gateway-ops`](../../bundled/security/security-camera-gateway-ops.md), [`sentinel-ops`](../../bundled/security/security-sentinel-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# MAVLink Ops

Control for PX4, ArduPilot (ArduCopter) and ArduRover-style vehicles through one app. The
default `transport: sim` is a local simulated vehicle (SQLite state + command log) that enforces
every safety gate without hardware. `transport: pymavlink` connects to a real autopilot over
UDP/serial when the optional `pymavlink` package is installed (guarded; PX4 real mode mapping
is intentionally limited).

## When to Use

- Read vehicle state/limits (`mavlink_status`) or command history (`mavlink_commands`).
- Arm/disarm, change mode, take off, fly to a coordinate, land (copter).
- Drive a rover forward/back/left/right with speed and duration.
- Before any real-vehicle action, check transport, battery and geofence.

## Tools (`eva mavlink …`)

- `mavlink_status` — transport, connection, vehicle/autopilot, state (armed, mode, lat/lon/alt,
  heading, battery, home) and limits.
- `mavlink_arm` — `arm` (true/false), **`confirm: true` required to arm**. Blocked below
  `battery_failsafe_pct`.
- `mavlink_set_mode` — copter: `GUIDED`, `LOITER`, `RTL`, `AUTO`, `LAND`, `POSHOLD`,
  `ALT_HOLD`; rover: `MANUAL`, `HOLD`, `AUTO`, `GUIDED`, `RTL`, `STEERING`.
- `mavlink_takeoff` — `altitude_m`, `confirm: true`; copter only, must be armed; capped by
  `max_altitude_m`.
- `mavlink_goto` — `lat`, `lon`, `alt_m`; needs armed + `GUIDED`; geofence radius and altitude
  cap enforced; rover alt must be 0.
- `mavlink_drive` — rover only, armed, mode `MANUAL`/`STEERING`/`GUIDED`; `direction`,
  `speed` 0-1 (5 m/s at 1.0), `duration_s` 0.1-60; geofence checked after movement.
- `mavlink_rtl` — RTL mode, returns simulator to home (rover disarms).
- `mavlink_land` — copter only, `confirm: true`, lands and disarms.
- `mavlink_commands` — recent command log with args/results/timestamps.

CLI: `eva mavlink status | arm [--disarm] --confirm | mode MODE | takeoff ALT --confirm |
goto LAT LON [--alt M] | drive DIR --speed F --duration S | rtl | land --confirm | commands`.

## Settings (`plugins.entries.mavlink.settings`)

`transport` (`sim`/`pymavlink`), `connection` (`udp:127.0.0.1:14550` or serial),
`vehicle` (`copter`/`rover`), `autopilot` (`ardupilot`/`px4`), `home_lat`, `home_lon`,
`max_altitude_m`, `geofence_radius_m`, `battery_failsafe_pct`.

## Safety Rules

- Never arm or take off without the operator's explicit go-ahead; the `confirm` flag is a
  deliberate gate, not a formality.
- Always check `mavlink_status` first: transport, armed, mode, battery, geofence, home.
- Real hardware: verify `pymavlink` is installed, the connection string is right, and a
  human is watching; field-test props-off on the bench before trusting commands.
- One command at a time; report the resulting state honestly. Do not retry failed commands
  blindly.
- Keep home coordinates and limits in local config; don't hardcode real locations in skills
  or shared notes.

## Verify

- `eva mavlink status` — transport and state.
- `eva mavlink commands --limit 5` — recent actions.
- Sim smoke: arm → mode GUIDED → takeoff 20 → goto → rtl/land.
