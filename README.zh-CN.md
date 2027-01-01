<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center"><a href="https://akitalabsinc.github.io/eva/">了解 Eva</a></p>

<p align="center">
  <strong>适用于 Linux、FreeBSD 和 NetBSD 的自托管智能体</strong>
</p>

<p align="center" dir="ltr"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <strong>简体中文</strong> · <a href="README.ur-pk.md">اردو</a></p>

Eva 可以在主机上执行命令、管理文件、安排定时任务。终端、网页工作区、桌面应用和消息网关共用同一份配置。

设置向导首先提供 **OpenRouter**，其次是**本地 Ollama**。OpenRouter 会将模型请求发送到外部服务。如果希望在本机完成推理，请选择 Ollama 和已安装的模型。

在 **Eva Market → 插件** 中按标题或原始标识符搜索。安装前请核对作者、来源和版本。

## 新功能

- **[主机监控](apps/docs/content/zh-Hans/reference/cli-commands.md#eva-host)**。`eva host` 显示资源占用较高的进程、近期日志和主机变化。`eva host monitor` 会立即记录一次采样。在 EvaOS 上可用 `eva host check` 检查服务，用 `eva host history` 回顾启动和故障恢复记录。
- **[Eva Swarm](apps/docs/content/en/user-guide/messaging/a2a.md)**。通过 A2A 连接不同机器上的智能体。用 `eva a2a status` 查看可用节点和已保存的计划，按能力分配任务。恢复计划时会跳过已完成的步骤。
- **[语音](apps/docs/content/en/user-guide/features/voice-mode.md#desktop-voice-on-a-slow-connection)**。网络延迟时，Eva 会调整播放缓冲。兼容的远程网关可以使用 Opus。录音按当前配置文件分别保存。
- **[远程画面](apps/docs/content/en/user-guide/desktop.md#bot-screen-on-a-slow-connection)**。语音通话时，查看器会自动调整画质。两端都支持时可使用 H.264。
- **[文件传输](apps/docs/content/en/user-guide/desktop.md#downloading-large-files-and-backups)**。原生桌面客户端可以只重试下载中断的部分。兼容的网关之间传输备份时支持分块校验和 Zstandard 压缩。
- **FreeBSD 和 NetBSD**。每个配置文件可以单独注册 `rc.d` 服务，配置文件所有者可查看服务状态。在 BSD 上，`eva desktop` 会打开浏览器工作区。

## 安装

**保留现有配置** 替换安装前，请停止网关并完整备份。保留原有数据目录，详见[迁移指南](apps/docs/content/en/getting-started/migrate-from-hermes.md)。

- **远程服务器**。在本机[预览 SSH 安装方案](apps/docs/content/zh-Hans/getting-started/installation.md#通过-ssh-部署到远程服务器)。`scripts/vps_install.sh --dry-run user@host` 会连接服务器检查环境，预览期间不会安装软件。
- **EvaOS 专用主机**。先[用 U 盘安装 NetBSD](apps/docs/content/en/guides/evaos.md#install-from-a-usb-drive)，再[在主机上部署 EvaOS](apps/docs/content/en/guides/evaos.md#provision-an-installed-netbsd-host)。如果已安装 NetBSD，也可以通过 SSH 以 root 身份使用 `--evaos` 选项部署。
- **FreeBSD、NetBSD 和 Adamantium**。请先阅读 [BSD 原生安装指南](apps/docs/content/en/getting-started/installation.md#freebsd-and-netbsd)，了解系统依赖、`rc.d` 开机启动和可移植界面的构建方法。

在 Linux、macOS 或 WSL2 上安装 Git、Bash 和 curl。如果还没有源码，请先运行 `git clone https://github.com/AkitaLabsInc/eva.git` 和 `cd eva`。在仓库根目录运行以下命令，安装当前分支。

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

## 开始使用

运行 `eva setup` 完成配置，输入 `eva` 开始对话。使用 `eva model` 切换模型，使用 `eva gateway setup` 接入消息平台。

```sh
eva --tui
eva webapp
eva desktop
eva doctor
```

在专用主机上启用开机启动前，请先[配置服务账户](apps/docs/content/en/getting-started/installation.md#administer-a-linux-freebsd-or-netbsd-host)。Eva 继承该账户的权限。以 root 身份运行时，它能修改整个系统。

`eva webapp` 会在浏览器中打开工作区。为兼容现有脚本，旧版控制面板命令 `eva dashboard` 仍可使用。

[中文文档](apps/docs/content/zh-Hans/index.mdx) · [命令参考](apps/docs/content/zh-Hans/reference/cli-commands.md) · [MIT 许可证](LICENSE)
