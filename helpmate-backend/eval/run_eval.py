"""Scores Helpmate on a fixed question set.

Run the backend, then from helpmate-backend:
    python eval/run_eval.py                      # http://localhost:8000
    python eval/run_eval.py --base http://localhost:8000 --out eval/results

For every question it records whether the right agent answered, whether the answer
contains the expected facts, whether it cites a source from an expected website,
whether it avoids hedging ("I can't confirm"), and how long it took. It writes
results.json (every answer) and results.md (a summary table) next to --out.
"""
import argparse
import json
import re
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

HEDGES = re.compile(r"(i can't confirm|i cannot confirm|i can't tell you|i don't have (that|enough|information))", re.I)


def ask(base, question, timeout):
    body = json.dumps({"message": question}).encode()
    req = urllib.request.Request(base.rstrip("/") + "/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    return data, time.time() - t0


def score(item, data):
    answer = data.get("answer", "")
    low = answer.lower()
    any_terms, all_terms = item.get("any", []), item.get("all", [])
    facts = (not any_terms or any(t.lower() in low for t in any_terms)) and \
            all(t.lower() in low for t in all_terms)
    urls = [s.get("url", "") for s in data.get("sources", [])]
    if item.get("domain"):
        pattern = re.compile(item["domain"])
        sources = any(pattern.search(u) for u in urls)
    else:
        sources = True  # general CS explanations have no website to cite
    return {
        "agent": data.get("agent") == item.get("agent"),
        "facts": facts,
        "sources": sources,
        "no_hedge": not HEDGES.search(answer),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--questions", default=str(Path(__file__).with_name("questions.json")))
    ap.add_argument("--out", default=str(Path(__file__).with_name("results")))
    ap.add_argument("--timeout", type=float, default=90)
    args = ap.parse_args()

    items = json.load(open(args.questions))
    rows, by_cat = [], defaultdict(list)
    for i, item in enumerate(items, 1):
        try:
            data, secs = ask(args.base, item["q"], args.timeout)
            s = score(item, data)
            row = {"id": item["id"], "category": item["category"], "question": item["q"],
                   "answer": data.get("answer", ""), "agent": data.get("agent"),
                   "sources": [x.get("url") for x in data.get("sources", [])],
                   "seconds": round(secs, 2), **s, "pass": all(s.values())}
        except Exception as e:  # a failed call counts as a failed question
            row = {"id": item["id"], "category": item["category"], "question": item["q"],
                   "error": str(e), "seconds": 0, "agent": False, "facts": False,
                   "sources": False, "no_hedge": False, "pass": False}
        rows.append(row)
        by_cat[row["category"]].append(row)
        print(f"[{i}/{len(items)}] {'PASS' if row['pass'] else 'FAIL'}  {item['id']}  {row['seconds']}s")

    def pct(rs, k):
        return f"{100 * sum(1 for r in rs if r[k]) / len(rs):.0f}%"

    lines = ["| Category | Questions | Right agent | Facts present | Cited source | No hedging | All checks | Avg seconds |",
             "|---|---|---|---|---|---|---|---|"]
    for cat, rs in list(by_cat.items()) + [("**all**", rows)]:
        avg = sum(r["seconds"] for r in rs) / len(rs)
        lines.append(f"| {cat} | {len(rs)} | {pct(rs,'agent')} | {pct(rs,'facts')} | {pct(rs,'sources')} | "
                     f"{pct(rs,'no_hedge')} | {pct(rs,'pass')} | {avg:.1f} |")
    failed = [r for r in rows if not r["pass"]]
    if failed:
        lines += ["", "Questions that did not pass every check:", ""]
        for r in failed:
            bad = [k for k in ("agent", "facts", "sources", "no_hedge") if not r.get(k)]
            lines.append(f"- {r['id']}: {r['question']} (failed: {', '.join(bad)})")

    out = Path(args.out)
    out.with_suffix(".json").write_text(json.dumps(rows, indent=2))
    out.with_suffix(".md").write_text("\n".join(lines) + "\n")
    print("\n" + "\n".join(lines))


if __name__ == "__main__":
    main()
