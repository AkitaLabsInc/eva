---
title: "连接本地模型代理"
description: "将应用接入你选择的模型服务。"
---

# 连接本地模型代理

如果应用需要兼容 OpenAI 的接口，请在应用中配置 OpenRouter 或本地 Ollama 地址。
使用 `eva model` 选择 Eva 的[模型提供商](../../integrations/providers.md)。其他应用需分别配置自己的凭据。

## 快速开始

在运行 Ollama 的主机上运行 `ollama list` 查看可用的模型。将应用的基础地址设为
`http://127.0.0.1:11434/v1`，并填写已经安装的模型名称。
使用 OpenRouter 时，地址为 `https://openrouter.ai/api/v1`，需要自己的 API 密钥。
