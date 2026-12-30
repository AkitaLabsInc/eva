---
title: "在 Android 上使用 Eva"
description: "通过浏览器或 Termux 连接 Eva 主机。"
---

# 在 Android 上使用 Eva

建议在运行 Eva 的主机上完成安装，然后通过移动浏览器或 Termux 中的 SSH 连接。
请参阅[安装指南](./installation.md)。请勿为 Eva 更新添加第三方软件源。

## 安装

在 Termux 中安装 SSH 客户端，再使用自己的账户和主机名连接。

```sh
pkg install openssh
ssh operator@eva-host
eva --version
eva
```

## 更新

在运行 Eva 的主机上运行 `eva update --check`，确认后再运行 `eva update`。
