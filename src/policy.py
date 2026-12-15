from decision import *

ALL = (32, 64, 128, 256, 512, 1024, 2048)


def choose(z, Q, lo, hi, w, method, seen, inc, order):
    # Reject self-comparisons. Resolve one end of the binding pair.
    n = len(z)
    left = [i for i in range(n) if i not in seen]
    if method == "inc":
        return inc if inc in left else None
    if method in ["random", "all"]:
        return next(i for i in order if i in left)
    if method == "span":
        return max(left, key=lambda i: (hi[i] - lo[i]) * (z[i][1] - z[i][2]))
    if method == "cheap":
        return min(left, key=lambda i: w[i])
    lower = [min(costs(z, q, lo)[i] for q in Q) for i in range(n)]
    if method == "low":
        return min(left, key=lambda i: lower[i])
    a = arg(regret(z, Q, lo, hi, True))
    pairs = []
    for q in Q:
        l = costs(z, q, lo)
        u = costs(z, q, hi)
        for j in range(n):
            if j == a:
                continue
            for i in [a, j]:
                if i not in left or u[i] == l[i]:
                    continue
                drop = (u[a] - l[a]) / l[j] if i == a else u[a] * (1 / l[j] - 1 / u[j])
                pairs.append((u[a] / l[j], drop / (w[i] if method == "priced" else 1), -i))
    return -max(pairs)[2] if pairs else None


def search(z, Q, oracle, method="active", t=0.05, budget=7, w=None, inc=2, order=None):
    n = len(z)
    lo = [0] * n
    hi = [1] * n
    path = []
    seen = set()
    if order is None:
        order = list(range(n))
    if w is None:
        w = [1] * n
    while True:
        v = regret(z, Q, lo, hi, True)
        i = arg(v)
        if method != "all" and v[i] <= t + 1e-12:
            why = "pass"
            break
        if len(path) >= min(budget, n):
            why = "pass" if v[i] <= t + 1e-12 else "limit"
            break
        j = choose(z, Q, lo, hi, w, method, seen, inc, order)
        if j is None:
            why = "blocked"
            break
        a, b = oracle(j)
        assert 0 <= a <= b <= 1
        lo[j] = a
        hi[j] = b
        seen.add(j)
        path.append(j)
    return dict(i=i, risk=v[i], path=path, status=why)


def plan(z, q, p):
    out, common, box = rules(z, q)
    queries = {}
    for m in ["active", "priced", "low", "span", "inc", "all"]:
        queries[m] = search(z, [q], lambda i: p[i], m, w=weights(z, q), inc=2)
    return dict(base=out, common=common, box=box, queries=queries)


def weights(z, q):
    return [x[0] + q * x[1] for x in z]
