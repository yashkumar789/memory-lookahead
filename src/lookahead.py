"""Allocate address-comparison slots across four possible store-to-load edges."""

import argparse
import csv
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from random import Random


@dataclass(frozen=True)
class Probe:
    """One load arrives at tick zero. Older stores complete in listed order."""

    edge: int
    load_address: int
    stores: tuple[tuple[int, int], ...]  # (address, completion tick)


def stall_ticks(probe: Probe, slots: int) -> int:
    """First time all remaining predecessors fit and all address matches are gone."""
    if slots < 0:
        raise ValueError("slot count must be nonnegative")
    overflow = len(probe.stores) - slots
    visible_at = probe.stores[overflow - 1][1] if overflow > 0 else 0
    last_match = max(
        (tick for address, tick in probe.stores if address == probe.load_address),
        default=0,
    )
    return max(visible_at, last_match)


# Each edge has a different upper bound on the number of in-flight stores.
# In the stress test the assignment of bounds to edges is reversed.
SKEWED = (8, 5, 2, 1)
BALANCED = (5, 5, 5, 5)
EDGES = 4
TRAIN_SEEDS = (101, 102, 103, 104)
TEST_SEEDS = tuple(range(901, 909))


def make_trace(seed: int, bounds: tuple, per_edge: int) -> tuple:
    """Uniform edge frequencies. All random choices are independent of policy."""
    rng = Random(seed)
    probes = []
    for _ in range(per_edge):
        for edge, highest in enumerate(bounds):
            pending = rng.randint(0, highest)
            load_address = rng.randrange(16)
            completion = 0
            stores = []
            for _ in range(pending):
                completion += rng.randint(1, 3)
                stores.append((rng.randrange(16), completion))
            probes.append(Probe(edge, load_address, tuple(stores)))
    return tuple(probes)


def fit(traces, budget: int) -> tuple:
    """Exhaustively minimize training stalls, preferring balanced ties."""
    costs = [[0] * (budget + 1) for _ in range(EDGES)]
    for trace in traces:
        for probe in trace:
            for depth in range(budget + 1):
                costs[probe.edge][depth] += stall_ticks(probe, depth)

    def objective(depths):
        ticks = sum(cost[d] for cost, d in zip(costs, depths))
        return ticks, sum(d * d for d in depths), depths

    allocations = (
        partial + (budget - sum(partial),)
        for partial in product(range(budget + 1), repeat=EDGES - 1)
        if sum(partial) <= budget
    )
    return min(allocations, key=objective)


def total_ticks(trace, allocation):
    return sum(stall_ticks(p, allocation[p.edge]) for p in trace)


def evaluate(budget: int, per_edge: int) -> list:
    if budget < 0 or budget > 32 or budget % EDGES != 0:
        raise ValueError("choose a multiple of four between 0 and 32")
    if per_edge < 1:
        raise ValueError("per-edge must be positive")
    uniform = (budget // EDGES,) * EDGES
    profile = {}
    for bounds in (SKEWED, BALANCED):
        training = (make_trace(seed, bounds, per_edge) for seed in TRAIN_SEEDS)
        profile[bounds] = fit(training, budget)

    rows = []
    for case, train, test in (
        ("skewed", SKEWED, SKEWED),
        ("balanced", BALANCED, BALANCED),
        ("reversed", SKEWED, SKEWED[::-1]),
    ):
        allocation = profile[train]
        for seed in TEST_SEEDS:
            trace = make_trace(seed, test, per_edge)
            rows.append(dict(
                scenario=case, seed=seed, loads=len(trace), budget=budget,
                uniform_slots="/".join(map(str, uniform)),
                profiled_slots="/".join(map(str, allocation)),
                uniform_stall_ticks=total_ticks(trace, uniform),
                profiled_stall_ticks=total_ticks(trace, allocation),
                serialized_stall_ticks=total_ticks(trace, (0,) * EDGES),
            ))
    return rows


def summarize(rows):
    print("Scenario   Slots by edge   Loads   Uniform ticks/load   Profiled ticks/load   Change")
    for case in dict.fromkeys(row["scenario"] for row in rows):
        subset = [row for row in rows if row["scenario"] == case]
        loads = sum(row["loads"] for row in subset)
        uniform = sum(row["uniform_stall_ticks"] for row in subset)
        profiled = sum(row["profiled_stall_ticks"] for row in subset)
        change = f"{100 * (profiled - uniform) / uniform:+.1f}%" if uniform else "n/a"
        print(f"{case:10} {subset[0]['profiled_slots']:>12} {loads:7} "
              f"{uniform/loads:20.3f} {profiled/loads:21.3f} {change:>8}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, default=8, help="total slots, multiple of 4, 0–32")
    parser.add_argument("--per-edge", type=int, default=128, help="load probes per edge per seed")
    parser.add_argument("--csv", type=Path, help="write unrounded totals for each test seed")
    args = parser.parse_args()
    try:
        rows = evaluate(args.budget, args.per_edge)
    except ValueError as error:
        parser.error(str(error))
    summarize(rows)
    if args.csv:
        with args.csv.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
