---
title: "Home Security — Use when home alarms or sensor alerts need triage"
sidebar_label: "Home Security"
description: "Use when home alarms or sensor alerts need triage"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Home Security

Use when home alarms or sensor alerts need triage.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/home-security` |
| Version | `1.1.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `security`, `home`, `alarm`, `response` |
| Related skills | [`office-security`](../../optional/security/security-office-security.md), [`host-administration`](../../bundled/devops/devops-host-administration.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Home Security Skill

Run a home alarm and safety panel like an operator, not a panic button. This skill covers triage,
arming hygiene, sensor supervision, evidence handling, weekly testing and the human-confirmed
emergency escalation path for the `home-security` plugin (`homesec` toolset, `eva homesec` CLI).
The plugin is a local control plane: it records, detects and plans. It never dials emergency
services itself, never sounds a real siren without a configured device/webhook, and never
substitutes for working smoke/CO alarms or a monitored service.

## When to Use

- A sensor opens/trips, a smoke/CO/water/panic alarm fires, or the panel escalates.
- The user asks to arm, disarm, check status, change modes, schedules or user codes.
- Tamper, offline, low-battery or stale sensor health needs triage.
- An incident needs notes, evidence, a timeline or a Markdown report.
- A call tree, dial number and read-aloud script must be prepared for a human emergency call.
- A weekly drill, false-alarm review or site-config update is due.

## Non-negotiables

1. **Life first.** For smoke, CO, fire, medical or immediate danger: tell a human to call the local
   emergency number now and get people out. Do not spend time configuring the plugin first.
2. **The plugin never dials.** `home_confirm_authority_call` records that a human confirmed the
   call and either marks `ready_to_dial` or asks a configured voice gateway to place it. Never say
   "I called 911", "emergency services are on the way" or "help is coming." Say what was actually
   done: plan generated, confirmation logged, request sent or manual dial needed.
3. **Never guess codes or tokens.** Never ask the user to type a PIN into open chat, and never echo
   a code, duress code, confirm token or bearer secret in a summary/report. Use `home_users` or the
   interactive CLI prompt; codes are hashed and never returned.
4. **Do not silence a live alarm before verifying.** Acknowledge only when a human has verified the
   situation. Disarming clears suppression; a duress code silently opens a duress incident.
5. **No invented facts.** Sensor states, event ids, timestamps and HTTP outcomes come from tool
   results only. If a webhook failed or is unconfigured, say so.
6. **Verify before treating as safe.** A closed door or an `armed` state is not proof there is no
   intruder; an offline sensor is a blind spot, not a clear one.

## Verify a test installation

Record the device driver and whether a voice gateway is configured before reporting readiness. A simulated state change proves only the local workflow. A webhook acknowledgment proves receipt. Separately verify any physical result through an authorized operator.

For an offline drill, use a disposable profile, fictional site data and a local test receiver with no forwarding or dialing capability. Keep live contacts, credentials and controllers out of the fixture. Use a test light or a simulated siren-off command to check the device request. A plan alone must send no voice request. Test confirmation only inside that isolated fixture. An invalid confirmation must send nothing. One valid confirmation should produce one receipt, and a repeated confirmation must produce no second request.

Report the driver, receipt count and remaining unverified steps. Never infer a connected call, a responder on the way or a hardware change from a successful test.

## First 60 seconds: triage playbook

1. `home_status(detail="summary", now=...)` — read `alarm.state`, `alarm.mode`, `alarm_type`,
   trigger sensor/zone, incident id, `remaining_seconds`, open sensors and active incident.
2. Classify with the table below. If life-safety, go straight to the life-safety playbook and tell
   the human to call emergency services while you gather the script.
3. `home_sensors(action="list", active_only=true)` — confirm which sensors are open/tripped and
   whether any are life-safety.
4. `home_events(kinds=[...], incident_id=..., order="asc")` or `home_incident(action="get")` — read
   the timeline before concluding anything. Watch for multiple sensors, tamper, offline or a
   second zone.
5. Decide: verify with the human, escalate, or (only with authority) acknowledge/close.
6. For a real emergency: `home_escalate_plan()` → read the script and dial number to the human →
   only after the human confirms the call happened, `home_confirm_authority_call(confirm_token=...,
   confirmed_by=...)`. Report `ready_to_dial` vs `call_requested` and always `dialled=false`.

### Triage matrix

| Signal | Meaning | Default posture |
| --- | --- | --- |
| `alarm` with `alarm_type=life_safety` (smoke/CO/water/panic/freeze/heat) | 24h life-safety sensor tripped; bypasses arming, top priority, critical. | Treat as real until a human says otherwise. Human calls emergency services for smoke/CO/fire/panic; get everyone out for smoke/fire. Generate plan immediately. |
| `alarm` with `alarm_type=intrusion` | Entry delay expired or zero-delay intrusion sensor while armed. | Ask the human to verify safely. Check timeline for multiple zones/interior motion. Prepare escalation; do not auto-call. |
| `entry_delay_started` / state `entry_pending` | Someone opened a delay zone; code needed before deadline. | Warn the human of seconds remaining. A valid owner/member/code can cancel; a duress code opens a silent incident. |
| `panic` / `alarm_type=panic` | Panic button/command; life-safety priority. | Treat as immediate danger; human calls police. Do not sound assumptions. |
| `duress_disarm` / duress incident | A duress code was entered; panel disarmed silently, critical incident open, no siren by default. | Assume the intruder may be present and watching. Be discreet; do not announce "duress" out loud if the user might be overheard. Check on occupants; human calls police. |
| `sensor_tamper` | Sensor cover/tamper detected. | Suspicious but not necessarily an alarm. Ask for a check; review adjacent sensors/timeline. |
| `sensor_offline` | Sensor missing heartbeats or reported offline. | Blind spot: do not treat the zone as secure. Review battery/tamper, ask for physical check, consider home mode/manual watch. |
| `battery_low` | Sensor battery at 20% or below. | Schedule replacement; not an emergency unless the device fails. |
| `sensor_open` while `idle/disarmed` | Door/window/motion active while disarmed. | Not an alarm. Note it, especially if unexpected; check for forced entry/tamper if odd. |
| `arm_failed` / `arm_blocked` (`zone_open`) | A protected sensor was open at exit expiry or arming attempt. | Tell the user which sensor; close/check it, then re-arm. Do not bypass life-safety or force status. |
| `escalating` | Unacknowledged alarm passed the escalation delay. | Urgent human response. Prepare escalation plan; do not acknowledge on the user's behalf without explicit instruction. |
| `notify_failed` / `device_command` failed | Webhook/device failed. | Alarm state may still be valid, but the remote side did not confirm. Say exactly what failed; check the gateway/device. |

## Arm/disarm hygiene

- **Before arming:** `home_status`; check `open_sensors` and life-safety devices. `home_arm(mode)`
  refuses with `zone_open` if a protected sensor is open. Exit delay follows: a later `home_evaluate`
  or any call at/after `exit_deadline` finishes arming; if a sensor is still open it fails safe to
  `idle`. Tell the user when the exit delay ends.
- **Modes:** `away`/`vacation` arm perimeter + entry + interior (unless modes overridden). `home`
  and `night` bypass interior zones by default; include `"night"` in a motion zone/sensor's
  `modes` only if overnight interior motion is wanted. `vacation` is away's sensor selection with
  its own label for logs/schedules.
- **Disarming:** owner/member codes only; guest codes return `forbidden_role`. Five bad codes in
  five minutes lock the keypad for five minutes; even valid codes are refused until lockout ends.
  If the user is locked out, use `home_users(action="unlock")` only after verifying who is asking,
  or wait. Never try to get around lockout by probing codes.
- **Duress:** If a user mentions a duress/coercion code, treat the situation as dangerous. Disarm
  may be used as configured, but the incident is critical and silent; do not sound sirens or
  announce details unnecessarily. Check on occupants and get human police help.
- **Arming while active:** only from `idle`; an error like "already armed" is information, not a
  prompt to force anything. `resolved` returns to `idle` on the next tick.
- **Vacation readiness:** confirm all sensors online (no blind spots), batteries healthy, call tree
  current, notifiers tested, life-safety zones active, and a trusted keyholder listed. Remember
  schedules only run when `home_schedule_check` is called (e.g. via Eva cron).
- **Schedules:** arm schedules only fire from `idle` and skip on `zone_open`; disarm schedules
  never clear an active alarm (`alarm_active`). Review winter/summer DST and timezone when setting
  `at`. A zero-length window fires only at the exact scheduled second.

## Sensor supervision routine

1. `home_sensors(action="list")`; inspect `online`, `tamper`, `battery`, `stale`,
   `bypassed_for_current_mode`, `life_safety`, `modes`, `last_seen`.
2. Confirm every armed zone has at least one supervised, online sensor. Offline/stale = unknown,
   not secure.
3. For life-safety zones, confirm device type, sensor mode list, delay (should be 0 for smoke/CO/
   water/panic unless deliberately otherwise) and that the zone is `life_safety`.
4. `home_evaluate` after an offline sensor returns: it does not create an intrusion alarm, but it
   will add evidence if an incident is active.
5. Weekly: test one sensor per zone with `home_sensors(action="ingest", ..., status=...)`? **Only on
   a test/staging site or during a announced maintenance window.** Never fabricate a sensor event in
   a live incident. If using the real integration, check the actual event log and note the drill in
   an incident or note. Clear the test before returning to service.

## Evidence and incident handling

- Alarms auto-open incidents; add context with `home_incident(action="update", incident_id=...,
  note=..., evidence=...)`. Use concise factual notes: who reported, what was observed, when,
  whether police/fire were called by a human, and the outcome. Avoid speculation and personal data
  that is not needed.
- Timeline evidence: `home_incident(action="get")` merges tagged events and trigger events. The
  event log is append-only (SQLite triggers reject UPDATE/DELETE); do not attempt to rewrite
  history. Corrections go in new notes/evidence.
- Acknowledgement: only acknowledge when a human has verified the alarm and accepts responsibility.
  `home_incident(action="acknowledge")` stops escalation; it does not close the incident or make
  anyone safe.
- Close/resolve only after a human confirms the situation is handled. Include a resolution such as
  "false alarm — cooking smoke, ventilated; resident confirmed safe" or "police attended; no entry
  gained".
- Reports: `home_report(incident_id=...)` for a specific incident, or `home_report()` for the
  active/latest incident or a site activity report. Reports include chronology, actions, sensor
  evidence, escalation/authority state and audit trail. Check the report for accidental PII before
  sharing; reports never include codes, hashes, tokens or bearer secrets.
- Preserve the SQLite store if evidence may be needed. Copying the DB while the panel is idle is
  safer than exporting a partial slice.

## Escalation and the emergency call

Use this sequence whenever a human needs to call emergency services:

1. `home_escalate_plan(incident_id=<active id>)` — returns `dial_number`, `service_number`,
   `recommended_service`, `read_aloud_script`, ordered call tree with `call_after_seconds`, and the
   incident `confirm_token`. Generating a plan does not dial and does not confirm anything.
2. Tell the human: "Dial **&lt;number>** now. Read this script." Present the script and call tree.
   Remind them to identify themselves as a human caller reporting the alarm; the plugin is not on
   the line.
3. **Only after the human says the call is placed/confirmed** call
   `home_confirm_authority_call(confirm_token=<from plan>, confirmed_by=<name/role>)`.
   - `status=ready_to_dial` → no voice gateway configured; the human must dial manually. Do not
     claim dispatch.
   - `status=call_requested`, `request_sent=true`, `dialled=false` → the configured voice gateway
     accepted the request. The gateway owns the call; still do not claim a dispatcher answered.
   - `call_request_failed` → confirmation recorded, gateway refused/failed; tell the human to dial
     manually or retry with the same token after the gateway recovers.
4. Never pass the confirm token in chat reports, summaries or incident notes. It is one-time for
   this incident and hidden from `home_incident get/list`; retrieve it only from `home_escalate_plan`.
5. After the human reports the outcome, add it to the incident with `home_incident(update)` and close
   only when appropriate.

Dial plan quick reference (bundled; verify locally): CA/US 911 · UK/IE 999 · AU 000 · NZ 111 ·
most of Europe 112 · JP police 110 / fire-ambulance 119 · KR police 112 / fire 119. For CA/US
fixtures the primary is 911; smoke maps to fire, CO to medical, intrusion/panic/duress to police.
If an escalation plan's country or number looks wrong for the user's location, stop and verify
before telling anyone to dial. Unknown countries are rejected at import; never guess.

## Tool and CLI cheat sheet

| Need | Tool | CLI |
| --- | --- | --- |
| Import/validate site file | `home_import(path, force?, now?)` | `eva homesec import PATH [--force]` |
| State, site, sensors summary | `home_status(detail="summary"|"site"|"full")` | `eva homesec status --detail site` |
| List sensors | `home_sensors(action="list", zone?, active_only?, life_safety?, online?)` | `eva homesec sensors --zone front` |
| Report sensor state/flags | `home_sensors(action="ingest", sensor_id, status?, online?, tamper?, battery?, note?)` | `eva homesec ingest SENSOR --status open` |
| Arm | `home_arm(mode="away"|"home"|"night"|"vacation", code?)` | `eva homesec arm away` |
| Disarm | `home_disarm(code)` | `eva homesec disarm` (prompt) / `--code` |
| Panic | `home_panic(zone?, sensor?, note?, code?)` | `eva homesec panic --note "..."` |
| Tick timers | `home_evaluate(now?)` | `eva homesec evaluate` |
| Query audit log | `home_events(since?, until?, kinds?, zone?, sensor?, incident_id?, severity?, limit?, order?)` | `eva homesec events --kind alarm --since 2027-01-01` |
| List/add/manage rules | `home_rules(action="list"|"add"|"enable"|"disable"|"remove")` | `eva homesec rules` / `rule-add JSON` / `rule disable ID` |
| Device command | `home_device_command(device_id, command, brightness?, duration_seconds?)` | `eva homesec device light_hall light_on` |
| Build escalation plan | `home_escalate_plan(incident_id?)` | `eva homesec escalate-plan` |
| Record human-confirmed call | `home_confirm_authority_call(confirm_token, confirmed_by?)` | `eva homesec confirm-call TOKEN --by NAME` |
| Incident lifecycle/evidence | `home_incident(action="open"|"update"|"acknowledge"|"resolve"|"close"|"list"|"get", ...)` | `eva homesec incident list` / `incident close ID` |
| Markdown report | `home_report(incident_id?, since?, until?)` | `eva homesec report [ID]` |
| User codes and lockout | `home_users(action="list"|"add"|"set_code"|"remove"|"unlock", ...)` | `eva homesec users list` |
| Auto arm/disarm schedules | `home_schedule_check(now?)` | `eva homesec schedule-check` |

All stateful calls accept `now` (ISO-8601 UTC or epoch seconds) for deterministic replays. Use the
real clock and omit `now` in live use; use fixed times for drills and tests. Other tools auto-tick
at `now` before acting; `home_schedule_check` is the explicit schedule tick, and it checks schedules
in each schedule's IANA timezone, not server local time.

## Playbooks

### Intrusion alarm
`home_status` → `home_incident get` → check `alarm_type=intrusion`, trigger sensor, entry delay
timeline, multiple sensors. Ask the user: are you safe? Is anyone home? Did a door/window open?
If immediate danger, tell them to call police now; prepare `home_escalate_plan`; only confirm after
a human says the call was made. If false alarm, acknowledge, note the cause, close, and review
arming modes/entry delays. Do not "just disarm" to stop noise before checking.

### Smoke / CO / water / panic
Tell a human to call the appropriate emergency service immediately (smoke/CO/fire: get out and
call; CO: evacuate and call; panic: police). Do not delay for tool calls. Then `home_escalate_plan`
for the script/number. Do not disarm life-safety zones. For water: shutoff if safe; water alarms
still notify urgently but are not police. Life-safety sensors bypass arming by design; do not edit
config or re-import while the alarm is active unless forced and necessary.

### Duress
Keep responses short and calm; the intruder may be present. Do not sound sirens or announce
"duress" aloud. Verify the duress incident and silently notify configured contacts. Tell the user
to get to safety and call police from a safe phone if they can; if they cannot speak, use a quiet
yes/no phrasing. Follow up with `home_incident` notes only after it is safe.

### Locked out / bad codes
Read the ToolError: `bad_code` includes attempts remaining; `locked_out` includes retry_after.
Do not try random codes or help bypass lockout. Confirm the user's identity before
`home_users(action="unlock")`. Check `home_users(action="list")` for active users and roles; a
removed user's codes no longer work. Adding an owner is a privileged, in-person action — never
invent a caller's identity.

### Sensor trouble (offline/tamper/low battery/stale)
`home_sensors(action="list", online=false)` and filter by zone. Offline/stale = blind spot; ask
for a physical check and manual vigilance. Tamper = inspect cover/placement and nearby events. Low
battery = replace soon; note the sensor. `home_evaluate` to refresh `stale`; a `sensor_offline`
event does not create an intrusion alarm but can add evidence during an incident.

### False alarm cleanup
Identify the cause from the timeline (entry delay expired, motion, smoke from cooking). Acknowledge
only with human verification, add a note, close with a factual resolution, then review modes and
delays (for example night motion shouldn't be armed, pets/cleaning crews, drafty doors, steam
near smoke detectors). Do not adjust rules/schedules mid-incident unless explicitly asked.

### Weekly test / drill
1. `home_status(detail="site")`; verify site, country/dial plan, zones, call tree, notifiers,
   authority gateway configured, schedules enabled.
2. `home_users(list)`; ensure active owners/members, guest list intentional, duress code set, no
   stale users.
3. `home_rules(list)`; confirm built-ins enabled and custom rules sane (cooldowns, targets).
4. On a test install or announced maintenance window, simulate one sensor per zone with
   `home_sensors(ingest)` and check the expected state: life-safety → alarm; armed entry zone →
   entry delay; interior in home mode → bypassed; online/tamper/battery → events and notifications.
5. Verify notifier delivery via `home_events(kinds=["notify_sent","notify_failed"])`; if no test
   endpoint, do not trigger real emergency contacts unnecessarily.
6. Practice escalation: generate a plan, read the script out loud, have a human confirm what they
   would dial; do not confirm real calls in a drill unless using a test gateway.
7. Generate `home_report` for the drill window (or annotate a manual incident) and record follow-ups
   (battery replacements, sensor placement, changed codes, updated call tree).

### Site config change
Use a copy, validate with `home_import` on a test profile first or inspect via dry-run logic. Import
refuses while active without `force=true`; a forced import resets runtime and closes open incidents.
Export an incident report first. Never put plaintext codes in logs or chat; after editing, re-import,
then `home_status(detail="site")` and verify counts, zones, users, notifiers, dial number. Re-import
resets custom rules added via `home_rules`; re-add them if needed.

## Pitfalls and hard-won facts

- **Timers do not run unattended.** Delays, escalation, siren pulse expiry and schedules advance only
  on calls. Use cron/timer calls to `home_evaluate` / `home_schedule_check` for unsupervised
  operation, and say so honestly.
- **`home_panic` at the same `now` may look `alarm`, then `escalating` on the next tick** because
  life-safety escalation delay defaults to 0. That is expected, not a double alarm.
- **`home_disarm` at the exact entry deadline** lets the alarm fire first and then resolves it
  (`state=resolved`), which the next tick returns to `idle`. Disarm earlier to cancel.
- **Closing a door doesn't cancel entry delay.** Only a valid code does. Interior zero-delay motion
  during entry delay causes an immediate alarm.
- **Arming blocked by `zone_open` is logged.** Close the sensor and re-arm; do not bypass.
- **Guests cannot arm or disarm**, even with a valid code. Duress codes disarm silently and cannot
  arm. Every code counts toward the shared keypad lockout.
- **Rule `sensor_*` triggers run on raw sensor events.** An `escalate` action only succeeds once
  the state is `alarm`; use a trigger on `alarm` for alarm-stage escalation rules. Default rules
  cover life-safety/intrusion/duress/escalation/tamper/offline/battery; cooldowns and dedupe key
  (`trigger:zone:sensor:alarm_type`) prevent repeat notifications.
- **The built-in duress rule sends notifications but no siren/lights.** A custom rule can change
  that, but think about safety before making duress noisy.
- **Incident confirmation token is hidden** from incident get/list and reports; only
  `home_escalate_plan` returns it. Never repeat it in chat output. A failed gateway request keeps
  the confirmation; retry with the same token once the gateway is healthy.
- **No voice gateway → `ready_to_dial`.** No claim of dispatch. A voice gateway accepted request →
  `call_requested`, `requested_sent=true`, `dialled=false`; the gateway owns the call.
- **Simulated snapshots are metadata only** (`image_available=false`). Webhook snapshots send the
  command; any image is delivered by the device. Do not imply an image exists if none was recorded.
- **Webhook failures don't crash the alarm** but must be reported. Check `notify_failed` /
  `device_command` failure events; a 500 from a gateway is not success.
- **Language:** avoid absolute safety claims ("the house is secure", "everything is fine"). Say
  what state the panel is in and what remains unverified.

## Legal, privacy and safety cautions

- Not legal advice. Emergency calling, camera/recording, audio, sensor placement, tenant/landlord
  and employee monitoring rules vary by country, state and province. Confirm consent and local law
  before adding cameras or notifiers.
- Verify emergency numbers and dispatch conventions locally; bundled dial plans are guidance and
  unknown countries are rejected instead of guessed. Some regions use different numbers by service
  (police vs fire vs ambulance) — the plan's `service_number` and notes matter.
- This plugin is not a certified fire, CO, medical or life-safety system and not a monitored alarm
  service. Keep listed smoke/CO detectors and their own alarms working; never disable them or rely
  on this software alone for life safety. Have an escape plan and a charged phone.
- Privacy: the SQLite store holds phone numbers, site address, incident notes, hashed codes and
  event history. Protect the host and data directory; share reports only on a need-to-know basis.
  Reports/tools don't contain codes or bearer tokens; still review notes for sensitive details.
- Chain of custody: the event log is append-only at the database trigger level, but anyone with
  filesystem write access could alter the file. Preserve backups and keep the host secure if
  evidence may matter. Do not fabricate entries for a live incident.
- Escalation script: do not read personal details beyond what dispatch needs. Never tell the user
  "the alarm company will call you" or "emergency services have been notified" unless a real
  monitored service/voice gateway actually did so.

## Related skills

- `office-security` — the sibling commercial access-control control plane (badge/door/visitor).
- `host-administration` — host maintenance, permissions, backups and security hygiene for the Eva
  machine that stores the SQLite file.
