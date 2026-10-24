# LRU vs SRRIP Last-Level Cache Replacement in ChampSim

A small, reproducible experiment comparing two last-level cache (LLC) replacement policies, LRU and SRRIP, in the [ChampSim](https://github.com/ChampSim/ChampSim) simulator on a memory-heavy SPEC CPU workload (mcf).

**Result:** on this trace, SRRIP reached an IPC of 0.2076 versus 0.1613 for LRU (+28.7%), with 22.6% fewer LLC misses.

## Background

When a cache set is full and a new line arrives, the replacement policy chooses which line to evict.

- **LRU** evicts the line used longest ago. It inserts every new line as most recently used, so a one-time sweep through data (a scan) can push out data that would have been reused.
- **SRRIP** (Static Re-Reference Interval Prediction, Jaleel et al., ISCA 2010) gives each line a 2-bit re-reference prediction value (RRPV, 0 to 3). New lines enter at RRPV 2 instead of 0, a hit resets the line to 0, and the victim is a line at RRPV 3 (all lines are aged up if none is). Lines that are never reused stay unproven and are evicted first.

## Setup

| Item | Value |
| --- | --- |
| Simulator | ChampSim (run in a GitHub Codespace) |
| Trace | `429.mcf-217B.champsimtrace.xz` (SPEC CPU mcf, about 210 MB, not included in this repo) |
| LLC | 2 MB, 2,048 sets x 16 ways, no prefetcher |
| Policies | LRU (`config_lru.json`) and SRRIP (`config_srrip.json`) |
| Run length | 50M warmup instructions, then 100M measured instructions |

The two configs are identical except for the `replacement` field in the `LLC` section.

## Results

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

Raw simulator output is in `lru_results.txt` and `srrip_results.txt`.

## Reproducing

Get the trace (from the DPC-3 ChampSim trace set) and place it in `traces/`:

```bash
mkdir -p traces && cd traces
wget https://dpc3.compas.cs.stonybrook.edu/champsim-traces/speccpu/429.mcf-217B.champsimtrace.xz
cd ..
```

Build one binary per policy (from the ChampSim root, after the vcpkg dependencies are installed):

```bash
./config.sh config_lru.json
make
cp bin/champsim bin/champsim_lru

./config.sh config_srrip.json
make
cp bin/champsim bin/champsim_srrip
```

Run both with the same settings:

```bash
bin/champsim_lru   --warmup-instructions 50000000 --simulation-instructions 100000000 traces/429.mcf-217B.champsimtrace.xz > lru_results.txt
bin/champsim_srrip --warmup-instructions 50000000 --simulation-instructions 100000000 traces/429.mcf-217B.champsimtrace.xz > srrip_results.txt
```

Pull out the numbers:

```bash
grep -E "LLC TOTAL|LLC LOAD|IPC" lru_results.txt
grep -E "LLC TOTAL|LLC LOAD|IPC" srrip_results.txt
```

Each run took roughly 2 to 3 hours on a 2-core Codespace.

## Notes and limitations

- **One trace, one cache configuration.** The original SRRIP paper reports an average gain of about 4% over many workloads, and mcf is a favorable case for scan-resistant policies. The accurate claim is "on this workload, SRRIP was about 29% faster", not "SRRIP beats LRU by 29%".
- **Warm up before measuring.** A 5M-instruction test run gave identical results for both policies, because the start of mcf streams fresh data with almost no reuse (115 hits out of 89,505 LLC loads), so no eviction choice matters yet. The 50M warmup gets past that phase.
- **The explanation is a hypothesis.** The results are consistent with SRRIP's scan resistance, but these runs alone do not prove it. Comparing against DRRIP or measuring reuse distances would test it.

## Possible next steps

- Add a low-miss benchmark (for example perlbench) to show where SRRIP does not help.
- Repeat on another mcf slice.
- Vary the LLC size (1 MB, 2 MB, 4 MB).
- Add a third policy such as DRRIP or Hawkeye.

## Reference

A. Jaleel, K. Theobald, S. Steely Jr., J. Emer. "High Performance Cache Replacement Using Re-Reference Interval Prediction (RRIP)." ISCA 2010.
