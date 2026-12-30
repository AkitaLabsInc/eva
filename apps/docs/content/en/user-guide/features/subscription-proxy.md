---
title: "Connect other apps to a model provider"
description: "Choose a model endpoint for an external application or use Eva as an agent."
---

# Connect other apps to a model provider

If an application needs direct model access, configure it with a provider
endpoint. If it needs Eva's agent, sessions and tools, use the
[Eva API server](./api-server.md) instead.

## Quick Start

Choose a [model provider](../../integrations/providers.md) for Eva with
`eva model`. Set the endpoint separately in each external application.

| Provider | OpenAI-compatible base URL | Model and credentials |
| --- | --- | --- |
| Ollama on this host | `http://127.0.0.1:11434/v1` | Use an installed tag from `ollama list`. |
| OpenRouter | `https://openrouter.ai/api/v1` | Use a model ID available to your account and a dedicated OpenRouter API key. |

## Check status

Test a short prompt from the external app. Check the selected provider and
model in that app. A container's loopback address refers to the container.
See [Docker networking](../docker.md) for connections to local inference servers.

## Existing proxy installations

Before changing an existing integration, record its endpoint and model ID.
Check `eva proxy --help` for provider-specific support in your installed build.
Use separate credentials for each application and keep local proxies private.
A gateway session token grants access to Eva and should never be sent to a model vendor.
