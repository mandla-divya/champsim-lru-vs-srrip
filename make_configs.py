#!/usr/bin/env python3
"""Generate ChampSim configs that differ only in the LLC replacement policy
and/or LLC size, and optionally build one binary per config.

Run from the ChampSim root. The base config (default: config_lru.json) is
copied, and only LLC.replacement and LLC.sets are changed, so every variant
is identical to the baseline except for the one thing being tested.

Examples:
    python3 scripts/make_configs.py                        # lru, srrip, drrip at the base size
    python3 scripts/make_configs.py --sizes 1mb 2mb 4mb    # add size variants
    python3 scripts/make_configs.py --policies lru srrip --build
"""
import argparse
import copy
import json
import subprocess
import sys

LINE_BYTES = 64


def sets_for(size_label, ways):
    """Number of sets that gives the requested LLC size (e.g. '2mb', '256kb')."""
    label = size_label.lower()
    if label.endswith("mb"):
        total = int(label[:-2]) * 1024 * 1024
    elif label.endswith("kb"):
        total = int(label[:-2]) * 1024
    else:
        raise ValueError(f"size must look like 256kb or 2mb, got {size_label!r}")
    sets = total // (ways * LINE_BYTES)
    if sets < 1 or sets & (sets - 1):
        raise ValueError(f"{size_label} with {ways} ways gives {sets} sets (must be a power of two)")
    return sets


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="config_lru.json", help="baseline config to copy (default: config_lru.json)")
    ap.add_argument("--policies", nargs="+", default=["lru", "srrip", "drrip"],
                    help="LLC replacement modules to generate (default: lru srrip drrip)")
    ap.add_argument("--sizes", nargs="*", default=[],
                    help="extra LLC sizes, e.g. 1mb 4mb. The base size is always generated without a suffix.")
    ap.add_argument("--build", action="store_true",
                    help="run ./config.sh and make for each config and save bin/champsim_<name>")
    ap.add_argument("--jobs", type=int, default=2, help="make -j value when building (default 2)")
    args = ap.parse_args()

    with open(args.base) as f:
        base = json.load(f)
    ways = base["LLC"]["ways"]
    print(f"base: {args.base}  LLC {base['LLC']['sets']} sets x {ways} ways "
          f"= {base['LLC']['sets'] * ways * LINE_BYTES // 1024} KB, policy {base['LLC']['replacement']}")

    variants = [(None, base["LLC"]["sets"])]
    variants += [(s, sets_for(s, ways)) for s in args.sizes]

    names = []
    for policy in args.policies:
        for label, sets in variants:
            cfg = copy.deepcopy(base)
            cfg["LLC"]["replacement"] = policy
            cfg["LLC"]["sets"] = sets
            name = policy if label is None else f"{policy}_{label}"
            path = f"config_{name}.json"
            if path == args.base:
                print(f"kept {path} (it is the base config)")
            else:
                with open(path, "w") as f:
                    json.dump(cfg, f, indent=2)
                print(f"wrote {path}: LLC {sets} sets x {ways} ways, replacement={policy}")
            names.append(name)

    if args.build:
        for name in names:
            for cmd in (["./config.sh", f"config_{name}.json"],
                        ["make", f"-j{args.jobs}"],
                        ["cp", "bin/champsim", f"bin/champsim_{name}"]):
                if subprocess.run(cmd).returncode != 0:
                    sys.exit(f"build step failed for {name}: {' '.join(cmd)}")
            print(f"built bin/champsim_{name}")


if __name__ == "__main__":
    main()
