<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center">
  <strong>适用于 Linux、FreeBSD 和 NetBSD 的自托管智能体</strong>
</p>

<p align="center" dir="ltr"><a href="README.md">English</a> · <a href="README.es.md">Español</a> · <strong>简体中文</strong> · <a href="README.ur-pk.md">اردو</a></p>

Eva 可以在主机上执行命令、管理文件、安排定时任务。终端、控制面板、桌面应用和消息网关共用同一份配置。

设置向导首先提供 **OpenRouter**，其次是**本地 Ollama**。OpenRouter 会将模型请求发送到外部服务。如果希望在本机完成推理，请选择 Ollama 和已安装的模型。

## 新功能

- **[语音](apps/docs/content/en/user-guide/features/voice-mode.md#desktop-voice-on-a-slow-connection)**。网络延迟时，Eva 会调整播放缓冲。兼容的远程网关可以使用 Opus。录音按当前配置文件分别保存。
- **[远程画面](apps/docs/content/en/user-guide/desktop.md#bot-screen-on-a-slow-connection)**。语音通话时，查看器会自动调整画质。两端都支持时可使用 H.264。
- **[文件传输](apps/docs/content/en/user-guide/desktop.md#downloading-large-files-and-backups)**。原生桌面客户端可以只重试下载中断的部分。兼容的网关之间传输备份时支持分块校验和 Zstandard 压缩。
- **FreeBSD 和 NetBSD**。每个配置文件可以单独注册 `rc.d` 服务，配置文件所有者可查看服务状态。在 BSD 上，`eva desktop` 会打开浏览器工作区。

## 安装

**已经在用 Hermes？** 安装 Eva 前，先停止网关，再运行 `hermes -p default backup -o "$HOME/before-eva.zip"` 创建完整备份。在同一台机器上可继续使用 `~/.hermes` 或 `HERMES_HOME` 指定的数据目录。迁移到其他机器或虚拟机时，请参阅[从 Hermes 迁移到 Eva](apps/docs/content/en/getting-started/migrate-from-hermes.md)。

FreeBSD 和 NetBSD 用户请先阅读 [BSD 原生安装指南](apps/docs/content/en/getting-started/installation.md#freebsd-and-netbsd)，了解系统依赖、`rc.d` 开机启动和可移植界面的构建方法。

在 Linux、macOS 或 WSL2 上安装 Git、Bash 和 curl，然后在仓库根目录运行以下命令。安装过程会保留当前分支。

```sh
(
  set -e
  for stage in prerequisites venv python-deps config products complete; do
    bash scripts/install.sh --dir "$PWD" --stage "$stage"
  done
)
export PATH="$HOME/.local/bin:$PATH"
```

## 开始使用

运行 `eva setup` 完成配置，输入 `eva` 开始对话。使用 `eva model` 切换模型，使用 `eva gateway setup` 接入消息平台。

```sh
eva --tui
eva dashboard
eva desktop
eva doctor
```

在专用主机上启用开机启动前，请先[配置服务账户](apps/docs/content/en/getting-started/installation.md#administer-a-linux-freebsd-or-netbsd-host)。Eva 继承该账户的权限。以 root 身份运行时，它能修改整个系统。

现有脚本可以继续使用 `hermes` 和 `hermes-acp` 命令。

[中文文档](apps/docs/content/zh-Hans/index.mdx) · [命令参考](apps/docs/content/en/reference/cli-commands.md) · [MIT 许可证](LICENSE)
