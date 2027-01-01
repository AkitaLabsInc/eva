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
import math
import os
import sqlite3
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

if __package__:
    from .archive_recall import DEFAULT_SEARCH_LIMIT, pack_cards, ranked, terms_for
else:  # EvaOS also installs this script and its sibling outside the package.
    from archive_recall import DEFAULT_SEARCH_LIMIT, pack_cards, ranked, terms_for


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
    con = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    con.execute("BEGIN")
    legacy = not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'facts'").fetchone()
    results = []
    latencies = []
    for item in questions:
        started = time.perf_counter()
        top5 = ranked(con, terms_for(item["q"]), DEFAULT_SEARCH_LIMIT, legacy=legacy)
        elapsed = round((time.perf_counter() - started) * 1000, 3)
        latencies.append(elapsed)
        entry = {"q": item["q"], "category": item.get("category", ""), "ms": elapsed}
        if item.get("control"):
            hits = [row["id"] for row in top5]
            entry.update(control=True, passed=not hits, hits=hits)
        else:
            needle = item["expect_title"].lower()
            ids = [row["id"] for row in top5]
            titles = [str(row["title"] or "").lower() for row in top5]
            rank = next((i + 1 for i, title in enumerate(titles) if needle in title), None)
            _, visible = pack_cards(top5)
            entry.update(expected=item["expect_title"], rank=rank, hits=ids,
                         search_at5=rank is not None and rank <= 5,
                         search_at1=rank == 1,
                         prefetch_at3=rank is not None and rank <= visible)
        results.append(entry)
    con.close()

    positives = [r for r in results if not r.get("control")]
    controls = [r for r in results if r.get("control")]
    at1 = sum(1 for r in positives if r.get("search_at1"))
    at5 = sum(1 for r in positives if r.get("search_at5"))
    pre = sum(1 for r in positives if r.get("prefetch_at3"))
    # Misses carry zero reciprocal rank, including when no question hit.
    ranks = [r["rank"] for r in positives]
    mrr = statistics.mean(1.0 / rank if isinstance(rank, int) and rank else 0.0
                          for rank in ranks) if ranks else 0.0
    clean = sum(1 for r in controls if r.get("passed"))
    misses = [r for r in positives if not r.get("search_at5")]
    false_controls = [r for r in controls if not r.get("passed")]
    at = int(time.time())

    report = {
        "at": at, "positives": len(positives), "controls": len(controls),
        "search_at1": at1, "search_at5": at5, "prefetch_at3": pre,
        "mrr": round(mrr, 4), "controls_clean": clean,
        "avg_ms": round(statistics.mean(latencies), 3) if latencies else 0.0,
        "p95_ms": round(sorted(latencies)[math.ceil(len(latencies) * 0.95) - 1], 3) if latencies else 0.0,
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
