---
title: "Sign in to your Eva host"
description: "Choose a sign-in method for a self-hosted Eva workspace."
---

# Sign in to your Eva host

For a remote Desktop connection, use the [remote backend guide](../user-guide/desktop.md#connecting-to-a-remote-backend).
For browser access, start with [Webapp authentication](../user-guide/features/webapp-auth.md).
Gateway access and model-provider credentials are separate.

## Your account

Configure a password using `eva webapp password` on the host, or configure
[self-hosted OIDC](../user-guide/features/webapp-auth.md#self-hosted-oidc).
The [owner policy](../user-guide/features/webapp-auth.md#one-owner-per-eva)
applies to everyone who connects to that gateway.

## Machines

Connect to the machine that holds your profiles. Check `eva profile list`
there before transferring any data. For a change of host, see
[Backups and transfer](../user-guide/backup-and-transfer.md).

## For machine operators [#for-gateway-operators]

Use a private listener or put the workspace behind HTTPS. Check proxy and
cookie settings before making the host reachable. Test sign-in and sign-out
from the intended client and verify that a signed-out browser cannot open a conversation.
