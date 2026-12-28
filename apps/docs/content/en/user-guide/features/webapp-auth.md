---
title: "Webapp Authentication"
description: "Configure local passwords, OIDC or a deployment session token for the Eva browser workspace."
---

# Webapp Authentication

The Webapp opens Eva Desktop in a browser. The gateway serves it on loopback by
default. Treat access to the workspace as access to the account running Eva.

## Quickstarts

For local use, open `eva webapp` on the host. Before enabling remote access, choose
one sign-in method on the gateway host and restart the gateway.

- Set a [username and password](#username-password) with `eva webapp password`.
- Use [self-hosted OIDC](#self-hosted-oidc) with your own identity provider.
- Configure a [deployment session token](#deployment-session-token) for a managed deployment.

## One owner per Eva [#one-owner-per-hermes]

The gateway serves the profiles attached to it. Use the gateway owner's profile
to configure access and keep separate owners on separate gateways.

## When the sign-in gate engages

A non-loopback listener needs an authentication method. Configure a trusted
HTTPS endpoint before connecting across a network. See
[public URLs and proxies](#public-url-and-trusted-proxies).

## Username and password [#username-password]

:::

When an isolated homelab or offline network cannot reach an external identity provider, the bundled `plugins/dashboard_auth/basic` plugin registers a `DashboardAuthProvider` named `basic` that authenticates with a **username and password**.

Sessions are HMAC-signed tokens minted by the server itself (no database, no external IdP). Password hashing uses stdlib `scrypt`. The signing key is bound to the configured username and password, so changing either immediately ends every existing session. Logging out revokes that session (and its renewals) via `dashboard_auth/basic-revoked-sessions.json` in the Eva home.

### Setting the password (`eva webapp password`)

```bash
# Interactive prompt (asks twice, never echoes the password)
eva webapp password --username admin

# Non-interactive (scripts, containers, secret mounts)
eva webapp password --username admin --password-stdin < /run/secrets/webapp_password
```

`eva webapp password` writes `username`, an scrypt `password_hash` (never plaintext), and a signing `secret` (if missing) under `dashboard.basic_auth` in `config.yaml`, and re-enables the bundled `basic` plugin if `plugins.disabled` lists it. Restart the gateway afterward (`eva gateway restart`) — the gateway reads credentials at startup, and starting with a new password invalidates all earlier sign-ins.

- `--username USERNAME` — username to sign in with (default: existing configured username, else `admin`). Spaces are refused.
- `--password-stdin` — read the password from the first line of stdin (must be a pipe or file, not a terminal; UTF-8, max 1024 bytes, non-empty).
- Add `-p <profile>` to configure a standalone agent's own gateway; agents multiplexed on the default gateway use the default home's sign-in (`eva -p default webapp password`).

See [CLI Reference → `eva webapp password`](../../reference/cli-commands.md#eva-webapp-password) for exit codes and `.env` override behavior.

### Configuration and environment overrides

Like other providers, `basic` reads `config.yaml` (canonical) with non-empty environment variables taking precedence. It activates only when `username` plus either `password_hash` (preferred) or `password` are set.

```yaml
dashboard:
  basic_auth:
    username: admin
    # Preferred — no plaintext at rest. Prefer `eva webapp password`, or compute with:
    #   python -c "from plugins.dashboard_auth.basic import hash_password; print(hash_password('PW'))"
    password_hash: "scrypt$16384$8$1$...$..."
    # Or plaintext (hashed in-memory at load; less safe at rest):
    # password: "s3cret"
    secret: "<32+ random bytes, base64 or hex>"  # token-signing key
    session_ttl_seconds: 43200                    # optional; access-token lifetime (default 12h)
```

| Env var | Overrides | Notes |
|---------|-----------|-------|
| `HERMES_DASHBOARD_BASIC_AUTH_USERNAME` | `dashboard.basic_auth.username` | Required to activate |
| `HERMES_DASHBOARD_BASIC_AUTH_PASSWORD_HASH` | `dashboard.basic_auth.password_hash` | Preferred (no plaintext at rest) |
| `HERMES_DASHBOARD_BASIC_AUTH_PASSWORD` | `dashboard.basic_auth.password` | Plaintext; **wins over a config `password_hash`** for env rotation |
| `HERMES_DASHBOARD_BASIC_AUTH_SECRET` | `dashboard.basic_auth.secret` | Token-signing key (32+ random bytes) |
| `HERMES_DASHBOARD_BASIC_AUTH_TTL_SECONDS` | `dashboard.basic_auth.session_ttl_seconds` | Access-token lifetime in seconds |

:::caution[Set an explicit `secret` for stable sessions]
When `secret` is empty, a random per-process key is generated, so **every session is logged out on restart**. `eva webapp password` generates and saves a persistent `secret` automatically; if configuring via env vars in Docker or systemd, set `HERMES_DASHBOARD_BASIC_AUTH_SECRET` to a real random value (e.g. `openssl rand -base64 32`) — never a literal unexpanded shell string.
:::

The `/auth/password-login` endpoint is rate-limited per client IP (default 10 attempts/minute → HTTP `429`) and returns a single generic `401 Invalid credentials` for both unknown users and wrong passwords, preventing username enumeration.

### Writing your own password provider

Any plugin can register a custom password provider (for LDAP bind, a credentials database, etc.): set `supports_password = True` on a `DashboardAuthProvider` subclass and implement `complete_password_login(*, username, password) -> Session` (raising `InvalidCredentialsError` on rejection or `ProviderError` when the backing store is unreachable). The OAuth `start_login` / `complete_login` methods can raise `NotImplementedError`. The framework handles the login form, cookies, refresh, and audit logging.

## Deployment session token [#deployment-session-token]

The bundled `plugins/dashboard_auth/session_token` plugin makes `HERMES_DASHBOARD_SESSION_TOKEN` a first-class gated-mode credential for secret-managed, token-only deployments (such as Nix/agenix provisioning `HERMES_DASHBOARD_SESSION_TOKEN=file:<path>` and Eva Desktop remote connections configured with **Session token** auth).

When `HERMES_DASHBOARD_SESSION_TOKEN` is provisioned, the provider registers automatically and constant-time-compares presented credentials on both REST (`X-Hermes-Session-Token` or `Authorization: Bearer`, with Bearer winning if both are sent; only this provider accepts `X-Hermes-Session-Token`) and WebSockets (`/api/ws?token=`). There is **no browser login flow**: `/login` displays a note explaining the token channel instead of sign-in buttons, and the provider is excluded from auto-SSO redirects.

:::warning[Treat the token like a password]
:::

To disable the session-token provider while keeping the env var internal-only (for example when authenticating the gate with OAuth or basic auth instead):

```yaml
dashboard:
  session_token_auth:
    enabled: false
```

Verify a token-gated Webapp:

```bash
curl -s http://<host>:9120/api/status | jq '.auth_required, .auth_providers'
# true
# ["session-token"]

curl -s -o /dev/null -w '%{http_code}\n' \
  -H "Authorization: Bearer $TOKEN" http://<host>:9120/api/auth/me
# 200
```

## Self-hosted OIDC [#self-hosted-oidc]


> **Authentik · Keycloak · Zitadel · Authelia · Auth0 · Okta · Google · …**

It auto-loads and registers itself only once configured.

### Configuration

Configure an **issuer** and a **client_id**. The plugin discovers `authorization_endpoint`, `token_endpoint`, and `jwks_uri` from `{issuer}/.well-known/openid-configuration`. Both **public PKCE clients** (no secret) and **confidential clients** (with `client_secret` layered on top of PKCE) are supported.

**`config.yaml`** (canonical):

```yaml
dashboard:
  oauth:
    provider: self-hosted
    self_hosted:
      issuer: "https://auth.example.com/application/o/hermes/"   # required
      client_id: "hermes-webapp"                                 # required
      scopes: "openid profile email"                             # optional (default)
      # client_secret: ""                                        # optional; prefer HERMES_DASHBOARD_OIDC_CLIENT_SECRET in .env
      id_token_leeway: 60                                        # optional; seconds of clock-skew tolerance
```

**Environment overrides** (non-empty env wins over `config.yaml`):

| Env var | Overrides | Notes |
|---------|-----------|-------|
| `HERMES_DASHBOARD_OIDC_ISSUER` | `dashboard.oauth.self_hosted.issuer` | OIDC issuer URL (required) |
| `HERMES_DASHBOARD_OIDC_CLIENT_ID` | `dashboard.oauth.self_hosted.client_id` | OIDC client ID (required) |
| `HERMES_DASHBOARD_OIDC_CLIENT_SECRET` | `dashboard.oauth.self_hosted.client_secret` | Optional secret for confidential clients (always layered on top of PKCE; keep in `.env` or secret store rather than `config.yaml`) |
| `HERMES_DASHBOARD_OIDC_SCOPES` | `dashboard.oauth.self_hosted.scopes` | Default: `openid profile email` |

In your IdP, register an Authorization Code + PKCE (`S256`) client and add `<webapp.public_url>/auth/callback` (or `http://<host>:<port>/auth/callback`) as an allowed redirect URI. Leave `client_secret` blank for a public client; when set, Eva authenticates at the token endpoint using `client_secret_post` if the IdP advertises it exclusively, otherwise HTTP Basic (RFC 6749 `2.3.1), while still sending PKCE.

### Claims verification

Every account your IdP admits acts as the machine owner ([one owner per Eva](#one-owner-per-hermes)). Restrict the application to your own account in the IdP (for example Okta app assignment, Microsoft Entra "Assignment required", or a single-user Google Workspace assignment). Eva warns at startup and in `eva doctor` whenever `self-hosted` is configured because it cannot inspect your IdP's assignment rules.

The plugin verifies the OIDC **ID token** (`RS256` / `ES256`) against the discovered `jwks_uri`, pinning `iss` and `aud` to your configured `issuer` and `client_id`. Time claims (`exp`/`nbf`/`iat`) allow `id_token_leeway` seconds of clock skew (default `60`; `0` for strict verification; invalid values fail closed to `0`). Claims map onto the session as:

| Session field | OIDC claim(s) |
|---------------|---------------|
| `user_id` | `sub` (required) |
| `email` | `email` |
| `display_name` | `name` → `preferred_username` → `nickname` → `email` |
| `org_id` | `org_id` / `organization`, else joined `groups` |

The access token is treated as opaque. Endpoint URLs must be HTTPS (loopback `http://` is permitted for local development IdPs), and the discovery document's `issuer` must match your configured issuer (a trailing-slash difference is tolerated). Refresh tokens, when issued by the IdP, drive silent re-auth via `refresh_token`, and logout calls RFC 7009 `revocation_endpoint` when advertised.

### Worked example: Keycloak

[Keycloak](https://www.keycloak.org/) runs as a single dev container with standard OIDC discovery, making it quick to test end-to-end with `eva webapp` on port `9120`.

**1. Start Keycloak with a pre-configured realm.** Save `realm-hermes.json`:

```json
{
  "realm": "hermes",
  "enabled": true,
  "clients": [
    {
      "clientId": "hermes-webapp",
      "name": "Eva Webapp",
      "enabled": true,
      "publicClient": true,
      "standardFlowEnabled": true,
      "protocol": "openid-connect",
      "redirectUris": ["http://localhost:9120/auth/callback"],
      "webOrigins": ["http://localhost:9120"],
      "attributes": { "pkce.code.challenge.method": "S256" }
    }
  ],
  "users": [
    {
      "username": "testuser",
      "enabled": true,
      "emailVerified": true,
      "email": "testuser@example.com",
      "firstName": "Test",
      "lastName": "User",
      "credentials": [
        { "type": "password", "value": "testpassword", "temporary": false }
      ]
    }
  ]
}
```

Start Keycloak 26+ importing that realm:

```bash
docker run --rm -p 8080:8080 \
  -e KC_BOOTSTRAP_ADMIN_USERNAME=admin \
  -e KC_BOOTSTRAP_ADMIN_PASSWORD=admin \
  -v "$PWD/realm-hermes.json:/opt/keycloak/data/import/realm-hermes.json:ro" \
  quay.io/keycloak/keycloak:26.0 \
  start-dev --import-realm
```

Discovery is now live at `http://localhost:8080/realms/hermes/.well-known/openid-configuration`.

**2. Configure the Webapp and start the gateway.** Loopback `http://` issuers are allowed for local testing (HTTPS is required for non-loopback issuers):

```bash
eva config set webapp.public_url http://localhost:9120
eva config set dashboard.oauth.provider self-hosted
eva config set dashboard.oauth.self_hosted.issuer http://localhost:8080/realms/hermes
eva config set dashboard.oauth.self_hosted.client_id hermes-webapp
eva webapp --host 0.0.0.0 --port 9120 --no-open
```

`webapp.public_url` tells the Webapp its callback URL is `http://localhost:9120/auth/callback` — matching the Keycloak client above — and `--host 0.0.0.0` restarts the gateway with the sign-in gate engaged.

**3. Sign in.** Open `http://localhost:9120/`, click **Sign in with Self-Hosted OIDC**, authenticate at Keycloak as `testuser` / `testpassword`, and return to the authenticated Webapp. `GET /api/auth/me` returns the verified session (`provider: self-hosted`, `email: testuser@example.com`).

> If you expose the Webapp on a different origin (e.g. `https://hermes.example.com`), update `webapp.public_url` and add `https://hermes.example.com/auth/callback` to **Valid redirect URIs** in Keycloak.

## Public URL and trusted proxies [#public-url-and-trusted-proxies]

:::important[Use `webapp.public_url` — not `HERMES_DASHBOARD_PUBLIC_URL`]
:::

For the standalone `eva dashboard`, a proxy that rewrites `Host` must set
`X-Forwarded-Host` (and `X-Forwarded-Proto` when terminating TLS) or you must configure
`dashboard.public_url` for [browser writes and sign-out](./web-dashboard.md#cookie-writes-behind-a-reverse-proxy).

When `webapp.public_url` is set:

- **Callback URL:** OAuth redirects use `<webapp.public_url>/auth/callback` verbatim (ignoring `X-Forwarded-Prefix`, so path prefixes baked into `webapp.public_url` are never doubled).
- **Host / Origin guard:** The exact hostname (and port, if non-default) in `webapp.public_url` is added to the HTTP `Host` and WebSocket `Origin` allowlist. Wildcards and suffix matches are never accepted, preserving DNS-rebinding protection.
- **Auth gate always engages for non-loopback public hosts:** Even when `webapp.host` stays on `127.0.0.1` (for a reverse proxy on the same machine), a non-loopback `webapp.public_url` turns on the sign-in gate and refuses to start without a configured auth provider.
- **Canonical host redirect:** If a user begins `/auth/login` or `/auth/native/authorize` on an alias hostname, Eva redirects to the same sign-in path on the `webapp.public_url` host so cookies land on the callback host.
- **Validation:** `webapp.public_url` must be a valid `http://` or `https://` URL with no embedded credentials, query string, or fragment; invalid values keep the Webapp listener off.

### `dashboard.trusted_proxies`

The Webapp listener reads `dashboard.trusted_proxies` in `config.yaml`:

```yaml
webapp:
  enabled: true
  host: 0.0.0.0
  port: 9120
  public_url: "https://hermes.example.com"

dashboard:
  trusted_proxies:
    - "172.20.0.5"        # exact proxy IP
    # Or a bounded CIDR for a dedicated proxy-only network:
    # - "172.20.0.0/24"
```

- **Loopback proxies are trusted automatically.** If nginx, Caddy, or Tailscale Serve runs on the same machine and proxies to `http://127.0.0.1:9120`, you do not need to list `127.0.0.1` in `trusted_proxies`.
- **Proxies in another container or host** must be listed explicitly by exact IP or a bounded CIDR for a dedicated proxy network. Eva rejects `*`, `0.0.0.0/0`, and `::/0`.
- Only trusted peers may supply `X-Forwarded-Proto` (which controls the `Secure` flag on session and PKCE cookies) and `X-Forwarded-For` (used for password-login rate limits, native sign-in caps, and auth audit log IPs). Without a trusted-proxy entry, clients behind that proxy share the proxy's rate-limit bucket and audit entries log the proxy IP.

## Cookies set

| Name | Lifetime | Notes |
|------|----------|-------|
| `hermes_session_at` | Token TTL (12h default for basic) | `HttpOnly`, `SameSite=Lax`, `Secure` when HTTPS |
| `hermes_session_pkce` | 10 min | `HttpOnly`; holds PKCE verifier and provider hint during login round trip. `SameSite=None; Secure` over HTTPS (required to survive cross-site IdP redirects in Chromium); `SameSite=Lax` on loopback HTTP |
| `hermes_session_rt` | Refresh token TTL | `HttpOnly`, `SameSite=Lax`, `Secure` when HTTPS; omitted when the provider does not issue a refresh token |

All cookies use `Path=/`. The `Secure` flag is enabled whenever the Webapp is reached over HTTPS (including `X-Forwarded-Proto: https` from a loopback or `trusted_proxies` TLS terminator).

## Logout

- **Single browser:** sign out from the Webapp UI (`POST /auth/logout`), which clears the session cookies and redirects to `/login` (and calls the provider's revocation hook when supported).
- **Every browser at once:** run `eva webapp --sign-out` on the host. It closes active Webapp sockets (including Agent Screen viewers), revokes one-use loopback links, and forces every browser logged in through the sign-in gate to sign in again. Native Eva apps (Desktop / mobile) that signed in on their own stay signed in.

## Audit log

Every login start, success, failure, session-verify failure, and `peer_control` action is written as a JSON line to `$HERMES_HOME/logs/dashboard-auth.log`. Sensitive fields (`access_token`, `refresh_token`, `code`, `code_verifier`, `state`, `Authorization` header) are redacted before writing.

## Custom providers [#custom-providers]

To plug in a custom OAuth, OIDC, or password identity provider, write an Eva plugin that registers a `DashboardAuthProvider`:

```python
# ~/.hermes/plugins/dashboard-auth-myidp/__init__.py
from hermes_cli.dashboard_auth import DashboardAuthProvider, Session, LoginStart

class MyIdPProvider(DashboardAuthProvider):
    name = "myidp"
    display_name = "My Identity Provider"

    def start_login(self, *, redirect_uri): ...
    def complete_login(self, *, code, state, code_verifier, redirect_uri): ...
    def verify_session(self, *, access_token): ...
    def refresh_session(self, *, refresh_token): ...
    def revoke_session(self, *, refresh_token): ...

def register(ctx):
    ctx.register_dashboard_auth_provider(MyIdPProvider())
```

Multiple providers can be registered side by side; `/login` lists all of them so the user can choose.

Eva reads your provider's `name` once, when it registers the provider. It must be a non-empty string, and that string stays the provider's name for as long as it is registered, even if `name` later answers something else:

- `/login`, `/api/auth/providers` and `/api/status` show it, and sign-in dispatches on it.
- The sign-in round trip returns to the provider that started it. Eva writes the provider name, the post-login target and the native-app handle into its PKCE cookie itself; the same fields in your `start_login` payload are ignored.
- The `provider` of every `Session` (and `TokenPrincipal`) Eva accepts from your provider is set to that name, so the session cookie, the native app's token response, the audit log and later verification and refresh all name it. Eva does this by copying the object with `dataclasses.replace`, so return a `Session` or `TokenPrincipal` itself; a subclass works only if its constructor accepts every dataclass field as a keyword.
- If the name is not a string, the provider is ignored with a warning. The rest of your plugin still loads.

Important provider hooks and flags:

- **Logout & refresh replay:** Override `revoke_access_session(access_token=...)` when access tokens can outlive refresh tokens (logout passes the access-token cookie too). Set `refresh_reuse_detection = False` when a used refresh token stays valid, so the gate's 30-second refresh replay cache never serves a rotation revoked by logout.
- **Native-app bearer isolation:** Behind the Webapp sign-in gate, a standalone bearer token (`Authorization: Bearer` or WebSocket `?token=`) is accepted only when no browser login on that listener could hold it, preventing cookie tokens from bypassing `eva webapp --sign-out`. Three classes qualify: tokens minted by that listener's `/auth/native/*` flow, the deployment session token (`HERMES_DASHBOARD_SESSION_TOKEN` while `session-token` is enabled), and tokens issued directly by an IdP to a native app. For the last case, override `issued_to_native_app(token=...) -> bool` (only that same provider's `verify_session` may then accept the token; `/auth/native/refresh` refuses it; exceptions fail closed to `False`). The bundled Nous provider returns `True` for Portal machine passes (`hdk_` Desktop, `hmb_` mobile, or `act` claim derived from an Eva install login) matching its portal URL and `client_id`, and `False` for browser (`acg_`) tokens.
- **Single-account declaration:** Set `single_account = True` only when the provider itself can never admit more than one account. Left unset, Eva surfaces the multi-account owner warning at startup, in `eva doctor`, and in Desktop's **Web Access** pane ([one owner per Eva](#one-owner-per-hermes)).
- **Issuer id:** Override the read-only `issuer_id` property to return the public identifier of your registration with the identity issuer (an OAuth client id); the default is `None`. A direct local `GET /api/status` reports it under `auth_provider_issuers` (a property that raises reports `null`), so it must never be a secret.

## Non-interactive (bearer-token) auth

Alongside interactive login, `DashboardAuthProvider` supports **non-interactive, service-to-service** endpoints via `supports_token = True` and `verify_token(token=...)`. On a valid `Authorization: Bearer <token>`, a `TokenPrincipal` is attached at `request.state.token_principal` for the endpoints that provider marks token-authable — no cookie, redirect, or refresh.

The bundled **drain** provider (`plugins/dashboard_auth/drain`) uses this mechanism: `HERMES_DASHBOARD_DRAIN_SECRET` enables constant-time bearer auth for `/api/gateway/drain`. It fails closed if the secret is shorter than the entropy minimum (< 256 bits) and is a no-op when unset. Tuning knobs (`scope`, `min_secret_chars`) live under `dashboard.drain_auth` in `config.yaml`.

## Peer passes (`/api/peer`)

A provider can accept **peer passes** (`supports_peer_pass = True` + `verify_peer_pass(token=...)`): short-lived tokens minted for one agent that let another Eva agent call this agent's API server through the gateway listener without holding `API_SERVER_KEY`:

- `/api/peer/<path>` forwards to the gateway API server on loopback and attaches the API server key; `/api/peer/p/<profile>/<path>` targets a specific agent (matching the API server's `/p/<profile>/` naming, where `eva` is the default agent unless an agent has that name).
- Permissions are scoped per route:
  - `agents:message` covers what `eva peer` uses in the agent's Bot Chat only (health, capabilities, finding/creating/reading Bot Chat, plain/streaming turns, and runs). Turns execute with the agent's tools (terminal included), so a messaging pass lets its holder ask the agent to perform tasks, while overriding model, system prompt, or history requires `agents:control`.
  - `agents:control` includes messaging in any session plus run approvals, clarify/steer/resolve-unknown, session listing/fork/messages/model/rename/delete, scheduled jobs (which keep running after the pass expires), models/skills/toolsets, and chat completions/responses. Only `agents:control` may set or receive `X-Hermes-Session-Key`.
  - `agents:files` covers `/api/peer/files` only, and `agents:control` does not include it. Paths are relative to the agent's workspace: `GET files/<path>` downloads a file or lists a directory, and `POST` uploads one (multipart field `file`, up to 100 MB). Credential file names such as `.env` and `config.yaml` are refused. The agent may run or follow what is uploaded, so give this permission only to callers you trust with the agent.
- Every chat turn and run is attributed to the verified pass holder regardless of the request body.
- Non-allowlisted paths (including `/api/cron/fire`, platform event intake, RoomLink grants, and `/health/detailed`) are never forwarded.
- A sleeping or restarting gateway returns `503` with `Retry-After`; a request dropped after receipt returns `502 peer_gateway_dropped` with no retry hint.
- Peer passes are verified independently of `verify_token` and interactive sessions: a peer pass never authorizes other token routes or opens a Webapp session.
- `GET /api/status` advertises `peer_access` (`0` when no registered provider accepts peer passes). Issuers should mint passes only for agents reporting `peer_access >= 1`, or `>= 2` for `agents:files`.
- Control actions log `peer_control` events, and file requests `peer_file` events, to `logs/dashboard-auth.log` and record `peer_principal` on created jobs.


## Verifying the gate

Check the running gateway and Webapp listener status:

```bash
eva webapp --status
```

Probe the public `/api/status` endpoint from any reachable machine to confirm the gate is active and lists the expected provider(s):

```bash
curl -s http://<host>:9120/api/status | jq '.auth_required, .auth_providers'
# true
# ["basic"]     # or ["self-hosted"], ["session-token"]
```

- `auth_required: true` and your provider in `auth_providers` → the gate is active and ready.
- `auth_required: false` → the Webapp is bound to loopback with no `webapp.public_url`.
- `eva webapp --status` reports the Webapp is off → read the printed reason (missing auth provider, invalid `webapp.public_url`, or port conflict), fix it, and run `eva gateway restart`.

On the machine itself, a direct request to a loopback address (`127.0.0.1`, `localhost` or `[::1]`) with no forwarding headers also gets two read-only fields, so a local supervisor (for example one that runs a tunnel in front of the Webapp) can check the live listener without signing in:

```bash
curl -s http://127.0.0.1:9120/api/status | jq '.bound_host, .auth_provider_issuers'
# "127.0.0.1"
# {}
```

- `bound_host`: the address this listener bound (`webapp.host`, or the dashboard's `--host`).
- `auth_provider_issuers`: each provider's registered name (the key sign-in dispatches on, not whatever its `name` reports later) mapped to its public client id: the effective one for `nous` (the Webapp's own registration, then `HERMES_DASHBOARD_OAUTH_CLIENT_ID`, then `dashboard.oauth.client_id`), the configured one for `self-hosted`, and `null` for providers that have none. Its keys are exactly the `auth_providers` list, in the same order: both come from one read of the registry.

Neither field is a secret. Both are left out unless the request is a direct local connection: a loopback socket peer, exactly one `Host` header naming a loopback address, and none of the headers a proxy adds when it relays a request (`Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Forwarded-Port`, `X-Forwarded-Server`, `X-Forwarded-Prefix`, `X-Real-IP`, `CF-Connecting-IP`, `CF-Ray`, `True-Client-IP`, `Via`). So a request from another machine, a tunnel on the same machine that forwards the public hostname as Host, and a same-machine proxy that rewrites Host to `localhost` but adds forwarding headers never see them.

This check proves a direct local connection, not that the caller is on this machine. A same-machine relay that presents Host as `localhost` and adds no forwarding header looks exactly like a local client, so its remote callers would see both fields. Plain TCP forwarding (`ssh -L`, `socat`) is like that out of the box; an HTTP proxy is like that when it rewrites Host and strips forwarding headers. That is acceptable only because neither value is secret; don't expose the listener that way, and never return a secret from a provider's `issuer_id`.

After signing in through the browser (or with a token), `GET /api/auth/me` returns the verified session identity and provider name.
