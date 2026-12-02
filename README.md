# Memory lookahead under a fixed slot budget

How should hardware divide an address-comparison budget when some store-to-load dependencies are busier than others? This Python experiment measures the waiting time for a load under two allocations of the same eight slots. It includes a workload shift that makes the fitted allocation worse than an even split.

## Reproduce the experiment

Use Python 3.9 or newer. The code uses only the standard library. Run from the repository directory.

```sh
python -m unittest discover -s tests -v
python src/lookahead.py
python src/lookahead.py --budget 8 --per-edge 128 --csv reproduced.csv
```

`results/results.csv` contains the per-seed output of the default run. The budget can be any multiple of four from 0 to 32. Every policy is evaluated against identical load probes for a given test seed and scenario.

## Findings

| Test scenario | Fitted slots across four edges | Even split, ticks/load | Fitted split, ticks/load | Change |
| --- | --- | ---: | ---: | ---: |
| Uneven demand persists | 4 / 2 / 1 / 1 | 1.813 | 1.510 | −16.7% |
| Balanced demand in training and test | 2 / 2 / 2 / 2 | 2.265 | 2.265 | 0.0% |
| Uneven demand reverses after training | 4 / 2 / 1 / 1 | 1.832 | 2.461 | +34.3% |

Each row aggregates 4,096 synthetic load probes from eight held-out seeds. A negative change means less modeled waiting. The improvement in the first row depends on which edge is busy. When the heavy work moves to a different edge, the same allocation causes longer waits.

## Model and comparison

Each probe represents one load arriving at tick zero on one of four independent dependency edges. Its input contains the load address and an ordered list of older stores with known completion ticks. A load may issue once every remaining older store fits within the edge's comparison slots and all remaining addresses differ from the load address. An alias waits until the matching store completes. Depth zero serializes the load behind every older store. An independent tick-by-tick implementation checks the closed-form calculation in the tests.

Each edge occurs equally often. For uneven demand, the maximum counts of outstanding stores are 8, 5, 2 and 1. Balanced demand uses 5 on every edge. The reversal swaps the uneven bounds to 1, 2, 5 and 8. Counts are drawn uniformly from zero to the bound. Addresses are uniform over 16 values, and successive stores complete one to three ticks apart.

The optimizer enumerates every nonnegative four-way allocation with the requested total budget. It minimizes aggregate training stalls over seeds 101–104. Ties favor balanced allocations and then lexicographic order. Test seeds 901–908 are excluded from fitting. The same skew-trained allocation is reused unchanged in the reversal. The balanced scenario fits on balanced training traces. The CSV also includes a fully serialized reference.

## Relation to the FPGA paper

Pirayadi, Elakhras, Stojilović and Ienne implemented a memory-ordering compiler pass in Dynamatic. Their circuits allow edge-specific lookahead, and their reported experiments select one global depth per kernel to keep the search manageable. That choice motivates this fixed-budget experiment. An FPGA study could extend the authors' implementation, verify ordering on real kernels and measure area, clock period and execution time after place and route. [FPGA 2026 paper, §7](https://doi.org/10.1145/3748173.3779204)

The present model assumes isolated load probes, independent edges, ordered store retirement and equal slot costs. Its ticks measure waiting for individual loads. Inferring whole-program speed, area or timing closure requires an RTL implementation and measurements. No FPGA or original paper benchmarks were run for this experiment.

## Implementation credit

Codex generated and tested this educational implementation at Yash Kumar's request. The paper and its FPGA results are the work of the cited authors. All bundled traces are synthetic.
