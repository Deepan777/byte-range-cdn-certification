"""Alternative subset evaluator and raw native reconstruction. No decisions are fitted here."""

from summarize import *


def minima(z, q, t, after, price):
    # Interval rectangle vertex extrema by comparison of every pair at both q endpoints.
    n = len(z)
    best = 1e100
    fewest = n + 1
    for mask in it.product([0, 1], repeat=n):
        charge = sum(k * x for k, x in zip(mask, price))
        count = sum(mask)
        if count >= fewest and charge >= best:
            continue
        ok = set(range(n))
        for Q in q:
            lower = []
            upper = []
            for i, (B, S, G, *_) in enumerate(z):
                lo, hi = after[i] if mask[i] else (0, 1)
                lower.append(B + Q * (S * lo + G * (1 - lo)))
                upper.append(B + Q * (S * hi + G * (1 - hi)))
            ok = {
                i
                for i in ok
                if all(i == j or upper[i] <= (1 + t) * c + 1.0e-6 for j, c in enumerate(lower))
            }
            if not ok:
                break
        if ok:
            best = min(charge, best)
            fewest = min(count, fewest)
    return (fewest, best)


def independent():
    data = select(table("grid"), method="all")
    v = {(s, j, mb): z for s, j, mb, z in historical()}
    for x in data:
        z = v[x["s"], x["period"], x["mb"]]
        split = [
            {"merge": 0, "cap": (A - G) / max(1, S - G), "single": 1}[x["mode"]]
            for B, S, G, O, A in z
        ]
        q = x["d"] * x["r"] * 1048.576
        Q = [q * 0.5, 2 * q] if x["label"] == "wide" else [q]
        w = [b + q * s for b, s, *_ in z]
        count, best = minima(
            z, Q, dict(exact=0, loose=0.1).get(x["label"], 0.05), [(p, p) for p in split], w
        )
        if count == 8:
            assert x["attain"] == 0
        else:
            assert x["offline"] == count and abs(x["bestweight"] - best / sum(w)) < 1e-8
    assert len(data) == 2592
    print("Independent subset scans", len(data))


def original(s, j):
    # Assign identifiers to *every* raw row even if the demand is subsequently filtered.
    ids = {}
    seq = []
    with (old / "inputs" / f"{s}{j}.part").open("rb") as f:
        for idx, row in enumerate(it.islice(f, 36001, 42001), 36001):
            ts, key, op, size, total, h, L, H, *rest = row.split(b",")
            n = int(size)
            rid = ids.setdefault((key, n), len(ids))
            a = int(L)
            b = int(H) + 1
            if a == -1 and b == 0:
                a, b = 0, n
            y = int(total) - int(h)
            if int(op) != 1 or not (
                0 <= a < b <= n and int(total) > 0 and 0 <= int(h) <= int(total)
            ):
                continue
            if abs(y - (b - a)) * 100 <= max(51200, b - a):
                seq.append([rid, n, a, b, idx, int(ts)])
    return seq


def alt(seq, k, limit, cut, strategy):
    cache = {}
    load = 0
    events = set()
    for i, (obj, n, a, b, *_) in enumerate(seq):
        w = k << 10
        for offset in range(a - a % w, b, w):
            key = (obj, offset, min(n, offset + w))
            size = key[2] - key[1]
            if key in cache:
                if strategy != "fifo":
                    cache[key] = cache.pop(key)
                continue
            if i >= cut:
                events.add((i, *key))
            while strategy != "unbounded" and load + size > limit * M:
                load -= cache.pop(next(iter(cache)))
            cache[key] = size
            load += size
    return events, set(cache)


def raw():
    f = read("freeze.json")
    logs = table("arms")
    a = {}
    data = {}
    out = []
    history = {}
    for s in sites:
        for j in [1, 2, 3]:
            x = original(s, j)
            h = [r for r in x if r[-2] <= 36000 + (80 if j == 2 else 160)]
            assert h == hist(s, j)
            data[s, j] = x, len(h)
            if j != 2:
                continue
            y = f["decisions"][s + "2"]
            prices = []
            for i, k in enumerate(ALL):
                v = loadtag("probe-" + s + "-" + str(k))
                prices.append(v["seconds"])
                assert v["trace"] == hashlib.sha256(str(h).encode()).hexdigest()
                assert len(v["rows"]) == len(h)
                assert all(
                    r[0] == t and r[1] > 0 and r[2] == d[3] - d[2] and r[3] == 206
                    for t, (r, d) in enumerate(zip(v["rows"], h))
                )
                assert v["closed"]["payload"] == y["z"][i][0]
                assert v["epoch"] + v["seconds"] <= f["time"] and not any(v["exit"])
            count, cost = minima(y["z"], [64 * M / 1000], 0.05, y["p"], prices)
            vv = select(table("charges"), s=s, method="active")[0]
            assert count == vv["offline"] and abs(cost - vv["bestseconds"]) < 1e-9
            history[s] = len(h)
    for s, j, r, k, w in f["jobs"] + [x[1:] for x in read("plan.json")["jobs"] if x[0] == "repeat"]:
        name = f"{s}{j}-{r}-{k}-{w}"
        item = loadtag(name)
        z = next(x for x in logs if x["name"] == name)
        seq, n = data[s, j]
        N = 384 if j == 1 else 160 if j == 2 else 2048 if s == "seattle" else 512
        seq = seq[0 if w else n : n + N]
        cut = n * w
        assert item["trace"] == hashlib.sha256(str(seq).encode()).hexdigest()
        assert (item["mb"], item["d"], item["r"], item["c"], item["jitter"]) == profile(j) and item[
            "k"
        ] == k
        assert (
            f"slice {k}k;" in item["config"]
            and "max_size=" + str(item["mb"]) + "m" in item["config"]
        )
        y = [v[1] for v in item["rows"][-N:]]
        tail = sorted(y)[(95 * N + 99) // 100 - 1]
        assert abs(math.fsum(y) - z["total"]) < 1e-6 and tail == z["p95"]
        a[s, j, r, k, w] = (sum(y), tail)
        wire = set()
        for i, key, left, right, request, *_ in item["wire"]:
            u, size, start, end, *_ = seq[i]
            assert (
                u == key
                and right == min(request, size)
                and request - left == k * 1024
                and left < end
                and start < right
            )
            if i >= cut:
                wire.add((i, key, left, right))
        assert len(wire) == z["gets"] and sum(e - b for i, key, b, e in wire) == z["B"]
        stats = {}
        for m in ["lru", "fifo", "unbounded"]:
            events, keys = alt(seq, k, item["mb"], cut, m)
            stats[m] = len(events ^ wire)
            stats[m + "End"] = len(keys ^ set(map(tuple, item["keys"])))
            stats[m + "Cost"] = sum(
                u - l + item["d"] * item["r"] * M / 1000 for _, _, l, u in events
            )
            if m == "lru":
                assert stats[m] == z["rad"] and stats[m + "End"] == z["stateDiff"]
                assert abs(stats[m + "Cost"] - z["cost"]) < 0.001
        out.append(dict(name=name, site=s, j=j, **stats))
    write("alternates", out)
    for z in table("panels"):
        cond = z["cond"]
        v = []
        p = []
        for k in K:
            warm = cond == "B" or cond == "C" + str(k)
            b = [a[z["site"], z["j"], r, k, warm] for r in range(int(z["reps"]))]
            m, t = map(st.median, zip(*b))
            assert m == z["t" + str(k)] and t == z["p" + str(k)]
            v.append(m)
            p.append(t)
        assert z["winner"] == K[v.index(min(v))] and z["tail"] == K[p.index(min(p))]
    assert len(a) == 216 and sum(x["n"] for x in logs) == 97536
    print(
        "SHA-256 and independent reconstruction of 216 arms, 28 initial probes and 44 panels matched.",
        history,
    )


if __name__ == "__main__":
    if "native" not in sys.argv:
        independent()
    if "grid" not in sys.argv:
        raw()
