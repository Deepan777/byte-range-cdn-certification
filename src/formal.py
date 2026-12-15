"""Independent finite witnesses. All numerical comparisons in the oracle use scaled integers."""

from certify import *
from fractions import Fraction as F
from collections import Counter


def valid(z, qs, t, prices, box):
    if len(z) < 2 or len(prices) != len(z) or len(box) != len(z) or not qs or min(qs) < 0 or t < 0:
        raise ValueError
    if not all(0 <= l <= h <= 1 for l, h in box) or not all(w > 0 for w in prices):
        raise ValueError
    if not all(
        b >= 0 and s >= g >= 0 and b + min(qs) * (g + (s - g) * l) > 0
        for (b, s, g), (l, h) in zip(z, box)
    ):
        raise ValueError


def cost(z, q, x):
    # Fractions are integers in eighths. q is in half-units. Keep 16 times cost.
    return tuple(16 * b + q * (a * s + (8 - a) * g) for (b, s, g), a in zip(z, x))


def check():
    counts = Counter()
    rng = random.Random(4197)
    for a in [
        ([(0, 1, 0), (1, 1, 1)], [0], 0.05, [1, 1], [(0, 1)] * 2),
        ([(1, 1, 0)] * 2, [-1], 0, [1, 1], [(0, 1)] * 2),
        ([(1, 1, 0)] * 2, [1], 0, [0, 1], [(0, 1)] * 2),
        ([(1, 1, 0)] * 2, [1], 0, [1, 1], [(1, 0)] * 2),
    ]:
        try:
            valid(*a)
        except ValueError:
            counts["rejected"] += 1
    assert counts["rejected"] == 4
    alphabet = [(1, 1, 1), (1, 3, 1), (4, 1, 1), (2, 2, 1)]
    for n in (2, 3, 4, 5, 6, 7):
        cases = (
            list(it.product(alphabet, repeat=n))
            if n <= 3
            else [
                [(rng.randint(1, 25), rng.randint(2, 12), rng.randint(1, 2)) for _ in range(n)]
                for r in range(8)
            ]
        )
        for k, z in enumerate(cases):
            w = [rng.randint(1, 9) for _ in z]
            q0 = (0, 1)[k % 2]
            q1 = (1, 3, 7, 0)[k % 4]
            q0, q1 = sorted((q0, q1))
            Q = [q0, q1]
            qs = sorted(set((2 * q0, q0 + q1, 2 * q1)))
            for partial in [False, True]:
                ans = []
                for i in range(n):
                    x = rng.choice((0, 2, 4, 6, 8))
                    ans.append((max(0, x - 2), min(8, x + 2)) if partial else (x, x))
                post = [(F(a, 8), F(b, 8)) for a, b in ans]
                valid(z, Q, 0, w, post)
                for coupled in [True, False]:
                    interval = ans[:1] * n if coupled else ans
                    choices = [sorted({l, h, (l + h) // 2}) for l, h in interval]
                    maximum = [F(0)] * n
                    difference = [F(0)] * n
                    for v in (
                        [tuple([p] * n) for p in choices[0]] if coupled else it.product(*choices)
                    ):
                        for q in qs:
                            u = cost(z, q, v)
                            m = min(u)
                            counts["vertices_and_interiors"] += 1
                            for i, y in enumerate(u):
                                maximum[i] = max(maximum[i], F(y - m, m))
                                difference[i] = max(difference[i], F(y - m, 16))
                    L, H = zip(*[(F(x, 8), F(y, 8)) for x, y in interval])
                    assert maximum == regret(z, Q, L, H, not coupled)
                    assert difference == regret(z, Q, L, H, not coupled, False)
                    counts["risk_vectors"] += 2
                # No pairwise endpoint simplification. A candidate survives only if it works in every world.
                for percent in [0, 5, 10]:
                    t = F(percent, 100)
                    best = [math.inf] * 2
                    for mask in it.product((0, 1), repeat=n):
                        choices = [sorted(set(a if b else (0, 8))) for a, b in zip(ans, mask)]
                        ok = set(range(n))
                        for v in it.product(*choices):
                            for q in qs:
                                u = cost(z, q, v)
                                m = min(u)
                                ok = {i for i in ok if 100 * u[i] <= (100 + percent) * m}
                                if not ok:
                                    break
                            if not ok:
                                break
                        counts["subsets"] += 1
                        if ok:
                            best = [
                                min(best[0], sum(mask)),
                                min(best[1], sum(b * p for b, p in zip(mask, w))),
                            ]
                            if len(ok) > 1:
                                counts["multiple_choices"] += 1
                    if not math.isfinite(best[0]):
                        counts["impossible"] += 1
                    for ix, prices in enumerate(([1] * n, w)):
                        answer = needed(z, Q, t, prices, post)
                        assert answer[0] == best[ix]
                        counts["optima"] += 1
                    for m in ("active", "low", "span", "priced", "all"):
                        for budget in (0, n):
                            seen = []

                            def probe(i):
                                assert i not in seen
                                seen.append(i)
                                return post[i]

                            a = search(z, Q, probe, m, t, budget, w)
                            assert len(seen) <= budget and seen == a["path"]
                            if budget == n:
                                assert (a["status"] == "pass") == math.isfinite(best[0])
                            if a["status"] == "pass":
                                assert len(seen) >= best[0] and sum(w[i] for i in seen) >= best[1]
                                assert (
                                    max(
                                        (F(cost(z, q, v)[a["i"]], min(cost(z, q, v))) - 1)
                                        for q in qs
                                        for v in it.product(
                                            *(
                                                set(ans[i]) if i in seen else (0, 8)
                                                for i in range(n)
                                            )
                                        )
                                    )
                                    <= t
                                )
                            counts["policy_paths"] += 1
    # Check edit envelope on every pair of two clipped length-4 miss masks.
    binary = list(it.product([0, 1], repeat=4))

    def rec(x):
        return (
            sum(a * b for a, b in zip(x, [4, 4, 4, 1])),
            sum(x),
            sum(t == 1 and (i == 0 or x[i - 1] == 0) for i, t in enumerate(x)),
        )

    for x, y in it.product(binary, repeat=2):
        r = sum(a != b for a, b in zip(x, y))
        a, b = rec(x), rec(y)
        assert all(abs(u - v) <= t * r for u, v, t in zip(a, b, [4, 1, 1]))
        for q, p in it.product((0, 2, 10), (0, 1, 4, 7, 8)):
            assert abs(cost([a], 2 * q, [p])[0] - cost([b], 2 * q, [p])[0]) <= 16 * (4 + q) * r
            counts["edits"] += 1
    assert min(counts[k] for k in ("multiple_choices", "impossible")) > 0
    print(dict(counts))
    P("theory.json").write_text(json.dumps(counts, indent=1))


if __name__ == "__main__":
    check()
