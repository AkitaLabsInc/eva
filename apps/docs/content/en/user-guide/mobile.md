---
title: "Use Eva on your phone"
description: "Connect a mobile browser to your own Eva gateway."
---

# Use Eva on your phone

Use a mobile browser to open the same Eva workspace you use on a computer.
The gateway runs on your host. Your conversations, files and tools stay on that host.

![Eva on a phone — chat view with the composer and model controls](/img/webapp/mobile-chat.png)

![Eva on a phone — navigation drawer with chats and rail destinations](/img/webapp/mobile-drawer.png)

![Eva on a phone — Eva Market with first-party apps and the developer card](/img/webapp/mobile-market.png)

## Prepare the host

1. Check the installed version and gateway with `eva --version` and `eva gateway status`.
2. Set a password with `eva webapp password`. Follow [Webapp authentication](./features/webapp-auth.md)
   to configure access. Plan a gateway restart if the settings require one.
3. Open the web workspace locally before connecting a second device.
   See [Web dashboard](./features/web-dashboard.md) for the difference between the two interfaces.

## Connect a phone

Use a private network or a trusted HTTPS reverse proxy. Open the configured
address in your browser, sign in and bookmark the page. On a phone, `localhost`
points to the phone itself. Use your gateway’s reachable host name.

Anyone who signs in can use the gateway account's host permissions. Keep the
listener private, protect the phone with a screen lock and sign out on shared devices.

## Troubleshooting

If the page loads but chat does not connect, check that your proxy forwards
WebSocket traffic. For sign-in loops, review the
[public URL and trusted proxy settings](./features/webapp-auth.md#public-url-and-trusted-proxies).
If you lose the phone, revoke its session and review access to the gateway.
