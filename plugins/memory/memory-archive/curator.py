#!/usr/bin/env python3
"""Weekly curator for the local archive memory (SQLite FTS5 at memories/archive.db).

Never deletes knowledge to save space: it merges duplicate notes (keeping the longest body and
the union of tags/usage), optimises the FTS index, and reports promotion candidates for the
pinned memory plus stale notes. Writes memories/archive-curator.md and prints a short summary.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

if __package__:
    from .archive_recall import script_home, similarity, tokens_for
else:
    from archive_recall import script_home, similarity, tokens_for


_NEAR = 0.90
PROMOTE_USES = 3
PROMOTE_DAYS = 30
STALE_DAYS = 30


def _stamp(at: int) -> str:
    return datetime.fromtimestamp(at, UTC).strftime("%Y-%m-%d")


def _merge(con: sqlite3.Connection, target: tuple, source: tuple, tables: set[str]) -> tuple:
    # target/source: (rowid, title, body, tags, sha, created_at, last_used, uses)
    body = source[2] if len(source[2]) > len(target[2]) else target[2]
    sha = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
    tags = " ".join(dict.fromkeys(f"{target[3]} {source[3]}".split()))[:200]
    merged = (target[0], target[1] or source[1], body, tags, sha, min(target[5], source[5]),
              max(target[6], source[6]), min(10000, target[7] + source[7]))
    con.execute(
        "UPDATE entries SET title = ?, body = ?, tags = ?, sha = ?, created_at = ?, last_used = ?, uses = ? "
        "WHERE rowid = ?", (*merged[1:], target[0]))
    if "keywords" in tables:
        con.execute("INSERT OR IGNORE INTO keywords SELECT ?, keyword, term FROM keywords WHERE note = ?",
                    (target[0], source[0]))
        con.execute("DELETE FROM keywords WHERE note = ?", (source[0],))
    if "vectors" in tables:
        if merged[1:3] != target[1:3]:
            con.execute("DELETE FROM vectors WHERE note = ?", (target[0],))
        if merged[1:3] == source[1:3]:
            con.execute("UPDATE OR IGNORE vectors SET note = ? WHERE note = ?", (target[0], source[0]))
        con.execute("DELETE FROM vectors WHERE note = ?", (source[0],))
    con.execute("DELETE FROM entries WHERE rowid = ?", (source[0],))
    return merged


def _cluster_near_duplicates(con: sqlite3.Connection, report: dict, notes: str, tables: set[str]) -> None:
    """Merge notes whose token sets are near-identical (token Jaccard >= _NEAR)."""
    rows = con.execute(f"{notes} ORDER BY rowid LIMIT 2001").fetchall()
    if len(rows) > 2000:
        return
    tokens = {row[0]: tokens_for(row[2]) for row in rows}
    consumed: set[int] = set()
    for i, left in enumerate(rows):
        if left[0] in consumed:
            continue
        for right in rows[i + 1:]:
            if right[0] in consumed:
                continue
            if similarity(tokens[left[0]], tokens[right[0]]) >= _NEAR:
                left = _merge(con, left, right, tables)
                consumed.add(right[0])
                report["merges"].append({"kept": left[0], "merged": right[0],
                                         "title": left[1] or right[1]})


def _report_promotions(con: sqlite3.Connection, report: dict, cols: str, home: Path, now: int) -> None:
    rows = con.execute(f"SELECT {cols} FROM entries ORDER BY uses DESC, last_used DESC").fetchall()
    pinned = ""
    try:
        pinned = (home / "memories" / "MEMORY.md").read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        pass
    for row in rows[:10]:
        report["top"].append({"id": row[0], "title": row[1], "uses": row[7]})
    for row in rows:
        recent = row[6] and now - row[6] <= PROMOTE_DAYS * 86400
        already = row[1] and row[1][:40] in pinned
        if row[7] >= PROMOTE_USES and recent and not already:
            report["promote"].append({"id": row[0], "title": row[1], "uses": row[7]})
        if row[7] == 0 and now - row[5] > STALE_DAYS * 86400:
            report["stale"] += 1


def _collect_inbox(home: Path, report: dict) -> None:
    inbox_path = home / "memories" / "archive-inbox.jsonl"
    if not inbox_path.exists():
        return
    for line in inbox_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and item.get("status", "pending") == "pending":
            report["inbox"].append({k: item.get(k) for k in
                                    ("id", "title", "kind", "slot", "reason", "proposed_at")})


def run(home: Path) -> dict:
    db = home / "memories" / "archive.db"
    report = {"at": int(time.time()), "db": str(db), "notes": 0, "chars": 0, "merges": [],
              "duplicates": [], "promote": [], "top": [], "stale": 0, "vacuumed": False,
              "inbox": []}
    _collect_inbox(home, report)
    if not db.exists():
        return report
    con = sqlite3.connect(str(db), timeout=10)
    try:
        cols = "rowid, title, body, tags, sha, created_at, last_used, uses"
        con.execute("BEGIN IMMEDIATE")
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        report["notes"], report["chars"] = con.execute(
            "SELECT count(*), coalesce(sum(length(body)), 0) FROM entries").fetchone()
        if not report["notes"]:
            return report

        # The same text can belong to different facts. Only free notes may merge.
        notes = f"SELECT {cols} FROM entries WHERE tags IS NOT 'library'"
        if "slots" in tables:
            notes += " AND rowid NOT IN (SELECT note FROM slots)"
        # Older archives may have blank or stale digests. Compare the text we already loaded.
        by_body: dict[str, tuple] = {}
        for row in con.execute(f"{notes} ORDER BY rowid").fetchall():
            body = row[2]
            if body and body in by_body:
                by_body[body] = _merge(con, by_body[body], row, tables)
                report["duplicates"].append(row[0])
            else:
                by_body[body] = row

        _cluster_near_duplicates(con, report, notes, tables)

        # 3. index maintenance
        con.execute("INSERT INTO entries(entries) VALUES('optimize')")
        if report["merges"] or report["duplicates"]:
            con.commit()
            con.execute("VACUUM")
            report["vacuumed"] = True
        con.commit()

        # 4. promote / report
        _report_promotions(con, report, cols, home, int(time.time()))
    finally:
        con.close()
    return report


def render(report: dict) -> str:
    if not report["notes"] and not report["inbox"]:
        return "# Archive memory curator\n\nNo archive notes yet.\n"
    lines = [f"# Archive memory curator · {datetime.fromtimestamp(report['at'], UTC).isoformat(timespec='seconds')}", "",
             f"- notes: {report['notes']} · chars: {report['chars']:,}",
             f"- exact duplicates merged: {len(report['duplicates'])}",
             f"- near-duplicates merged: {len(report['merges'])}",
             f"- promote candidates: {len(report['promote'])}",
             f"- unused >30d: {report['stale']}",
             f"- inbox proposals pending review: {len(report.get('inbox', []))}", ""]
    if report["merges"]:
        lines.append("## Merged")
        lines += [f"- [{m['kept']}] ← [{m['merged']}] {m['title']}" for m in report["merges"]]
        lines.append("")
    if report["promote"]:
        lines.append("## Promotion candidates (consider pinning in MEMORY.md)")
        lines += [f"- [{p['id']}] {p['title']} — recalled {p['uses']}×" for p in report["promote"]]
        lines.append("")
    if report.get("inbox"):
        lines.append("## Inbox (distill proposals — review, then archive_write to publish)")
        for item in report["inbox"][:10]:
            kind = item.get("kind") or "note"
            extra = f" slot={item['slot']}" if item.get("slot") else ""
            lines.append(f"- {kind}{extra}: {item.get('title') or '(untitled)'} [{item.get('id')}]")
        lines.append("")
    if report["top"]:
        lines.append("## Most recalled")
        lines += [f"- [{t['id']}] {t['title']} — {t['uses']}×" for t in report["top"][:5]]
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    home = script_home()
    report = run(home)
    text = render(report)
    out = home / "memories" / "archive-curator.md"
    if out.parent.exists():
        tmp = out.with_suffix(".md.tmp")
        tmp.write_text(text, encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(out)
    if "--json" in argv:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    if not report["notes"] and not report["inbox"]:
        print("Archive memory: empty — nothing to curate.")
        return 0
    summary = (f"Archive memory: {report['notes']} notes · {report['chars']:,} chars · "
               f"{len(report['duplicates']) + len(report['merges'])} merged · "
               f"{len(report['promote'])} promotion candidate(s) · {report['stale']} unused >30d"
               f" · {len(report.get('inbox', []))} inbox proposal(s)")
    print(summary)
    for p in report["promote"][:3]:
        print(f"  consider pinning [{p['id']}] {p['title']} (recalled {p['uses']}×)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
