---
title: "切换 Eva 模型提供商"
---

# 切换 Eva 模型提供商

本页保留旧书签地址。Eva 在自己的主机上运行。新用户可运行 `eva setup`，现有用户可用 `eva model` 切换到 OpenRouter 或本地 Ollama。

选择[模型提供商](../integrations/providers.md)后，用 `eva tools` 选择工具并单独配置工具需要的服务，最后运行 `eva doctor` 检查安装。

## 故障排查

如果旧配置仍在使用不可用的提供商，请在该配置下运行 `eva model`。要在本地推理，先用 `ollama list` 检查已安装的模型。
