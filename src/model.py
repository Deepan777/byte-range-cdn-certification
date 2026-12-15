"""Seven-width deterministic replay and matched measurement diagnostics."""

from run import *
from certify import *
from collections import OrderedDict, Counter
from functools import lru_cache

profiles = [(1, 24), (1, 160), (6, 24), (8, 24), (12, 24), (12, 160)]


def write(name, rows):
    with open(name + ".csv", "w", newline="", encoding="utf8") as fp:
        w = csv.DictWriter(fp, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def index(x):
    try:
        return float(x)
    except (ValueError, TypeError):
        return x


def table(n):
    with open(n + ".csv", encoding="utf8") as f:
        return [
            {k: index(x) if k != "path" else x for k, x in r.items()} for r in csv.DictReader(f)
        ]


def loadtag(t):
    return read(P("records") / (t + ".json"))


def parts(data, k, mb, cut, emit=False):
    # Different implementation. Split by index, count starts with set differences.
    lru = OrderedDict()
    used = 0
    w = k * 1024
    out = []
    misslist = []
    evicts = 0
    B = S = G = O = A = 0
    for i, (key, n, a, b, *_) in enumerate(data):
        lost = set()
        byte = 0
        for u in range(a // w, (b - 1) // w + 1):
            pair = key, u
            if pair in lru:
                lru.move_to_end(pair)
                continue
            x = u * w
            y = min(x + w, n)
            l = y - x
            while used + l > mb * M:
                used -= lru.popitem(last=False)[1]
                evicts += 1
            lru[pair] = l
            used += l
            lost.add(u)
            byte += l
            if emit and i >= cut:
                misslist.append((i, key, x, y))
        if i < cut:
            continue
        starts = [t for t in lost if t - 1 not in lost]
        B += byte
        S += len(lost)
        G += len(starts)
        O += int(bool(lost))
        for t in starts:
            v = t + 1
            while v in lost:
                v += 1
            A += math.ceil((min(n, v * w) - t * w) / max(w, M))
    return [B, S, G, O, A], misslist, set((id, u * w, u * w + l) for (id, u), l in lru.items())


def generate():
    dump = []
    for s, j in it.product(sites, (1, 2, 3)):
        data = stream(s, j, 0, 36000, True)
        cut = sum(v[4] <= 6000 for v in data)
        for mb, k in it.product(K, ALL):
            z = parts(data, k, mb, cut)[0]
            assert z[1] >= z[4] >= z[2] >= z[3]
            dump.append(
                dict(site=s, period=j, mb=mb, k=k, **dict(zip(["B", "S", "G", "O", "A"], z)))
            )
        print(s, j, len(dump), flush=True)
    write("ledgers7", dump)


def historical():
    a = table("ledgers7")
    for ix in range(0, len(a), 7):
        v = a[ix : ix + 7]
        x = v[0]
        yield (
            x["site"],
            int(x["period"]),
            int(x["mb"]),
            [[int(y[k]) for k in ["B", "S", "G", "O", "A"]] for y in v],
        )


def answers(z, mode):
    p = []
    for B, S, G, O, A, *_ in z:
        x = {"single": 1, "merge": 0, "cap": (A - G) / (S - G) if S != G else 0}[mode]
        p.append((x, x))
    return p


def all_trials(z, Q, t, p, seed, seconds=None):
    n = len(z)
    w = weights(z, math.sqrt(min(Q) * max(Q)))
    unit = needed(z, Q, t, [1] * n, p)
    opt = needed(z, Q, t, w, p)
    cost = needed(z, Q, t, seconds, p)[0] if seconds else 0
    optimistic_lb = needed(z, Q, t, [1] * n)[0]
    assert optimistic_lb <= unit[0]
    for method in (
        "all",
        "inc",
        "span",
        "cheap",
        "low",
        "active",
        "priced",
        "possible",
        "possibleW",
        "upper",
        "upperW",
        "step",
        "stepW",
        "random",
    ):
        times = 128 if seconds else 16
        for repeat in range(times if method == "random" else 1):
            row = evaluate(z, Q, t, p, w, method, seed + repeat, n, seconds)
            attainable = unit[2] != -1
            if row["cert"]:
                assert (
                    attainable and row["num"] >= unit[0] and row["paid"] + 1e-9 >= opt[0] / sum(w)
                )
                if seconds:
                    assert row["seconds"] + 1e-9 >= cost
            if method not in ("inc", "possible", "possibleW", "upper", "upperW"):
                assert row["cert"] == int(attainable)
            yield dict(
                seed=seed + repeat,
                attain=int(attainable),
                offline=unit[0] if attainable else "",
                bestweight=opt[0] / sum(w) if attainable else "",
                bestseconds=cost if seconds and attainable else "",
                lb=optimistic_lb if math.isfinite(optimistic_lb) else "",
                **row,
            )


def summary():
    out = []
    seed = 2390
    noise = []
    for s, j, mb, z in historical():
        for d, r in profiles:
            q = d * r * M / 1000
            for mode in ["merge", "single", "cap"]:
                p = answers(z, mode)
                for label, Q, t in [
                    ("fixed", [q], 0.05),
                    ("wide", [q / 2, 2 * q], 0.05),
                    ("exact", [q], 0),
                    ("loose", [q], 0.10),
                ]:
                    seed += 150
                    for row in all_trials(z, Q, t, p, seed):
                        out.append(
                            dict(s=s, period=j, mb=mb, d=d, r=r, mode=mode, label=label, **row)
                        )
                for eps in (0, 0.01, 0.025, 0.05, 0.10):
                    partial = [(max(l - eps, 0), min(u + eps, 1)) for l, u in p]
                    v = search(z, [q], lambda i: partial[i])
                    noise.append(
                        dict(
                            s=s,
                            j=j,
                            mb=mb,
                            d=d,
                            r=r,
                            mode=mode,
                            eps=eps,
                            cert=int(v["status"] == "pass"),
                            num=len(v["path"]),
                            risk=100 * v["risk"],
                        )
                    )
    write("grid", out)
    write("partial", noise)


def native_charges():
    out = []
    histlog = []
    x = read("freeze.json")
    for si, s in enumerate(sites):
        y = x["decisions"][s + "2"]
        z = y["z"]
        q = 64 * M / 1000
        a = []
        h = hist(s, 2) if (old / "inputs" / f"{s}2.part").exists() else None
        for i, k in enumerate(ALL):
            v = loadtag(f"probe-{s}-{k}")
            r, miss, _ = parts(h, k, 128, 0, True) if h else (z[i][:5], [], set())
            assert r == z[i][:5] or k > 1024 and r[:4] == z[i][:4]
            assert not h or [tuple(row[:4]) for row in v["wire"]] == miss
            assert not h or support(v, h, k, 128) == tuple(y["p"][i])
            assert v["epoch"] < x["time"]
            a.append(v["seconds"])
            histlog.append(
                dict(
                    s=s,
                    k=k,
                    rows=y["h"],
                    B=r[0],
                    S=r[1],
                    G=r[2],
                    seconds=v["seconds"],
                    stamp=v["epoch"],
                )
            )
        times = [r["stamp"] for r in histlog[-7:]]
        path = y["active"]["path"]
        assert sorted(range(7), key=times.__getitem__)[: len(path)] == path
        for row in all_trials(z, [q], 0.05, y["p"], 7000 + si * 1000, a):
            if row["method"] == "active":
                assert row["path"] == ".".join(str(i) for i in path)
            out.append(dict(s=s, **row))
    write("charges", out)
    write("history", histlog)
