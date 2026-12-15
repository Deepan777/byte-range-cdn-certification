"""Independent deterministic checks. No network traffic or measurements."""

from pathlib import Path as P
from fractions import Fraction as F
from itertools import product, combinations
from math import inf, ceil
from random import Random
from statistics import mean, median
from collections import Counter
import csv, json


def enumeration():
    from certify import needed

    rng = Random(10029)
    C = Counter()
    for n in [2, 3, 4]:
        for k in range(60):
            z = [(rng.randrange(1, 15), rng.randrange(2, 6), rng.randrange(1, 3)) for _ in range(n)]
            Q = [0, 0] if k % 8 == 0 else [k % 2, 1 + k % 5]
            t = F(k % 3, 20)
            W = [rng.randrange(1, 10) for i in z]
            bounds = []
            answers = []
            for _ in z:
                e = sorted(rng.choices([F(j, 4) for j in range(5)], k=4))
                bounds.append((e[0], e[-1]))
                answers.append((e[1], e[2]))
            I = set(range(n))
            feasible = {}
            for b in product(range(2), repeat=n):
                chosen = frozenset(i for i, x in enumerate(b) if x)
                a = [answers[j] if b[j] else bounds[j] for j in range(n)]
                ok = set(I)
                for v in product(*(set(e) for e in a)):
                    for q in set(Q + [F(sum(Q), 2)]):
                        costs = [B + q * ((1 - x) * G + x * S) for (B, S, G), x in zip(z, v)]
                        ok.intersection_update(
                            i for i, c in enumerate(costs) if c <= (1 + t) * min(costs)
                        )
                if ok:
                    feasible[chosen] = ok
            for b in product(range(2), repeat=n):
                done = {j for j, o in enumerate(b) if o}
                expected = min(
                    (
                        (sum(W[i] for i in A), len(A), min(ok), sorted(A))
                        for A, ok in feasible.items()
                        if A.isdisjoint(done)
                    ),
                    default=(inf, n + 1, -1, []),
                )
                actual = needed(z, Q, t, W, answers, bounds, done)
                assert actual == expected, (actual, expected)
                C["masks"] += 1
                C[
                    "infeasible"
                    if expected[0] == inf
                    else "free"
                    if expected[0] == 0
                    else "positive"
                ] += 1
    z = [(10, 5, 5), (20, 1, 1), (13, 4, 2)]
    for charges, cost in [([1], 0), ([6], 0), ([1, 6], 3)]:
        assert needed(z, charges, F(1, 10), [1, 1, 3], [(0, 0)] * 3)[0] == cost
    print("Eligibility and price checks", dict(C))
