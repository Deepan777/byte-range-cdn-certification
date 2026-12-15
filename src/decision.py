from recover import *
import random, time


def ledger(rows):
    return tuple(map(sum, zip(*rows)))


def costs(z, q, a):
    return [r[0] + q * (r[2] + (r[1] - r[2]) * p) for p, r in zip(a, z)]


def arg(v):
    return min(range(len(v)), key=v.__getitem__)


def regret(z, Q, L, H, box=False, rel=True):
    # For a box, maximize own cost and use best OTHER lower cost.
    n = len(z)
    v = [0] * n
    for q in Q:
        low = costs(z, q, L)
        high = costs(z, q, H)
        if box:
            i = arg(low)
            second = min(x for j, x in enumerate(low) if j != i)
            pairs = [(x, min(x, second if j == i else low[i])) for j, x in enumerate(high)]
            panels = [pairs]
        else:
            panels = [[(x, min(y)) for x in y] for y in (low, high)]
        for pairs in panels:
            for j, (x, b) in enumerate(pairs):
                v[j] = max(v[j], (x - b) / b if rel and b else float("inf") if rel and x else x - b)
    return v


def rules(z, q, alpha=1):
    n = len(z)
    l = [0] * n
    h = [1] * n
    p = lambda a: arg(costs(z, q, [a] * n))
    v = regret(z, [q], l, h)
    b = regret(z, [q], l, h, True)
    out = dict(
        bytes=pure(z, 0),
        gets=pure(z, 1),
        merged=p(0),
        separate=p(1),
        point=p(alpha),
        expected=p(0.5),
        one=pick(z, q, 3),
        cap=pick(z, q, 4),
        robust=arg(v),
        box=arg(b),
        absolute=arg(regret(z, [q], l, h, False, False)),
        joint=arg(regret(z, [0.5 * q, 2 * q], l, h)),
        retain5=arg(v) if v[-1] > 0.05 else n - 1,
    )
    return out, v, b


def pure(z, i):
    return arg([r[i] for r in z])


def pick(z, q, i):
    return arg([r[0] + q * r[i] for r in z])


if __name__ == "__main__":
    rng = random.Random(14012)
    count = 0
    for n in range(1, 9):
        for mask in it.product([0, 1], repeat=n):
            seq = [
                [0, n * 65536 - 1, i * 65536, min((i + 1) * 65536, n * 65536 - 1)]
                for i, b in enumerate(mask)
                if not b
            ]
            z = replay(seq + [[0, n * 65536 - 1, 0, n * 65536 - 1]], 64, 1)[0][-1]
            assert z[1] == sum(mask) and z[1] - z[2] == sum(a * b for a, b in zip(mask, mask[1:]))
            assert z[2] - z[3] == "".join(map(str, mask)).strip("0").count("01")
            count += 1
    for t in range(500):
        z = []
        for j in K:
            s = rng.randrange(10)
            z.append((rng.randrange(1, 10) if s else 0, s, rng.randint(1, s) if s else 0))
        lo = [rng.choice([0, 0.5]) for i in K]
        hi = [rng.choice([x, 1]) for x in lo]
        for box, rel in it.product([0, 1], repeat=2):
            L, H = (lo, hi) if box else ([lo[0]] * 3, [hi[0]] * 3)
            Q = [0, 10**7] if t % 2 else [1, 1]
            v = regret(z, Q, L, H, box, rel)
            br = [0] * 3
            sets = [[l, h, (l + h) / 2] for l, h in zip(L, H)]
            for a in it.product(*sets) if box else [[x] * 3 for x in sets[0]]:
                for q in Q + [st.mean(Q)]:
                    x = [r[0] + q * ((1 - u) * r[2] + u * r[1]) for r, u in zip(z, a)]
                    for i, f in enumerate(x):
                        b = min(x)
                        br[i] = max(
                            br[i],
                            f - b if not rel else f / b - 1 if b else float("inf") if f else 0,
                        )
            assert all(abs(x - y) < 1e-6 or x == y for x, y in zip(v, br))
    assert replay([[1, M, 0, M]] * 2, 1024, 0.5)[0][-1][1] == 1
    assert replay([[i, M, 0, M] for i in [1, 2, 1]], 1024, 1)[0][-1][6] == 1
    print(count, "masks, 2000 regret vectors checked plus bypass and eviction")
