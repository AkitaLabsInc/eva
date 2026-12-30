---
title: "Use Eva from Android"
description: "Connect to your own Eva host with a browser or Termux."
---

# Use Eva from Android

Use the [browser workspace](../user-guide/mobile.md) or connect to an
[installed Eva host](./installation.md) over SSH. Eva does not publish a
Termux APT feed. The Bash installer targets the host operating system.

## Install

In Termux, install the SSH client and connect to your own account on the host.
Replace `operator@eva-host` with the account and host you use.

```sh
pkg install openssh
ssh operator@eva-host
eva --version
eva
```

## Files and updates

Run `eva update --check` on the host. [Update Eva](./updating.md) there.
Your profiles and conversation history stay on the host.

## Gateway

A gateway running as a host service can continue handling messages after
the phone disconnects. Check it with `eva gateway status`.

## Troubleshooting

If you cannot reach the host, check its private network address and SSH access first.
If the connection succeeds but the command is missing, check `command -v eva`
and the remote account’s PATH.
