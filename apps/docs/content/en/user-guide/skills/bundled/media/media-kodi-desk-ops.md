---
title: "Kodi Desk Ops — Control local Kodi media centers via JSON-RPC safely"
sidebar_label: "Kodi Desk Ops"
description: "Control local Kodi media centers via JSON-RPC safely"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Kodi Desk Ops

Control local Kodi media centers via JSON-RPC safely.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/kodi-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `kodi`, `media-center`, `json-rpc`, `remote`, `local-network`, `media` |
| Related skills | [`roku-remote-ops`](../../bundled/media/media-roku-remote-ops.md), [`local-iot-ops`](../../bundled/research/research-local-iot-ops.md), [`iptv-guide-ops`](../../bundled/media/media-iptv-guide-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Kodi Desk Ops

Local-network control of Kodi media centers through the `kodi-desk` plugin
(JSON-RPC 2.0 over Kodi's HTTP web server, default `http://host:8080/jsonrpc`).
Tools address Kodi boxes only by `device_id` from a configured registry; hosts must
be private/local IPv4 addresses or `.local`/`.localhost` names. No cloud account,
no API key, no telemetry. Python standard library only; no hooks, polling or
automatic actions.

## When to Use

- Check which Kodi boxes are configured, or whether they are reachable:
  `kodi_status`, `kodi_devices` (with `probe=true` for `JSONRPC.Ping`).
- See what is playing, the current item details, volume and mute state:
  `kodi_now_playing`.
- Pause/resume/stop, skip next/previous, change volume or mute:
  `kodi_control` (**state-changing**).
- Find something in the library: `kodi_search` (movies, TV episodes, songs, albums).
- Start a movie/episode/song/album by library id or by title:
  `kodi_play` (**state-changing**).
- Diagnose an unreachable Kodi, a refused password (HTTP 401/403), or a web server
  that is not enabled (HTTP 404 / connection refused).

Not for: PVR/live TV, playlists, navigation keys (`Input.*`), subtitles, seeking,
add-ons, system power (`Application.Quit`), file browsing, discovery/scanning,
HTTPS, WebSocket/TCP JSON-RPC (port 9090), or anything not already in the `devices`
registry. If a Kodi is missing from `kodi_status`, ask the user to add it to the
registry — never guess hosts or try arbitrary IPs.

## Tools (toolset `kodi-desk`, CLI `eva kodi …`)

CLI: `eva kodi status|devices|now-playing|control|search|play` (all accept `--json`;
errors print `✗ …` and exit 1). The CLI root `kodi` was checked statically against
Eva's built-in commands and plugin CLI roots; no conflict.

- `kodi_status` — no arguments, no network. Device count/ids/names, timeout, default
  port 8080 and `/jsonrpc` path, invalid-entry count, guard policy and Kodi notes.
  Never includes hosts or credentials.
- `kodi_devices` — `probe` (bool, default false). Lists `{device_id, name, host,
  port, url, has_credentials}` per registry entry; `probe=true` sends
  `JSONRPC.Ping` to each Kodi. Each probe result is `{device_id, name, reachable:
  true, pong: "pong"}` or `{device_id, name, reachable: false, error}`; one failing
  device does not fail the list.
- `kodi_now_playing` — `device_id`. Returns `{ok, device_id, name, volume, muted,
  kodi_name, kodi_version, active, player_count, players: [{playerid, type, item:
  {title, showtitle, artist, album, duration, thumbnail, file}}], skipped}`.
  `Application.GetProperties` supplies volume/muted/name/version; active players
  come from `Player.GetActivePlayers`, each item from `Player.GetItem`. Malformed
  player entries are counted in `skipped`.
- `kodi_control` — `device_id`, `action` from `play`, `pause`, `toggle`, `stop`,
  `next`, `previous`, `volume_up`, `volume_down`, `mute`, `set_volume`; `volume`
  (int 0-100) is required for `set_volume` and rejected for other actions.
  **State-changing.** Mapping:
  - `play` / `pause` / `toggle` → `Player.PlayPause {playerid, play: true|false|"toggle"}`
  - `stop` → `Player.Stop {playerid}`
  - `next` / `previous` → `Player.GoTo {playerid, to: "next"|"previous"}` (Kodi's
    JSON-RPC API has no `Player.GoNext`/`Player.GoPrevious`)
  - `volume_up` / `volume_down` → read `Application.GetProperties` volume, then
    `Application.SetVolume {volume: clamp(volume ± 5, 0, 100)}`
  - `mute` → `Application.SetMute {mute: "toggle"}`
  - `set_volume` → `Application.SetVolume {volume: N}`
  Playback actions need an active player; the plugin prefers the `video` player,
  then `audio`, then `picture`, else the first entry. No active player →
  `no_player` ToolError. Result: `{ok, device_id, action, requested, sent,
  state_changing, result, playing?, state, warning?}`; `state` is the now-playing
  summary re-read after the change (if the re-read fails: `state: null` + `warning`,
  the action still succeeded).
- `kodi_search` — `device_id`, `query`, `library` (`all` default, `movies`,
  `tvshows`, `music`), `limit` (default 10, max 25; larger values clamp to 25).
  Read-only. Uses library filters:
  - `movies` → `VideoLibrary.GetMovies` filter `{field: "title", operator:
    "contains", value: query}` → rows `media: "movie"`, `kodi_id: movieid`.
  - `tvshows` → `VideoLibrary.GetEpisodes` OR filter over `tvshow` and `title`
    contains → rows `media: "episode"`, `kodi_id: episodeid` (so they are directly
    playable).
  - `music` → `AudioLibrary.GetSongs` (OR `title`/`artist`/`album`) and
    `AudioLibrary.GetAlbums` (OR `album`/`artist`) → rows `media: "song"` /
    `"album"`; `artist` is joined into a string.
  - `all` → all four queries merged round-robin (movie, episode, song, album) and
    trimmed to `limit`.
  Normalized rows: `{media, title, year?, artist?, album?, rating?, kodi_id}` plus
  `showtitle?`, `season?`, `episode?` for episodes. Result: `{ok, device_id, query,
  library, limit, count, total, results, skipped}`.
- `kodi_play` — `device_id`, `media_type` (`movie`, `episode`, `song`, `album`), and
  either `item_id` (the `kodi_id` from `kodi_search`) or `query`, not both.
  **State-changing.** Sends `Player.Open {item: {movieid|episodeid|songid|albumid:
  id}}`. With `query`, the plugin searches the matching library, keeps rows of the
  requested `media_type`, picks the exact case-insensitive title match else the
  single match; several matches → `ambiguous` ToolError listing candidates; none →
  `not_found`. Result: `{ok, device_id, media_type, item_id, sent, state_changing,
  result: "OK", query?, title?}`. `Player.Open` must answer `"OK"`.

CLI examples: `eva kodi now-playing living-room --json`,
`eva kodi control living-room set_volume --volume 30`,
`eva kodi search living-room "Dune" --library movies --limit 5 --json`,
`eva kodi play living-room movie --item-id 12`, or
`eva kodi play living-room movie --query "Dune"`.

## Settings and Registry Example

`plugins.entries.kodi-desk.settings`:

- `devices` (JSON array, default `[]`) — the only allowlist. Example with neutral
  RFC1918 addresses:

```json
[
  {"id": "living-room", "name": "Living Room Kodi", "host": "192.168.1.70", "port": 8080, "username": "", "password": ""},
  {"id": "bedroom", "name": "Bedroom Kodi", "host": "192.168.1.71", "port": 8080}
]
```

- `id` required: letters/digits/`_`/`.`/`-`, starts with a letter or digit, max 64.
  Tools accept only this id.
- `host` required: private/local IPv4 (`10/8`, `172.16/12`, `192.168/16`, `127/8`,
  `169.254/16`) or `localhost` / `*.localhost` / `*.local`. Public IPs, IPv6,
  arbitrary hostnames and URL-shaped hosts are rejected at parse time.
- `port` optional (default `8080`). `name` optional (defaults to id).
- `username`, `password` optional HTTP Basic credentials for Kodi's web server
  (`Require authentication`). Sent only in the `Authorization: Basic …` header and
  never echoed in results, errors or CLI output; `kodi_devices` only reports
  `has_credentials`.
- `request_timeout_seconds` (default `10`, clamped 1–30).
- Invalid entries are skipped and shown in `kodi_status` `config_errors`; a
  malformed `devices` value makes device tools return a `config` ToolError while
  `kodi_status` still works.

## Kodi Web Server Enablement

Kodi's web server is **disabled by default**:

1. In Kodi open **Settings → Services → Control**.
2. Turn **Allow remote control via HTTP** **ON**.
3. Leave **Port** at `8080` (or put your custom port in the registry).
4. Optional: turn **Require authentication** **ON**, set **Username** / **Password**,
   and copy the same values into the registry entry. Kodi's HTTP interface uses HTTP
   Basic Access Authentication; the plugin sends a pre-emptive Basic header.
5. JSON-RPC is at `POST http://<host>:8080/jsonrpc` (`Content-Type:
   application/json`). A quick manual check from the user's own terminal:

```
curl -s -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"JSONRPC.Ping"}' \
  http://192.168.1.70:8080/jsonrpc
# -> {"jsonrpc":"2.0","id":1,"result":"pong"}   (add -u user:pass when auth is on)
```

`Allow remote control from applications on other systems` (JSON-RPC TCP/WebSocket on
port 9090) is not needed for HTTP JSON-RPC and is not used by this plugin.

## LAN-Only Safety

- **Registry-only, private-network guard.** Tools accept only device ids; hosts come
  only from `devices` and must be private/local. Redirects are refused, responses
  capped at 512 KiB, timeout 1–30 s, proxy environment variables bypassed (direct
  LAN connection). If a host is rejected in `config_errors`, report it — do not work
  around the guard.
- **Plain HTTP, no TLS.** Kodi's web server is HTTP only; credentials (if any) cross
  the LAN in Basic auth (base64, not encryption). Keep Kodi on a trusted network and
  **never port-forward the Kodi web server port to the internet** (Kodi's own
  settings page warns about this).
- **Explicit state changes only.** No hooks, polling, schedules or automatic
  actions. Only call `kodi_control` or `kodi_play` when the user actually asked for
  a change; reads (`kodi_status`, `kodi_devices`, `kodi_now_playing`, `kodi_search`)
  are safe.
- **Confirm disruptive actions first.** `stop`, `next`/`previous`, volume/mute
  changes and `kodi_play` (starts playback over whatever is on screen) affect what
  people are watching or hearing. Restate the device (`name`/`device_id`) and the
  action, and confirm. Never send bursts of commands "to see what happens".
- **Errors are honest.** Failed actions return a ToolError with `{reason}`:
  `unsafe_host`, `config`, `unknown_device`, `invalid_args`, `invalid_action`,
  `no_player`, `timeout`, `unreachable`, `redirect`, `auth`, `not_found`, `http`,
  `unsupported`, `invalid_params`, `kodi_error`, `protocol`, `ambiguous`, `error`.
  An `"OK"` from `kodi_play` means Kodi accepted `Player.Open`; verify with
  `kodi_now_playing`. If a call fails or is blocked, report it instead of claiming
  the Kodi changed.
- **HTTP 404 / connection refused** usually means the Kodi web server is not enabled
  (or the port/host is wrong). **HTTP 401/403** means the Basic credentials do not
  match `Settings → Services → Control`.
- **No physical Kodi verified in development.** Methods, filters and shapes come
  from public Kodi JSON-RPC docs (v13.5/Omega wiki + upstream schema) plus offline
  tests. If a Kodi version returns an unexpected shape (`protocol` error), report
  the device id and Kodi version instead of retrying blindly.

## Verify

- `eva kodi status --json` — configured count/ids/names, timeout, policy and Kodi
  notes (no hosts or credentials).
- `eva kodi devices --json` — registry rows; add `--probe` to send `JSONRPC.Ping`
  per Kodi (unreachable devices show `probe.reachable: false` + `error`).
- `eva kodi now-playing living-room --json` — volume/muted and active players with
  title/showtitle/artist/album/duration; idle Kodi shows `active: false`.
- `eva kodi control living-room set_volume --volume 30 --json` — state-changing;
  confirm `ok`, `requested.volume` and the re-read `state`.
- `eva kodi search living-room "Dune" --library movies --json` — pick a result's
  `kodi_id` and `media`.
- `eva kodi play living-room movie --item-id 12 --json` — state-changing; confirm
  `result: "OK"`, then `eva kodi now-playing living-room --json` to verify the item.
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/kodi-desk/tests -q`.
