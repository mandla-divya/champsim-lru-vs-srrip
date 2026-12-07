#!/usr/bin/env python3
"""Summarize ChampSim result files into a markdown table.

Reads files named <policy>_<workload>.txt (policy is one of lru, srrip, drrip,
ship, random) from the given folder(s) or file(s), pulls IPC, cycles and the
LLC counters from the Region of Interest section, and prints one table per
workload with changes relative to the baseline policy.

Usage:
    python3 scripts/summarize.py results/
    python3 scripts/summarize.py results/ --baseline lru
"""
import argparse
import os
import re
import sys
from collections import defaultdict

POLICIES = ("lru", "srrip", "drrip", "ship", "random")
NAME_RE = re.compile(r"^(%s)_(.+)\.txt$" % "|".join(POLICIES))
IPC_RE = re.compile(r"CPU 0 cumulative IPC: ([\d.]+) instructions: (\d+) cycles: (\d+)\s*$", re.M)
LLC_RE = re.compile(r"cpu0->LLC (TOTAL|LOAD|RFO|WRITE|TRANSLATION)\s+ACCESS:\s+(\d+) HIT:\s+(\d+) MISS:\s+(\d+)")


def parse(path):
    text = open(path, errors="replace").read()
    roi = text.split("Region of Interest Statistics", 1)
    if len(roi) < 2:
        return None  # run not finished
    roi = roi[1]
    m = IPC_RE.search(roi)
    if not m:
        return None
    r = {"ipc": float(m.group(1)), "instr": int(m.group(2)), "cycles": int(m.group(3))}
    for kind, acc, hit, miss in LLC_RE.findall(roi):
        r[kind] = (int(acc), int(hit), int(miss))
    return r if "TOTAL" in r else None


def pct(new, old):
    return "n/a" if not old else f"{(new - old) / old * 100:+.1f}%"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="result files or folders")
    ap.add_argument("--baseline", default="lru", help="policy to compare against (default: lru)")
    args = ap.parse_args()

    files = []
    for p in args.paths:
        if os.path.isdir(p):
            files += [os.path.join(p, f) for f in sorted(os.listdir(p))]
        else:
            files.append(p)

    runs = defaultdict(dict)
    for path in files:
        m = NAME_RE.match(os.path.basename(path))
        if not m:
            continue
        res = parse(path)
        if res is None:
            print(f"skipping {path}: no finished Region of Interest section", file=sys.stderr)
            continue
        runs[m.group(2)][m.group(1)] = res

    if not runs:
        sys.exit("no result files found (expected names like srrip_620.omnetpp_s-141B.txt)")

    for workload in sorted(runs):
        by_pol = runs[workload]
        base = by_pol.get(args.baseline)
        print(f"### {workload}\n")
        print(f"| Policy | IPC | IPC vs {args.baseline} | Cycles | LLC accesses | LLC hits | Hit rate "
              f"| LLC misses | Misses vs {args.baseline} | Misses per 1K instr | LLC WRITE hit rate |")
        print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        order = [p for p in POLICIES if p in by_pol]
        for pol in order:
            r = by_pol[pol]
            acc, hit, miss = r["TOTAL"]
            w = r.get("WRITE", (0, 0, 0))
            hit_rate = f"{hit / acc * 100:.1f}%" if acc else "n/a"
            w_rate = f"{w[1] / w[0] * 100:.1f}%" if w[0] else "n/a"
            mpki = f"{miss / r['instr'] * 1000:.3f}" if r["instr"] else "n/a"
            ipc_chg = "baseline" if pol == args.baseline else (pct(r["ipc"], base["ipc"]) if base else "n/a")
            miss_chg = "baseline" if pol == args.baseline else (pct(miss, base["TOTAL"][2]) if base else "n/a")
            print(f"| {pol} | {r['ipc']:.4f} | {ipc_chg} | {r['cycles']:,} | {acc:,} | {hit:,} | {hit_rate} "
                  f"| {miss:,} | {miss_chg} | {mpki} | {w_rate} |")
        print()


if __name__ == "__main__":
    main()
