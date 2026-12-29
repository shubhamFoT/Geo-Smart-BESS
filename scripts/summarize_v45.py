"""Summarize profile_v45 JSONL streams."""
from collections import defaultdict
from math import ceil
from statistics import median
import json
from pathlib import Path

root = Path("reports/v4_5")


def read(name):
    results = defaultdict(list)
    for label, seconds, rss in map(json.loads, (root / (name + ".jsonl")).read_text().splitlines()):
        results[label].append((seconds * 1000, rss))
    return results


def cell(items):
    times, memory = zip(*items)
    p95 = sorted(times)[ceil(.95*len(times))-1]
    return f"{median(times):.3f} / {p95:.3f} | {median(memory):.1f}"


before, after = read("before"), read("after")
print("| Stage | n | Before ms | MiB | After ms | MiB |")
print("|---|---:|---:|---:|---:|---:|")
for name, rows in before.items():
    assert len(rows) == len(after[name]) == (30 if name == "warm" else 3)
    print(f"| {name} | {len(rows)} | {cell(rows)} | {cell(after[name])} |")
