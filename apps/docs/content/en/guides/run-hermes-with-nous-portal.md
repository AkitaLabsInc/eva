---
title: "Switch to an Eva model provider"
---

# Switch to an Eva model provider

This address is kept for older bookmarks. Eva runs on your own host.
Use `eva setup` for a new installation or `eva model` to switch an existing
profile to OpenRouter or local Ollama.

Choose a [model provider](../integrations/providers.md) first. Then run `eva tools` to select
tools and configure any external service each one needs. Model credentials
and tool credentials are separate. Check the result with `eva doctor`.

## Troubleshooting

If an older profile still selects an unavailable provider, run `eva model` in that profile.
For local inference, check `ollama list` and select one of the installed tags.
