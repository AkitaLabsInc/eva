---
title: "Vision Sidecar Ops — Describe and detect images with hosted vision APIs"
sidebar_label: "Vision Sidecar Ops"
description: "Describe and detect images with hosted vision APIs"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Vision Sidecar Ops

Describe and detect images with hosted vision APIs.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/vision-sidecar-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `vision`, `openrouter`, `roboflow`, `image`, `object-detection`, `camera`, `privacy` |
| Related skills | [`vision-pipeline-ops`](../../bundled/security/security-vision-pipeline-ops.md), [`camera-gateway-ops`](../../bundled/security/security-camera-gateway-ops.md), [`object-recognizer-ops`](../../bundled/security/security-object-recognizer-ops.md), [`webcam-ops`](../../bundled/security/security-webcam-ops.md), [`uav-vision-ops`](../../bundled/security/security-uav-vision-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Vision Sidecar Ops

Hosted vision helpers that feed Eva's camera/object pipeline: `vision_describe` asks an
OpenRouter vision-capable chat model for a strict JSON observation
(`{observation, confidence, hazards[], recommended_action}`) and `vision_detect` runs
Roboflow hosted object detection and returns normalized `{label, confidence, bbox}`
detections. `vision_sidecar_status` reports which backend is configured without ever
revealing keys.

## When to Use

- A camera snapshot exists and you need a quick scene description, hazard list or
  recommended action before deciding what to do next.
- You want object detections for a frame without a local detector model (or to compare
  against `object_recognizer` / `tracker` results).
- You are wiring perception into Sentinel and need structured, confidence-scored
  observations from an image.
- Do **not** use this for faces, licence plates or other personal data unless you are
  authorized and have privacy permission — see Guardrails.

## Prerequisites

- Plugin `vision-sidecar` installed and enabled (toolset `vision-sidecar`:
  `vision_sidecar_status`, `vision_describe`, `vision_detect`).
- OpenRouter key for `vision_describe`: setting `openrouter_api_key` or env
  `OPENROUTER_API_KEY` (or profile `.env` secret).
- Roboflow key + model id for `vision_detect`: setting `roboflow_api_key` /
  `roboflow_model_id`, or env `ROBOFLOW_API_KEY`.
- A vision-capable OpenRouter model id in `vision_model` (default
  `openai/gpt-4o-mini`; confirm the model supports image inputs).

## Quick Reference

| Need | Tool | Notes |
|---|---|---|
| Check backends | `vision_sidecar_status` | No args; reports key source only, never the key |
| Describe a local frame | `vision_describe` (`image=/path/frame.png`) | Base64 data URL; capped by `max_image_bytes` (default 8 MB) |
| Describe a hosted image | `vision_describe` (`image=https://…`) | URL passed to OpenRouter by reference |
| Custom instruction | `vision_describe` (`prompt="Focus on vehicles"`) | Default prompt asks for the JSON contract |
| Alternate model | `vision_describe` (`model="google/gemini-2.5-flash"`) | Overrides `vision_model` for one call |
| Detect objects locally | `vision_detect` (`image=/path/frame.jpg`) | Raw base64 POST body to Roboflow |
| Detect objects by URL | `vision_detect` (`image=https://…`) | URL sent as `image` query parameter |
| Override Roboflow model | `vision_detect` (`model_id="project/1"`) | Otherwise uses `roboflow_model_id` |

CLI: `eva vision-sidecar status [--json]`,
`eva vision-sidecar describe IMAGE [--prompt TEXT] [--model MODEL] [--json]`,
`eva vision-sidecar detect IMAGE [--model-id MODEL_ID] [--json]`.

## Procedure

1. **Check configuration first.** Call `vision_sidecar_status`. If `configured` is
   false, tell the user exactly which key/model setting is missing; do not guess a
   description or fake detections. A missing key in a tool call is a `ToolError` with
   `reason: missing_api_key`.
2. **Choose the backend.** `vision_describe` (OpenRouter) for a scene summary/hazards/
   action; `vision_detect` (Roboflow) when you need labelled boxes with confidence.
3. **Prepare the image.** Prefer an existing camera snapshot path or an authorized
   image URL. Local formats: `.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`, `.bmp`; files
   larger than `max_image_bytes` return `image_too_large`. URLs with credentials are
   refused.
4. **Read the structured result.**
   - Describe: `observation`, `confidence` (0–1 or null), `hazards[]`,
     `recommended_action`, and `low_confidence` (true when confidence is missing or
     below 0.5). Pass `observation`/`confidence`/`hazards` through faithfully; do not
     upgrade confidence or invent hazards.
   - Detect: `detections[]` sorted by confidence, each `{label, confidence, bbox}` with
     `bbox = [x, y, width, height]` in top-left coordinates, normalized 0–1 when
     `bbox_format` is `xywh_normalized_top_left` (pixels if `xywh_pixels_top_left`).
5. **Feed the pipeline (optional).** Detections with normalized bboxes can be passed to
   `object_detect`/`track_update` for the same camera/frame id (see
   `vision-pipeline-ops`), and qualified observations can become Sentinel events via
   `sentinel_emit`. Keep one frame id/time window through the whole chain.
6. **Escalate before acting.** Any `low_confidence: true` result, any hazard, or any
   action with physical consequences needs a person or policy gate. Never trigger
   `mavlink` arm/takeoff/goto or other actuators straight from a sidecar result.
7. **Report provider failures honestly.** Auth errors, rate limits, timeouts,
   malformed model JSON (`invalid_model_json`) and missing choices are returned as tool
   errors with reasons. Tell the user what failed; never substitute plausible-looking
   output.

## Keys and Settings

| Setting | Default | Key / Env fallback |
|---|---|---|
| `openrouter_api_key` | `""` | `OPENROUTER_API_KEY` env / profile secret |
| `vision_model` | `openai/gpt-4o-mini` | must be a vision-capable OpenRouter model id |
| `roboflow_api_key` | `""` | `ROBOFLOW_API_KEY` env / profile secret |
| `roboflow_model_id` | `""` | required for `vision_detect` (`project/version`) |
| `request_timeout_seconds` | `30` | 5–120 |
| `max_image_bytes` | `8388608` | 1024–33554432 |

Resolution order is plugin setting → environment variable → profile declared secret.
Never echo or log key values; `vision_sidecar_status` only reports `key_source`.

## Guardrails, Privacy and Terms

- **Authorization and privacy**: images/frames leave the machine to OpenRouter or
  Roboflow only when `vision_describe`/`vision_detect` is called. Send frames only with
  authorization. **Do not send faces, licence plates or other personal data unless
  permitted** — prefer the local `face-recognizer` / `plate-reader` privacy paths, or
  ask first.
- **Never auto-act on low confidence**: `low_confidence` requires human review; never
  drive alarms, notifications-as-commands or vehicle motion from it.
- **Honest errors**: provider HTTP/auth/rate-limit failures and non-JSON model replies
  return tool errors; do not paper over them or retry in a loop.
- **Third-party terms**: OpenRouter and Roboflow are external services governed by
  their own terms and privacy policies; images sent to them may be processed or retained
  per those terms.
- **No local writes**: the plugin reads only the image path you pass and writes
  nothing to disk.

## Pitfalls

- `vision_detect` requires both the Roboflow key and `roboflow_model_id`; a key alone
  leaves the backend `configured: false`.
- Roboflow returns box **centre** coordinates; the plugin converts to top-left
  `[x, y, w, h]`. Check `bbox_format` before feeding another tool — pixel fallback
  happens if the response lacks image dimensions.
- `model_id` must look like `project/version`; traversal or query characters are
  rejected (`invalid_model_id`).
- OpenRouter model ids are case-sensitive and not every model is vision-capable;
  change `vision_model` if the default is unavailable or unsuitable.
- A video URL may be accepted by OpenRouter but only still images are intended here;
  pass image paths/URLs.
- CLI exits `1` on errors; tools return `ToolError` (never raise it).

## Verification

- `eva vision-sidecar status --json` shows the expected `configured_backends` and
  `key_source` (never a key value).
- Run the offline suite from the Eva checkout:

  ```bash
  cd /srv/eva-agent
  timeout 300 uv run --with pytest --no-project python -m pytest \
    /srv/eva-market/plugins/vision-sidecar/tests -q
  ```

- A described image returns all four JSON fields with `low_confidence` consistent with
  `confidence`; a detected image returns sorted detections and a clear `bbox_format`.
- Any failure reports the provider reason (e.g. `missing_api_key`, `auth`,
  `rate_limited`, `invalid_model_json`) without leaking the key.
