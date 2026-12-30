---
sidebar_position: 8
title: Backup and transfer
description: Save a private backup and restore Eva on a host you control.
---

# Backup and transfer

To move an existing Hermes installation, start with [Migrate from Hermes to Eva](../getting-started/migrate-from-hermes.md).
For an existing Eva installation, use the same backup format on both hosts.

## Back up

Close clients and stop jobs that could update your data. Choose a private
destination with space for your profiles, attached files and conversations.
Use **Back up** in Settings if available or run the following command.

```sh
umask 077
eva -p default backup -o "$HOME/eva-backup.zip"
```

The archive can contain credentials. Check the reported exclusions and keep
a separate copy of any local models and tools you need on the new host.

## Move to another machine [#transfer-to-hermes-cloud]

Transfer the ZIP privately to the new host, install Eva and check the data
directory with `eva -p default config path`. Back up anything already there.
Import can overwrite matching files, including the conversation database.

## From the command line

```sh
eva -p default import "$HOME/eva-backup.zip"
eva profile list
eva -p default sessions list
eva -p default cron list
```

Check [each profile](../getting-started/migrate-from-hermes.md#verify-your-profiles)
and update any paths or local provider addresses that changed.
Keep the original gateway stopped while you test the new one, so only one
host handles messages and scheduled jobs.

### Replacing a hosted installation [#replacing-the-whole-cloud-agent]

For a VM, check the service account, profile root and service definitions on
the destination before starting the gateway. The host's network and service
manager configuration are separate from your Eva backup.
