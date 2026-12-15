"""Small synthetic inputs only."""

import unittest
from recover import replay, M
from decision import regret
from certify import needed, failed_risk
from policy import search
from crosscheck import alt
from score import ci, pct
from campaign import schedule
from model import parts


class Core(unittest.TestCase):
    def test_noncontiguous_clipping(self):
        k = 65536
        seq = [[7, 4 * k - 5, k, 2 * k], [7, 4 * k - 5, 0, 4 * k - 5]]
        row = replay(seq, 64, 1)[0][-1]
        self.assertEqual(row[:3], (3 * k - 5, 3, 2))
        self.assertEqual(row[5], k)
        self.assertEqual(list(row[:5]), parts(seq, 64, 1, 1)[0])

    def test_order(self):
        seq = [[i, M, 0, M] for i in [1, 2, 1, 3, 1]]
        self.assertEqual(
            [len(alt(seq, 1024, 2, 0, m)[0]) for m in ["lru", "fifo", "unbounded"]], [3, 4, 3]
        )

    def test_shared_and_independent(self):
        z = [(12, 4, 1)] * 2
        self.assertEqual(regret(z, [0, 2], [0, 0], [1, 1]), [0, 0])
        self.assertAlmostEqual(regret(z, [0, 2], [0, 0], [1, 1], True)[1], 6 / 14)
        self.assertEqual(search(z, [2], lambda i: (0, 0), budget=0)["status"], "limit")
        self.assertEqual(failed_risk(z, [0], [(0, 1)] * 2, 0, [(12, 0, 0)] * 2), float("inf"))

    def test_unavailable(self):
        args = ([(10, 5, 5), (20, 1, 1), (13, 4, 2)], [1, 6], 0.1, [1, 1, 3], [(0, 0)] * 3)
        self.assertEqual(needed(*args)[3], [2])
        self.assertEqual(needed(*args, done={2})[2], -1)
        self.assertEqual(needed(*args, prior=[(0, 1), (0, 1), (0, 0)], done={2})[0], 0)

    def test_pair_and_plan(self):
        self.assertEqual(ci([2, 6]), [2, 6])
        self.assertEqual(pct(range(1, 21)), 19)
        jobs = schedule()
        self.assertEqual(len(set(map(tuple, jobs))), 200)
        self.assertEqual(jobs, schedule())
