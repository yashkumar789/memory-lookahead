import unittest

from src.lookahead import BALANCED, Probe, TEST_SEEDS, TRAIN_SEEDS, fit, make_trace, stall_ticks


def tick_by_tick(probe, depth):
    finish = probe.stores[-1][1] if probe.stores else 0
    for tick in range(finish + 1):
        pending = [a for a, end in probe.stores if end > tick]
        if len(pending) <= depth and probe.load_address not in pending:
            return tick
    raise AssertionError("all stores should have finished")


class TraceTests(unittest.TestCase):
    def test_capacity_and_last_alias(self):
        p = Probe(0, 4, ((1, 2), (4, 5), (3, 7), (2, 9)))
        self.assertEqual([stall_ticks(p, d) for d in range(5)], [9, 7, 5, 5, 5])
        self.assertEqual(stall_ticks(Probe(0, 4, ()), 0), 0)

    def test_matches_independent_reference(self):
        for p in make_trace(77, (8, 5, 2, 1), 50):
            for depth in range(10):
                self.assertEqual(stall_ticks(p, depth), tick_by_tick(p, depth))

    def test_optimizer_recovers_known_allocation(self):
        trace = tuple(Probe(edge, 7, tuple((0, i+1) for i in range(count)))
                      for edge, count in enumerate((3, 2, 1, 0)))
        self.assertEqual(fit([trace], 6), (3, 2, 1, 0))

    def test_equal_cost_prefers_balanced_and_exact_budget(self):
        trace = (Probe(0, 2, ()),)
        self.assertEqual(fit([trace], 8), (2, 2, 2, 2))

    def test_seed_split_and_replay(self):
        self.assertTrue(set(TRAIN_SEEDS).isdisjoint(TEST_SEEDS))
        self.assertEqual(make_trace(9, BALANCED, 20), make_trace(9, BALANCED, 20))


if __name__ == "__main__":
    unittest.main()
