# champsim-lru-vs-srrip
LRU vs SRRIP LLC replacement comparision in Champsim(PEC mcf trace)

Compares LRU and SRRIP last-level cache replecement on a SPEC CPU2006 mcf tarce (429.mcf-217B), using Champsim

|| LRU | SRRIP |
|---|---|---|
| IPC | 0.1613 | 0.2076 |
| LLC hit rate | 3.3% | 25.1% |
| LLC misses | 5,311,230 | 4,113,357 | 

SRRIP gave about 29% higher IPC on this trace. This is a single workload, so it should not be read as a general result.
