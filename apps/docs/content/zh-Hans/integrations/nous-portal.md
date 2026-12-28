---
title: "迁移到 Eva 的模型配置"
---

# 迁移到 Eva 的模型配置

本页保留旧书签地址。Eva 在自己的主机上运行。新用户可运行 `eva setup`，现有用户可用 `eva model` 切换到 OpenRouter 或本地 Ollama。

选择[模型提供商](providers.md)后，用 `eva tools` 选择工具并单独配置工具需要的服务，最后运行 `eva doctor` 检查安装。

## 模型名称 [#关于-hermes-4-的说明]

同一个模型在不同提供商中的标识符可能不同。请从当前提供商的列表中选择模型。

## 工具提供商 [#将-gateway-与自有后端混用]

在需要工具的配置下运行 `eva tools`，选择工具并配置相应服务。

## 令牌处理

OpenRouter 使用当前配置中的 API 密钥。本机 Ollama 无需托管服务令牌。原有凭据会保留。
