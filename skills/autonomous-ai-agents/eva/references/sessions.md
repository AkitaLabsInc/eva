# Sessions: inspecting activity and closing idle ones

Sessions live in `$HERMES_HOME/state.db` (table `sessions`). `ended_at IS NULL` = **open**; an
ended row is **closed**, and still resumable with its full history. `eva sessions delete` /
`prune` delete the transcript — never use delete when the user asked to **close** a session.

## 1. Inspect before touching anything

- **Open rows** (read-only):
  ```
  sqlite3 "$HERMES_HOME/state.db" "select id, source, title, message_count, started_at, ended_at from sessions where ended_at is null"
  ```
  `eva sessions list --all` shows the same rows to the user (including untitled, 0-message
  leftovers; `--all` adds non-conversation sources).
- **Active work** — the gateway control socket answers one-line JSON verbs on
  `$HERMES_HOME/gateway.sock` (open, send `{"protocol":1,"verb":"active-work","id":1}\n`,
  read one line, close): `active-work` → `active_work[]` (kind, session key, model,
  current_tool, elapsed) and `active_agents`; `status` → pid, gateway_state, code_sha.
  An unknown verb reply lists the supported verbs.
- **Leases / turn state**: `$HERMES_HOME/runtime/active_sessions.json` (one lease per live
  gateway-owned local session) and the `session_turn_leases` table in state.db (a held lease =
  a turn running right now).

A session with an open row but no `active-work` entry, no lease and no viewer is **idle**, not
active. The session you are talking to right now is `$HERMES_SESSION_ID` — never end it.

## 2. What the TUI's live feed shows

- `session.list` live scope returns only authority sessions that are *not* `closed_idle_unviewed`
  (idle, no subscriber, and the local target row's `ended_at` is null). The TUI status bar's
  "N live sessions" reads this feed; once a row is ended it drops out of live and shows as
  resumable.
- TUI session switcher (Ctrl+X): `^d` closes a live row and stamps end_reason `tui_close` — only
  for a row that view actually holds a subscription to. Ownerless rows restored at boot have no
  viewer, so the switcher cannot close them.
- Such orphaned open local rows are auto-closed by a boot-armed timer: `max(grace, 6h - idle)`
  with end_reason `startup_orphan_reap`; the pending close survives restarts.

## 3. Closing a session the user called idle (agent-side)

1. Confirm it is idle (step 1) and back the rows up to scratch (id, ended_at, end_reason, title,
   message_count, last_activity_at) so the change is reversible.
2. End via the session store API — not raw SQL — from the **checkout** code on the install venv's
   python:
   ```
   PYTHONPATH=<checkout>  <install venv>/bin/python close_script.py
   ```
   ```python
   from hermes_state import SessionDB     # warns deprecated, still works; opens the profile state.db
   db = SessionDB()
   db.end_session(sid, "tui_close")       # same stamp the TUI ^d close writes
   db.close()
   ```
   `PYTHONPATH=<checkout>` matters: the venv's editable install resolves top-level modules from the
   PM generation snapshot, which can lag the checkout (see `references/troubleshooting.md`).
3. Verify: `ended_at IS NULL` count is now 1 (the current session), the closed rows read
   `ended_at` set + `end_reason tui_close`, a fresh `active-work` call still shows only your
   turn, and `logs/errors.log` gained no new warnings. Report history untouched / still resumable
   via `/resume`.

An empty 0-message row (e.g. left behind by a TUI reconnect during an update) is safe to close
like any other; closing is cheaper than deleting and loses nothing.
