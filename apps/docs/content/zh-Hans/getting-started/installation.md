---
sidebar_position: 2
title: "安装"
description: "在本机安装 Eva，通过 SSH 部署到服务器，或在 NetBSD 专用主机上配置 EvaOS。"
---

# 安装

使用 [Eva 源码仓库](https://github.com/AkitaLabsInc/eva) 安装。FreeBSD、NetBSD 和 Adamantium 用户请先阅读 [BSD 原生安装指南](https://github.com/AkitaLabsInc/eva/blob/main/apps/docs/content/en/getting-started/installation.md#freebsd-and-netbsd)。

## 快速安装

### Linux / macOS / WSL2 [#linux--macos--wsl2]

安装 Git、Bash 和 curl。如果还没有源码，先运行 `git clone https://github.com/AkitaLabsInc/eva.git` 和 `cd eva`。在仓库根目录运行以下命令，安装当前分支。

```sh
(
  set -e
  for stage in prerequisites venv python-deps config products complete; do
    bash scripts/install.sh --dir "$PWD" --stage "$stage"
  done
)
export PATH="$HOME/.local/bin:$PATH"
eva --version
```

### 通过 SSH 部署到远程服务器

在本机的 Eva 仓库中运行以下命令，将 `deploy@203.0.113.10` 换成实际的 SSH 用户和地址。服务器可以运行 Linux、FreeBSD 或 NetBSD。SSH 需要支持非交互式登录，非 root 用户还需要免密 sudo。

```sh
scripts/vps_install.sh --dry-run deploy@203.0.113.10
```

`--dry-run` 会连接服务器检查系统、账户和依赖，预览期间不会安装软件。默认安装会运行 `eva setup --standalone`，并以 SSH 用户的身份启动网关系统服务。此配置会自动批准本地单次查询和定时任务中的命令。核对账户、路径和权限后，去掉 `--dry-run` 执行安装。

默认使用 OpenRouter，首次对话前请将 `OPENROUTER_API_KEY` 写入远程配置目录下的 `.env`。若服务器已安装 Ollama 模型，可在预览和安装时都加上 `--provider ollama --model TAG`，将 `TAG` 换成模型名称。

### EvaOS

空白机器请先[用 U 盘安装 NetBSD](https://github.com/AkitaLabsInc/eva/blob/main/apps/docs/content/en/guides/evaos.md#install-from-a-usb-drive)。写入镜像会清空 U 盘。请仔细核对目标设备。已安装 NetBSD 的专用主机可在控制台以 root 身份运行 `sh scripts/evaos_install.sh --dry-run`，或从工作站通过 SSH 预览部署。

```sh
scripts/vps_install.sh --evaos --dry-run root@203.0.113.10
```

两种方式都以 root 身份运行 Eva。保留默认源码目录 `/srv/eva-agent` 和配置目录 `/srv/eva-home`。安装完成后，在主机上执行 `export HERMES_HOME=/srv/eva-home`，运行 [`eva host check`](../reference/cli-commands.md#eva-host) 检查服务和启动记录。详见 [EvaOS 部署与验证指南](https://github.com/AkitaLabsInc/eva/blob/main/apps/docs/content/en/guides/evaos.md#provision-an-installed-netbsd-host)。

### Windows（原生，PowerShell） [#windows-native]

在仓库根目录打开 PowerShell，运行 `.\scripts\install.ps1`。

### Android / Termux

aarch64 Android 设备可通过 Termux 安装预发布的 APT 软件包。软件包包含 Python、Node.js 和 TUI，无需在手机上编译核心依赖。请按照 [Termux 指南](./termux.md)配置签名仓库，然后运行 `pkg install hermes-agent`。桌面和服务器的安装脚本不支持 Termux。

### 功能与安装目录

Windows 的 CLI、TUI、gateway 和桌面应用可原生运行。
Dashboard 终端使用 `pywinpty`/ConPTY，不再是尚未实现的 POSIX-only 功能。
部分可选依赖仍受架构限制，请参阅 [Windows 指南](../user-guide/windows-native.md)。

| 安装方式 | 代码 | 命令入口 | 默认数据目录 |
|---|---|---|---|
| POSIX 源码脚本 | `~/.eva/hermes-agent/` | `~/.local/bin/eva` 包装器 | `~/.eva/` |
| Windows 源码脚本 | `%LOCALAPPDATA%\eva\hermes-agent\` | `%LOCALAPPDATA%\eva\bin\` | `%LOCALAPPDATA%\eva\` |
| 桌面软件包 | 应用包内部 | 包内启动器；Windows 执行别名 | 平台默认数据目录 |
| Docker | `/opt/hermes/` | 镜像入口和 `eva` | 挂载的 `/opt/data/` |
| Termux APT | `$PREFIX/lib/hermes-agent/` | `$PREFIX/bin/` 符号链接 | `~/.eva/` |

`HERMES_HOME` 选择数据目录。POSIX 的 `--dir` 单独选择源码目录。
以 root 身份运行不再自动选择 `/usr/local/lib` 的 FHS 布局。
PM 的工具和 Python 环境代际位于独立目录，详见 [包管理](../reference/package-management.md)。
不要为了修复应用而删除整个数据目录。

### 安装后

重新加载 shell 并开始聊天：

```bash
source ~/.bashrc   # 或：source ~/.zshrc
eva             # 开始聊天！
```

如需稍后重新配置单项设置，使用以下专用命令：

```bash
eva model          # 选择 LLM 提供商和模型
eva tools          # 配置启用的工具
eva gateway setup  # 配置消息平台
eva config set     # 设置单个配置项
eva setup          # 或运行完整的设置向导一次性配置所有内容
```

运行 `eva model` 选择 OpenRouter 或本机的 Ollama 模型。

---

## 前置条件

POSIX 源码脚本需要 Git、curl、tar 和 SHA-256 工具。源码构建还可能需要编译器和系统库。
Eva 要求 Python 3.14（`>=3.14,<3.15`），工具版本由 `pm/lock.json` 决定。
自包含桌面软件包不要求用户自行编译基础依赖。

:::tip[Nix 用户]
如果你使用 Nix（在 NixOS、macOS 或 Linux 上），有专门的配置路径，包含 Nix flake、声明式 NixOS 模块和可选容器模式。请参阅 **[Nix & NixOS 配置](./nix-setup.md)** 指南。
:::

---

## 手动 / 开发者安装

如果你想克隆仓库并从源码安装——用于贡献代码、从特定分支运行或完全控制虚拟环境——请参阅贡献指南中的[开发环境配置](../developer-guide/contributing.md)章节。

---

## 非 Sudo / 系统服务用户安装

以目标服务用户运行源码安装脚本。由管理员预先安装构建所需工具和 Chromium 的系统库。
当前脚本不运行 Playwright 的 `--with-deps`，也不提供按发行版选择的 sudo 回退。

安装后，将 `$HOME/.local/bin` 加入服务用户的 PATH，并运行 `eva doctor`。
请使用脚本生成的包装器，不要硬编码 `venv/bin/hermes`。
Linux 用户服务需要在注销后继续运行时，由管理员为该用户启用 lingering。
详见 [消息 Gateway](../user-guide/messaging/index.md)。

---

## 故障排查

| 问题                        | 解决方案                                                                           |
| --------------------------- | ---------------------------------------------------------------------------------- |
| `hermes: command not found` | 重新加载 shell（`source ~/.bashrc`）或检查 PATH                                    |
| `API key not set`           | 运行 `eva model` 配置提供商，或 `eva config set OPENROUTER_API_KEY your_key` |
| 更新后配置丢失              | 运行 `eva config check`，然后运行 `eva config migrate`                       |

如需更多诊断信息，运行 `eva doctor`——它会告诉你确切缺少什么以及如何修复。

## 安装方式自动检测

Eva 会自动检测安装方式（git 安装程序、Docker 或 NixOS），`eva update` 会打印对应路径的更新命令。无需设置任何环境变量——检测基于安装目录结构（`~/.eva/hermes-agent/` 检出、Docker 镜像标记或 Nix store 路径）。`eva doctor` 也会在其环境摘要中显示检测到的安装方式。
