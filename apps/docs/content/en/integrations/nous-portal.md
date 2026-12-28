---
title: "Moving a provider configuration to Eva"
---

# Moving a provider configuration to Eva

This address is kept for older bookmarks. Eva runs on your own host.
Use `eva setup` for a new installation or `eva model` to switch an existing
profile to OpenRouter or local Ollama.

Choose a [model provider](providers.md) first. Then run `eva tools` to select
tools and configure any external service each one needs. Model credentials
and tool credentials are separate. Check the result with `eva doctor`.

## Model names [#a-note-on-hermes-4]

Choose a model supported by the provider you selected. A model name from a
previous service may use a different identifier on OpenRouter or Ollama.

## Tool providers [#mixing-the-gateway-with-your-own-backends]

Run `eva tools` in each profile that needs a tool. Configure the service it uses
and verify it with a small request before scheduling unattended work.

## Token handling

An OpenRouter API key belongs to the profile using it. A local Ollama instance
does not require a hosted model token. Existing credentials are left in place.
