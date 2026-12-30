---
sidebar_position: 0
title: "Run Nemotron 3 Ultra in Eva"
description: "Use NVIDIA Nemotron 3 Ultra in Eva through OpenRouter's free variant or NVIDIA Build"
---

# Run Nemotron 3 Ultra in Eva

**Nemotron 3 Ultra** is NVIDIA's open frontier model, and Eva supports it out of the box.


| Route | Provider | Model ID | Cost |
|---|---|---|---|
| OpenRouter | `openrouter` | `nvidia/nemotron-3-ultra-550b-a55b:free` | Free variant (OpenRouter's free-tier limits apply) |
| NVIDIA Build | `nvidia` | `nvidia/nemotron-3-ultra-550b-a55b` | NVIDIA Build API key; see NVIDIA's pricing and limits |

## Option A — OpenRouter (free variant)

### 1. Install Eva

On macOS/Linux/WSL2/Android, run

```bash
curl -fsSL https://raw.githubusercontent.com/AkitaLabsInc/eva/main/scripts/install.sh | bash
```

On Windows, run

```powershell
iex (irm https://raw.githubusercontent.com/AkitaLabsInc/eva/main/scripts/install.ps1)
```

Prefer to review first? Download [`install.sh`](https://raw.githubusercontent.com/AkitaLabsInc/eva/main/scripts/install.sh), inspect it, then run it. You can also use the [Desktop App](../user-guide/desktop.md) and pick OpenRouter during its setup.

### 2. Add your OpenRouter key

Create a key at [openrouter.ai/keys](https://openrouter.ai/keys), then run `eva model`, choose **OpenRouter**, and paste the key when prompted. You can also add it to `~/.eva/.env` yourself:

```bash
OPENROUTER_API_KEY=sk-or-...
```

### 3. Select the free variant

In `eva model`, pick:

```
nvidia/nemotron-3-ultra-550b-a55b:free
```

The `:free` suffix selects OpenRouter's no-cost variant; without it you use the paid listing.

### 4. Start chatting

```bash
eva
```

## Option B — NVIDIA Build

Create an API key at [build.nvidia.com/settings/api-keys](https://build.nvidia.com/settings/api-keys) and add it to `~/.eva/.env`:

```bash
NVIDIA_API_KEY=nvapi-...
```

Then run:

```bash
eva chat --provider nvidia --model nvidia/nemotron-3-ultra-550b-a55b
```

To make it your default, run `eva model`, choose **NVIDIA NIM**, and select the model. See [NVIDIA NIM](../integrations/providers.md#nvidia-nim) for local and on-premises NIM endpoints.

## Switching to it later

- **Desktop app:** open the model picker, search for **nemotron 3 ultra**, and select it under the provider you connected.
- **CLI / TUI:** inside a session, run `/model nvidia/nemotron-3-ultra-550b-a55b:free --provider openrouter` (or the NVIDIA Build ID with `--provider nvidia`), or run `/model` to open the picker.

## Troubleshooting

- **Don't see the model in the list?** Check that the matching key (`OPENROUTER_API_KEY` or `NVIDIA_API_KEY`) is set, then run `eva model` again.
- **Being billed on OpenRouter?** Re-select the ID ending in `:free`.

## See also

- **[AI Providers](../integrations/providers.md)** — Every supported provider and its setup
- **[Run Eva with the legacy portal](./run-hermes-with-nous-portal.md)** — Portal models, Tool Gateway, and verification
- **[Quickstart](../getting-started/quickstart.mdx)** — Install-to-chat in under 5 minutes
