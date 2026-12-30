---
sidebar_position: 16
title: "Yuanbao"
description: "检查已有的 Yuanbao 集成和插件支持。"
---

# Yuanbao

此功能需要兼容的 `yuanbao` 插件。请先运行 `eva plugins list` 检查当前配置。原有插件来源已停用。

## 检查插件

```sh
eva plugins list
eva plugins info yuanbao
```

第一个命令列出当前配置下已安装的插件。第二个命令检查当前目录。
如果目录里没有此插件，新安装的 Eva 将无法按名称安装它。请保留原有凭据和配置，
并先使用单独的测试账户验证兼容性。
