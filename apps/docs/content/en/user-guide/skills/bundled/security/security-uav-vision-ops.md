---
title: "Uav Vision Ops — Use when drone or rover vision drives inspection decisions"
sidebar_label: "Uav Vision Ops"
description: "Use when drone or rover vision drives inspection decisions"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Uav Vision Ops

Use when drone or rover vision drives inspection decisions.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/uav-vision-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `vision`, `drone`, `rover`, `inspection`, `openrouter` |
| Related skills | [`mavlink-ops`](../../bundled/security/security-mavlink-ops.md), [`camera-gateway-ops`](../../bundled/security/security-camera-gateway-ops.md), [`object-recognizer-ops`](../../bundled/security/security-object-recognizer-ops.md), [`tracker-ops`](../../bundled/security/security-tracker-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# UAV Vision Ops

Closed loop between cameras, vision understanding and vehicle control: capture a frame,
understand it with a vision-capable model, decide, then act through `mavlink` with safety gates.
The vision step is model-agnostic; when the current chat model cannot see images, route the
frame to a **vision-capable OpenRouter model** (set/choose a multimodal model id in the local
Eva/OpenRouter config for the vision step — don't guess a model id in the field).

## When to Use

- A drone or rover needs to inspect something: "what is ahead", "read that sign/plate",
  "is the gate open", "follow that person/object", "check the roof/field".
- You need to combine frame data with telemetry and produce a decision (move, stop, RTL).
- A user asks for a vision-driven patrol/checklist on a sim or real vehicle.

## Loop

1. **Sense** — `camera_snapshot` (camera-gateway) → frame id + image path; `mavlink_status`
   → telemetry (armed, mode, position, battery). For sim, `camera_add` kind sim / file works.
2. **See** — pass the image path/frame to a vision-capable model. If the active model is
   text-only, switch that step to a configured vision model on OpenRouter (multimodal input)
   and ask for a short structured answer: `{observation, confidence, hazards, target_bbox?,
   recommended_action: stop|continue|rtl|inspect}`. If using object/plate/face apps, feed
   their structured outputs instead of pixels.
3. **Decide** — require a confidence threshold before acting; hazards default to STOP/RTL.
   Never act on low-confidence or ambiguous vision; ask the operator or take another frame.
4. **Act** — call `mavlink_*` (arm/takeoff only with explicit human confirm=true, GUIDED
   before goto, rover drive with small speed/duration). One command, then re-check status.
5. **Record** — optionally `sentinel_emit` (source `uav-vision`, kind `vision.observation` or
   `vision.hazard`) with frame id, summary and decision; link incidents when rules fire.

## Safety Rules

- Vision never arms, takes off, or crosses geofence on its own; a human confirms arm/takeoff
  and any real-vehicle flight. The vehicle plugin enforces confirm, battery, altitude and
  geofence limits — respect the returned ToolError instead of working around it.
- Frame images can contain people/plates: apply plate/face privacy rules (hash/mask, consent);
  don't send frames to external services unless the operator authorized that model route.
- Keep prompts short and evidence-based; ask for confidence and hazards, not stories.
- Telemetry + frame must be from the same moment; stale frames are not ground truth.
- Report uncertainty plainly: "I see X (0.7 confidence), holding position" beats guessing.

## Verify

- Frame exists: `camera_frames --limit 1`; `mavlink status` readable.
- Vision answer contains observation + confidence + recommended_action.
- After acting: `mavlink commands --limit 5` and `mavlink status` show the new state.
