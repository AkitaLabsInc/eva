# Connecting an external application to a model

Use the application’s provider settings. For a local Ollama server use
`http://127.0.0.1:11434/v1` and a tag from `ollama list`. For OpenRouter
use `https://openrouter.ai/api/v1` with the application’s own API key.

Keep gateway credentials private. A plugin can use Eva’s documented
provider APIs. Follow the [integration guide](https://github.com/AkitaLabsInc/eva/blob/main/apps/docs/content/en/user-guide/features/subscription-proxy.md)
for the difference between a model endpoint and an Eva agent session.
