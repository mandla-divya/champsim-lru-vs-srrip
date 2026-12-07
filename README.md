# LRU vs SRRIP Last-Level Cache Replacement in ChampSim

A small, reproducible experiment comparing last-level cache (LLC) replacement policies in the [ChampSim](https://github.com/ChampSim/ChampSim) simulator on three SPEC CPU workloads: mcf and omnetpp (memory-heavy) and perlbench (low cache pressure). This repo holds my configs, raw simulator outputs and helper scripts. It builds on the open-source ChampSim simulator and does not include the simulator itself or the traces.

## Results at a glance

| Workload | LLC pressure | SRRIP vs LRU (IPC) | SRRIP vs LRU (LLC misses) |
| --- | --- | --- | --- |
| mcf | high (about 41 to 53 misses per 1K instructions) | **+28.7%** | -22.6% |
| omnetpp | high (about 12 to 19 misses per 1K instructions) | **-6.0%** | +58.9% |
| perlbench | almost none (0.04 to 0.05 misses per 1K instructions) | 0% (identical) | identical |

SRRIP is not simply better or worse than LRU. It won clearly on mcf, lost on omnetpp, and made no difference on perlbench. The rest of this README explains each case and what I have and have not verified.

## Background

When a cache set is full and a new line arrives, the replacement policy chooses which line to evict.

- **LRU** evicts the line used longest ago. It inserts every new line as most recently used, so a one-time sweep through data (a scan) can push out data that would have been reused.
- **SRRIP** (Static Re-Reference Interval Prediction, Jaleel et al., ISCA 2010) gives each line a 2-bit re-reference prediction value (RRPV, 0 to 3). New lines enter at RRPV 2 instead of 0, a hit resets the line to 0, and the victim is a line at RRPV 3 (all lines are aged up if none is). Lines that never get a hit stay unproven and are evicted first.

## Setup

| Item | Value |
| --- | --- |
| Simulator | ChampSim (run in a GitHub Codespace) |
| Traces (DPC-3 set) | `429.mcf-217B`, `620.omnetpp_s-141B`, `600.perlbench_s-210B` (`.champsimtrace.xz`); not included in this repo |
| LLC | 2 MB, 2,048 sets x 16 ways, no prefetcher (size variants noted below) |
| Policies | LRU, SRRIP (configs in this repo) |
| Run length | mcf: 50M warmup + 100M measured. omnetpp and perlbench size runs: 10M warmup + 40M measured. Always identical across policies for a given workload. |

The configs are identical except for the `replacement` field (and `sets`, for the size experiments) in the `LLC` section.

## Results

### mcf (memory-heavy): SRRIP wins

Both runs saw about 5.49M LLC accesses, so the workload was the same.

| Metric (100M measured instructions) | LRU | SRRIP | Change |
| --- | --- | --- | --- |
| IPC | 0.1613 | 0.2076 | +28.7% |
| Cycles | 620.1M | 481.7M | -22.3% |
| LLC hits | 179,165 | 1,376,986 | about 7.7x |
| LLC hit rate | 3.3% | 25.1% | +21.8 points |
| LLC misses | 5,311,230 | 4,113,357 | -22.6% |
| LLC misses per 1K instructions | 53.1 | 41.1 | -22.6% |

The IPC gap held at about 29% at each checkpoint from 60M instructions onward.

### omnetpp (memory-heavy): SRRIP loses

Both runs saw about 966K LLC accesses.

| Metric (40M measured instructions) | LRU | SRRIP | Change |
| --- | --- | --- | --- |
| IPC | 0.3857 | 0.3627 | -6.0% |
| Cycles | 103,717,861 | 110,281,153 | +6.3% |
| LLC hits | 493,292 | 214,663 | -56.5% |
| LLC hit rate | 51.1% | 22.2% | -28.9 points |
| LLC misses | 472,658 | 751,090 | +58.9% |
| LLC misses per 1K instructions | 11.8 | 18.8 | +58.9% |
| LLC WRITE hit rate | 99.7% (279,763 of 280,665) | 21.2% (59,599 of 280,573) | |

Of SRRIP's 278K extra LLC misses, about 220K are WRITE accesses. At the LLC these are dirty lines written back from the L2. Loads account for about 38K more misses (+10%), RFOs about 12K and translations about 8K.

**Hypothesis (not yet verified).** A line that is hot in the L2 gets no hits at the LLC, because the L2 serves its reuse. SRRIP inserts at RRPV 2 and treats a line with no hits as probably dead, so it evicts the line early. When the L2 later writes the line back, it is no longer in the LLC, so the write misses and goes to DRAM. LRU keeps recently inserted lines longer, so the writeback finds them. The data is consistent with this (the write hit rate gap and the type of the extra misses), but I have not measured, for example, how often a line is evicted from the LLC while it is still in the L2.

### perlbench (low cache pressure): no difference

| Metric (100M measured, 2 MB LLC) | LRU | SRRIP |
| --- | --- | --- |
| IPC | 2.051 | 2.051 |
| LLC accesses / hits / misses | 5,823 / 413 / 5,410 | 5,823 / 413 / 5,410 |
| LLC misses per 1K instructions | 0.054 | 0.054 |

I then varied the LLC size on a shorter run (10M warmup + 40M measured). With 64 KB, 128 KB, 256 KB, 1 MB and 4 MB, LRU and SRRIP gave exactly the same output at every size: 1,494 LLC accesses, 0 hits, 1,494 misses, 19,279,440 cycles, IPC 2.075.

Perlbench sends very little to the LLC, and in this window every access is a first touch (0 hits), so no line is ever reused at the LLC. Evicting a line therefore never costs a later miss, and the replacement policy cannot change the outcome, even in a small cache. The identical results at every size mean this run cannot show the policies apart, and perlbench works as an insensitive control. (An earlier version of this README said the working set "fits in the LLC". The size experiment shows that is not the whole story, since the result stays the same even at 64 KB.)

Raw simulator output for these runs is in `results/`.

## Reproducing

The scripts are in `scripts/` and are meant to be run from the ChampSim root.

1. Get ChampSim and its dependencies (`git clone https://github.com/ChampSim/ChampSim.git`, then `git submodule update --init`, `vcpkg/bootstrap-vcpkg.sh`, `vcpkg/vcpkg install`).
2. Download the traces from the DPC-3 set into `traces/`:

```bash
mkdir -p traces && cd traces
wget https://dpc3.compas.cs.stonybrook.edu/champsim-traces/speccpu/429.mcf-217B.champsimtrace.xz
wget https://dpc3.compas.cs.stonybrook.edu/champsim-traces/speccpu/600.perlbench_s-210B.champsimtrace.xz
wget https://dpc3.compas.cs.stonybrook.edu/champsim-traces/speccpu/620.omnetpp_s-141B.champsimtrace.xz
cd ..
```

3. Generate the configs and build one binary per policy (copy `config_lru.json` from this repo into the ChampSim root first; add `--sizes 1mb 4mb` for size variants):

```bash
python3 scripts/make_configs.py --policies lru srrip --build
```

4. Run every policy on a trace with identical settings (two at a time by default):

```bash
scripts/run_all.sh traces/620.omnetpp_s-141B.champsimtrace.xz 10000000 40000000 \
    bin/champsim_lru bin/champsim_srrip
```

5. Summarize the outputs as a table:

```bash
python3 scripts/summarize.py results/
```

Rough run times on a 2-core Codespace: mcf at 100M instructions took 2 to 3 hours per run, omnetpp at 40M instructions about 22 minutes, perlbench at 40M about 4 minutes.

## Notes and limitations

- **Three traces, one slice each, one cache configuration for the main comparison.** The original SRRIP paper reports an average gain of about 4% over many workloads, and mcf is a favorable case for scan-resistant policies. The accurate summary is "SRRIP was about 29% faster on mcf, about 6% slower on omnetpp, and no different on perlbench", not "SRRIP beats LRU".
- **A replacement policy only matters when the LLC is under pressure and its lines are reused.** Perlbench has neither, mcf and omnetpp both do, and they went opposite ways.
- **Warm up before measuring.** A 5M-instruction mcf test run gave identical results for both policies, because the start of mcf streams fresh data with almost no reuse (115 hits out of 89,505 LLC loads). The 50M warmup gets past that phase.
- **The explanations are hypotheses.** The results are consistent with SRRIP's scan resistance on mcf and with the L2-hides-reuse explanation on omnetpp, but these runs alone do not prove either.

## Possible next steps

- Add DRRIP (already in ChampSim), which adapts between LRU-like and SRRIP-like insertion, and see whether it tracks the better policy on each workload.
- Vary the LLC size (1 MB, 2 MB, 4 MB) on mcf and omnetpp, where the policy matters.
- Test the omnetpp hypothesis directly, for example by counting LLC evictions of lines that are still in the L2.
- Repeat on more memory-heavy traces and on a second slice of mcf.
- Add a learned policy such as Hawkeye (not built into ChampSim, so it would need a port).

## Reference

A. Jaleel, K. Theobald, S. Steely Jr., J. Emer. "High Performance Cache Replacement Using Re-Reference Interval Prediction (RRIP)." ISCA 2010.
