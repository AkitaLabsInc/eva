#!/usr/bin/env python3
"""Recall eval for the local archive memory (read-only).

Asks a fixed question set against memories/archive.db using the same FTS query, ranking boost
and fetch budget as the memory-archive provider, and scores:
  - search hit rate at rank 1 and 5, MRR
  - prefetch hit rate (top 3, what a turn actually injects)
  - control questions (must return nothing)
  - per-query latency
Writes memories/memory-eval.md, memories/memory-eval-history.jsonl and prints a summary.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

_STOP = frozenset("""
a about above after again against all am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further had has
have having he her here hers him his how i if in into is it its itself me more most my no nor
not of off on once only or other our out over own same she should so some such than that the
their them then there these they this those through to too under until up very was we were what
when where which while who whom why with would you your yours should know want please tell say
ask need help thing things something anything maybe really actually just like get got make
""".split())
_WORD = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]{1,}")
RECENT_USED_BOOST = 0.4
USE_BOOST = 0.05
KEYWORD_BOOST = 0.5
TRUST_BOOST = 0.2
DEFAULT_TRUST = 0.5
RECENT_DAYS = 7
SEARCH_LIMIT = 5
PREFETCH_HITS = 3


def _terms(text: str, limit: int = 12) -> list[str]:
    words: list[str] = []
    for word in _WORD.findall((text or "").lower()):
        word = word.strip("._+-")
        if len(word) < 3 or word in _STOP or word in words:
            continue
        words.append(word[:64])
        if len(words) >= limit:
            break
    return words


def _fts_query(text: str) -> str:
    return " OR ".join(f'"{term}"' for term in _terms(text))


def _ranked(con: sqlite3.Connection, question: str, limit: int) -> list[tuple]:
    terms = _terms(question)
    fts = _fts_query(question)
    if not fts:
        return []
    now = int(time.time())
    rows = con.execute(
        "SELECT rowid, title, uses, last_used, bm25(entries, 2.5, 1.0, 1.5, 0, 0, 0, 0) FROM entries "
        "WHERE entries MATCH ? ORDER BY rank LIMIT ?", (fts, max(limit * 4, 20))).fetchall()
    candidates: dict[int, list] = {row[0]: list(row) for row in rows}
    best_base = min((row[4] for row in rows), default=-1.0)
    try:
        marks = ",".join("?" for _ in terms)
        keyword_rows = con.execute(
            f"SELECT note, COUNT(*) FROM keywords WHERE term IN ({marks}) "
            "GROUP BY note ORDER BY 2 DESC LIMIT 50", terms).fetchall()
    except sqlite3.Error:
        keyword_rows = []
    for note, matches in keyword_rows:
        if note in candidates:
            candidates[note][4] -= KEYWORD_BOOST + 0.05 * (int(matches) - 1)
            continue
        base = con.execute("SELECT rowid, title, uses, last_used FROM entries WHERE rowid = ?", (note,)).fetchone()
        if not base:
            continue
        candidates[note] = [base[0], base[1], base[2], base[3],
                            best_base - KEYWORD_BOOST - 0.05 * (int(matches) - 1)]
    try:
        trust_map = dict(con.execute(
            "SELECT s.note, f.trust FROM slots s JOIN facts f ON f.slot = s.slot AND f.valid_to IS NULL"
        ).fetchall())
    except sqlite3.Error:
        trust_map = {}

    def rank(row: list) -> float:
        recency = RECENT_USED_BOOST if row[3] and now - row[3] <= RECENT_DAYS * 86400 else 0.0
        trust = trust_map.get(row[0], DEFAULT_TRUST)
        trust_boost = TRUST_BOOST * (trust - DEFAULT_TRUST) if trust > DEFAULT_TRUST else 0.0
        return row[4] - min(row[2], 10) * USE_BOOST - recency - trust_boost

    return [tuple(row) for row in sorted(candidates.values(), key=rank)[:limit]]


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    home = Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes"))
    db = home / "memories" / "archive.db"
    candidates = [home / "scripts" / "memory_eval_set.json", Path(__file__).with_name("eval_set.json")]
    qfile = next((c for c in candidates if c.exists()), candidates[-1])
    if not qfile.exists():
        print("Memory eval: question set missing.")
        return 1
    questions = json.loads(qfile.read_text(encoding="utf-8-sig"))["questions"]
    if not db.exists():
        print("Memory eval: archive.db missing — nothing to evaluate.")
        return 1
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    results = []
    latencies = []
    for item in questions:
        started = time.perf_counter()
        top5 = _ranked(con, item["q"], SEARCH_LIMIT)
        elapsed = round((time.perf_counter() - started) * 1000, 3)
        latencies.append(elapsed)
        entry = {"q": item["q"], "category": item.get("category", ""), "ms": elapsed}
        if item.get("control"):
            hits = [row[0] for row in top5]
            entry.update(control=True, passed=not hits, hits=hits)
        else:
            needle = item["expect_title"].lower()
            ids = [row[0] for row in top5]
            titles = [str(row[1] or "").lower() for row in top5]
            rank = next((i + 1 for i, title in enumerate(titles) if needle in title), None)
            entry.update(expected=item["expect_title"], rank=rank, hits=ids,
                         search_at5=rank is not None and rank <= 5,
                         search_at1=rank == 1,
                         prefetch_at3=rank is not None and rank <= PREFETCH_HITS)
        results.append(entry)
    con.close()

    positives = [r for r in results if not r.get("control")]
    controls = [r for r in results if r.get("control")]
    at1 = sum(1 for r in positives if r.get("search_at1"))
    at5 = sum(1 for r in positives if r.get("search_at5"))
    pre = sum(1 for r in positives if r.get("prefetch_at3"))
    ranks: list[int] = []
    for r in positives:
        rank = r.get("rank")
        if isinstance(rank, int) and not isinstance(rank, bool):
            ranks.append(rank)
    mrr = statistics.mean(1.0 / rank for rank in ranks) if ranks else 0.0
    clean = sum(1 for r in controls if r.get("passed"))
    misses = [r for r in positives if not r.get("search_at5")]
    false_controls = [r for r in controls if not r.get("passed")]
    at = int(time.time())

    report = {
        "at": at, "positives": len(positives), "controls": len(controls),
        "search_at1": at1, "search_at5": at5, "prefetch_at3": pre,
        "mrr": round(mrr, 4), "controls_clean": clean,
        "avg_ms": round(statistics.mean(latencies), 3) if latencies else 0.0,
        "p95_ms": round(sorted(latencies)[int(len(latencies) * 0.95) - 1], 3) if latencies else 0.0,
        "misses": [{"q": r["q"], "expected": r.get("expected")} for r in misses],
        "false_controls": [{"q": r["q"]} for r in false_controls],
        "results": results,
    }

    outdir = home / "memories"
    (outdir / "memory-eval-history.jsonl").open("a", encoding="utf-8").write(json.dumps(
        {k: report[k] for k in ("at", "positives", "search_at1", "search_at5",
                                "prefetch_at3", "mrr", "controls_clean", "avg_ms")}) + "\n")
    md = [f"# Memory eval · {datetime.fromtimestamp(at, UTC).isoformat(timespec='seconds')}", "",
          f"- positives: {len(positives)} · search@5 {at5}/{len(positives)} · search@1 {at1}/{len(positives)}"
          f" · prefetch@3 {pre}/{len(positives)} · MRR {report['mrr']}",
          f"- controls clean: {clean}/{len(controls)} · latency avg {report['avg_ms']} ms"
          f" · p95 {report['p95_ms']} ms", ""]
    if misses:
        md += ["## Misses"] + [f"- [{r['category']}] {r['q']} (expected: {r.get('expected')})" for r in misses] + [""]
    if false_controls:
        md += ["## Control false positives"] + [f"- {r['q']}" for r in false_controls] + [""]
    md += ["## Results", "", "| Cat | Question | Rank | ms |", "| --- | --- | --- | --- |"]
    for r in results:
        mark = "—" if r.get("control") else (str(r["rank"]) if r.get("rank") else "MISS")
        if r.get("control"):
            mark = "clean" if r["passed"] else "FALSE-HIT"
        md.append(f"| {r['category']} | {r['q']} | {mark} | {r['ms']} |")
    report_text = "\n".join(md) + "\n"
    tmp = outdir / ".memory-eval.md.tmp"
    tmp.write_text(report_text, encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(outdir / "memory-eval.md")

    if "--json" in argv:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    print(f"Memory eval: {at5}/{len(positives)} search@5 · {at1}/{len(positives)} search@1 · "
          f"{pre}/{len(positives)} prefetch@3 · MRR {report['mrr']} · "
          f"controls clean {clean}/{len(controls)} · avg {report['avg_ms']} ms")
    for miss in misses[:5]:
        print(f"  MISS: {miss['q']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
