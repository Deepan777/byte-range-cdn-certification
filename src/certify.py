"""Width-specific independent interval verification and sequential measurement.
Use lo/hi columns for current knowledge, revealed for OFFLINE verification only.
"""

from policy import *
import math


def needed(z, Q, t, w, answers=None, prior=None, done=()):
    # answers=None returns least cost under ANY favorable completion.
    n = len(z)
    if prior is None:
        prior = [(0.0, 1.0)] * n
    L, H = zip(*prior)
    if answers is not None:
        U, V = zip(*answers)
    # For the favorable benchmark, target can return L, rival can return H.
    else:
        U, V = H, L
    assert all(x > 0 for x in w)
    panels = [(costs(z, q, L), costs(z, q, H), costs(z, q, U), costs(z, q, V)) for q in Q]
    result = []
    for i in range(n):
        for own in (0, 1):
            if own and i in done:
                continue
            req = {i} if own else set()
            good = True
            for d, a, e, f in panels:
                x = f[i] if own else a[i]
                for j in range(n):
                    if j != i and x > (1 + t) * d[j] + 1e-12 * max(1, x):
                        if j in done or x > (1 + t) * e[j] + 1e-12 * max(1, x):
                            good = False
                            break
                        req.add(j)
                if not good:
                    break
            if good:
                result.append((sum(w[j] for j in req), len(req), i, sorted(req)))
    return min(result, default=(float("inf"), n + 1, -1, []))


def optimistic(z, Q, t, w, observe, budget=7, high=False):
    n = len(z)
    a = [(0.0, 1.0)] * n
    path = []
    while True:
        v = regret(z, Q, *zip(*a), True)
        price, count, x, must = needed(z, Q, t, w, None, a, path)
        if high and x >= 0:
            best = needed(z, Q, t, w, [(h, h) for _, h in a], a, path)
            if best[2] >= 0:
                price, count, x, must = best
        if min(v) <= t + 1e-12:
            why = "pass"
            break
        if x < 0:
            why = "blocked"
            break
        if len(path) == budget:
            why = "limit"
            break
        # buy the least expensive probe on the currently cheapest plausible certificate
        j = min(must, key=lambda k: (w[k], k))
        a[j] = observe(j)
        path.append(j)
    return dict(i=arg(v), risk=min(v), path=path, status=why)


def lowerupper(z, Q, t, w, p):
    return needed(z, Q, t, w)[0], needed(z, Q, t, w, p)[0]


def residual(z, Q, i, L, H):
    return regret(z, Q, L, H, True)[i]


def center(z, q, p):
    return costs(z, q, [(x + y) / 2 for x, y in p])


def oneStep(z, Q, t, w, observe, budget):
    # Score three equally weighted hypothetical fractions for each width.
    n = len(z)
    lo = [0] * n
    hi = [1] * n
    path = []
    while True:
        r = regret(z, Q, lo, hi, True)
        i = arg(r)
        if r[i] <= t + 1e-12 or len(path) == min(n, budget):
            break
        choices = []
        for j in range(n):
            if j in path:
                continue
            count = 0
            for p in (0, 0.5, 1):
                l = lo[:]
                h = hi[:]
                l[j] = h[j] = p
                count += int(min(regret(z, Q, l, h, True)) <= t + 1e-12)
            choices.append((-count / w[j], costs(z, min(Q), lo)[j], j))
        j = min(choices)[-1]
        lo[j], hi[j] = observe(j)
        path.append(j)
    return dict(i=i, risk=r[i], status="pass" if r[i] <= t + 1e-12 else "limit", path=path)


def evaluate(z, Q, t, p, w, method, seed, budget=7, charge=None):
    order = list(range(len(z)))
    random.Random(seed).shuffle(order)
    # predeclared per-slice surrogate for policy ranking
    cost = weights(z, Q[0] if len(Q) == 1 else math.sqrt(min(Q) * max(Q)))

    def get(j):
        return p[j]

    if method in ("step", "stepW"):
        out = oneStep(z, Q, t, cost if method == "stepW" else [1] * len(z), get, budget)
    elif method in ("possible", "possibleW", "upper", "upperW"):
        out = optimistic(
            z,
            Q,
            t,
            [1] * len(z) if not method.endswith("W") else cost,
            get,
            budget,
            method.startswith("upper"),
        )
    else:
        out = search(z, Q, get, method, t, budget, cost, len(z) - 2, order)
    i = out["i"]
    path = out["path"]
    low, high = zip(*p)
    loss = residual(z, Q, i, low, high)
    assert out["status"] != "pass" or loss <= t + 1.01e-12
    return dict(
        method=method,
        k=i,
        num=len(path),
        paid=sum(w[j] for j in path) / sum(w),
        cert=int(out["status"] == "pass"),
        loss=100 * loss,
        bound=100 * out["risk"],
        path=".".join(map(str, path)),
        seconds=sum(charge[j] for j in path) if charge else "",
    )


def failed_risk(z, Q, prior, width, bounds):
    # conservative envelope for independent byte and GET error relative to ledger
    # bounds are nonnegative (delta B, delta G, delta S) with split profile independent of q
    risk = 0
    for q in Q:
        L, H = zip(*prior)
        a, b = costs(z, q, L), costs(z, q, H)
        for j in range(len(z)):
            err = bounds[j][0] + q * max(bounds[j][1:])
            a[j] -= err
            b[j] += err
        if min(a) <= 0:
            return math.inf
        risk = max(risk, max(b[width] / x - 1 for j, x in enumerate(a) if j != width))
    return risk
