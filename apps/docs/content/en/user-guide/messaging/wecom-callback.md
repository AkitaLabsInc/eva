---
sidebar_position: 15
title: "WeCom Callback (Self-Built App)"
description: "Check plugin availability for an existing WeCom Callback (Self-Built App) integration."
---

# WeCom Callback (Self-Built App)

This integration needs a compatible `wecom` plugin. The previous distribution is unavailable in [Eva Market](../features/plugin-catalog.md). Use `eva plugins list` to check existing installations. Keep the profile’s settings if you plan to use a replacement.

## Check availability

```sh
eva plugins list
eva plugins info wecom
```

The first command shows installed copies in the current profile. The second
checks the catalog. If it returns no entry, a new install by name is unavailable.
Keep the existing profile and credentials. Verify an installed adapter with a
test account before switching a live bot.
