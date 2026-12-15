"""Compare orders on serial wire observations. Never import the HTTP proxy as a client."""

from summarize import *
from crosscheck import minima, original, alt
from campaign import schedule

width_sets = {3: K, 5: ALL[1:6], 7: ALL}
modes = ["merged", "cap", "single", "narrow", "tier"]
methods = [
    "all",
    "inc",
    "random",
    "cheap",
    "low",
    "span",
    "active",
    "priced",
    "possible",
    "possibleW",
    "upper",
    "upperW",
    "step",
    "stepW",
]
labels = [
    "Exhaustive",
    "Incumbent",
    "Random",
    "Least price",
    "Leftmost",
    "Largest span",
    "Active",
    "Priced",
    "Favorable",
    "Fav. priced",
    "Predict",
    "Pred. priced",
    "One step",
    "Step priced",
]
q = 64 * M / 1000


def mapped(mode, k):
    if mode == "narrow":
        return "cap" if k < 256 else "single"
    if mode == "tier":
        return "merged" if k <= 256 else "cap"
    return mode


def probeAudit(s, k, mode, name):
    v = loadtag(name)
    h = hist(s, 2)
    assert h == [e for e in original(s, 2) if e[4] <= 36080]
    assert (v["k"], v["mb"], v["d"], v["r"], v["c"], v["mode"]) == (k, 128, 1, 64, 1, mode)
    assert not any(v["exit"]) and not v.get("failure") and v["seconds"] > 0 and v["cut"] == 0
    assert v["trace"] == hashlib.sha256(str(h).encode()).hexdigest()
    assert len(v["rows"]) == len(h)
    for i, (rr, (key, n, l, r, *_)) in enumerate(zip(v["rows"], h)):
        assert rr[0] == i and rr[1] > 0 and rr[2:5] == [r - l, 206, f"bytes {l}-{r - 1}/{n}"]
    z, expect, keys = parts(h, k, 128, 0, True)
    miss, _ = alt(h, k, 128, 0, "lru")
    assert miss == set(expect) and len(keys) == len(expect)
    obs = []
    for i, obj, a, b, end, *_ in v["wire"]:
        assert obj == h[i][0] and b == min(h[i][1], end) and a % (k * 1024) == 0
        assert 0 <= a < b <= h[i][1]
        if mode == "cap":
            assert b - a <= max(M, k * 1024)
        for left in range(a, b, k * 1024):
            obs.append((i, obj, left, min(b, left + k * 1024)))
    assert Counter(obs) == Counter(expect)
    B, S, G, O, A = z
    N = len(v["wire"])
    assert N == {"single": S, "native": S, "merged": G, "cap": A}[mode] and B == sum(
        r[3] - r[2] for r in v["wire"]
    )
    if mode != "native":
        ledgerrows = [[int(k) for k in line.split()] for line in v["logs"]["ref"].splitlines()]
        assert (
            [t[0] for t in ledgerrows] == list(range(len(h)))
            and sum(t[1] for t in ledgerrows) == N
            and not sum(t[2] for t in ledgerrows)
        )
    return dict(
        site=s,
        k=k,
        mode=mode,
        rows=len(h),
        seconds=v["seconds"],
        epoch=v["epoch"],
        B=B,
        S=S,
        G=G,
        N=N,
        alpha=(N - G) / (S - G) if S > G else 0,
        requests=sum(r[1] for r in v["rows"]) / 1000,
    )


def measured():
    obs = []
    for job in schedule():
        if job[0] != "http":
            continue
        _, s, k, m = job
        obs.append(probeAudit(s, k, m, f"ref-{s}-{k}-{m}"))
    assert len(obs) == 84 and all(
        u["epoch"] + u["seconds"] < v["epoch"] for u, v in zip(obs, obs[1:])
    )
    write("http_obs", obs)
    return obs


def masked():
    obs = table("http_obs")
    # Direction and cost are independent of answers that have not been revealed.
    out = []
    seed = 66101
    for s, (n, ks), mode in it.product(sites, width_sets.items(), modes):
        data = [select(obs, site=s, k=k, mode=mapped(mode, k))[0] for k in ks]
        z = [[int(x[k]) for k in ("B", "S", "G")] for x in data]
        prices = [x["seconds"] for x in data]
        w = weights(z, q)
        a = [x["alpha"] for x in data]
        actual = costs(z, q, a)
        for t, eps in it.product([0, 0.05, 0.10], [0, 0.05]):
            p = [(max(x - eps, 0), min(x + eps, 1)) for x in a]
            best = needed(z, [q], t, prices, p)
            unit = needed(z, [q], t, [1] * n, p)
            model = needed(z, [q], t, w, p)
            count, seconds = minima(z, [q], t, p, prices)
            ok = best[2] >= 0
            assert (not ok and count == n + 1) or (
                count == unit[0] and math.isclose(seconds, best[0])
            )
            assert count == minima(z, [q], t, p, w)[0]
            if ok:
                assert math.isclose(minima(z, [q], t, p, w)[1], model[0])
            seed += 100
            for m in methods:
                for h in range(64 if m == "random" else 1):
                    if m == "inc":
                        d = search(z, [q], lambda i: p[i], m, t, n, w, ks.index(1024))
                        i = d["i"]
                        path = d["path"]
                        row = dict(
                            method=m,
                            k=i,
                            num=len(path),
                            paid=sum(w[k] for k in path) / sum(w),
                            cert=int(d["status"] == "pass"),
                            loss=100 * regret(z, [q], *zip(*p), True)[i],
                            bound=100 * d["risk"],
                            path=".".join(map(str, path)),
                            seconds=sum(prices[k] for k in path),
                        )
                    else:
                        row = evaluate(z, [q], t, p, w, m, seed + h, n, prices)
                    i = row["k"]
                    path = list(map(int, row["path"].split("."))) if row["path"] else []
                    assert len(set(path)) == len(path) == row["num"]
                    assert abs(row["seconds"] - sum(prices[j] for j in path)) < 1e-8
                    cond = [p[j] if j in path else (0, 1) for j in range(n)]
                    risk = regret(z, [q], *zip(*cond), True)
                    assert row["cert"] == int(risk[i] <= t + 1e-12)
                    if m != "inc":
                        assert row["cert"] == int(ok)
                    if row["cert"]:
                        assert ok and row["seconds"] + 1e-9 >= seconds and row["num"] >= count
                    if m == "inc" and path:
                        assert ks[path[0]] == 1024
                    out.append(
                        dict(
                            site=s,
                            n=n,
                            mode=mode,
                            t=t,
                            eps=eps,
                            seed=seed + h,
                            attain=int(ok),
                            offline=count if ok else "",
                            cheapest=seconds if ok else "",
                            modelopt=model[0] / sum(w) if ok else "",
                            chosen=ks[i],
                            observedLoss=100 * (actual[i] / min(actual) - 1),
                            **row,
                        )
                    )
    write("http_paths", out)


def summarize_http():
    paths = table("http_paths")
    groups = defaultdict(list)
    summary = []
    for x in paths:
        groups[x["n"], x["mode"], x["t"], x["eps"], x["method"]].append(x)
    for (n, mode, t, eps, m), v in groups.items():
        p = select(v, cert=1)
        feasible = select(v, attain=1)
        assert len(v) == (256 if m == "random" else 4)
        summary.append(
            dict(
                n=n,
                mode=mode,
                t=t,
                eps=eps,
                method=m,
                cert=4 * avg(v, "cert"),
                num=avg(v, "num"),
                seconds=avg(v, "seconds"),
                model=100 * avg(v, "paid"),
                attain=4 * avg(v, "attain"),
                minN=avg(feasible, "offline") if feasible else "",
                minT=avg(feasible, "cheapest") if feasible else "",
                nGap=avg(p, "num") - avg(p, "offline") if p else "",
                tGap=avg(p, "seconds") - avg(p, "cheapest") if p else "",
                loss=avg(v, "observedLoss"),
                bound=avg(v, "bound"),
            )
        )
    write("http_summary", summary)
    primary = select(summary, n=7, t=0.05, eps=0)
    lines = []
    costlines = []
    for m, label in zip(methods, labels):
        v = [select(primary, method=m, mode=k)[0] for k in modes]
        lines.append(
            [label] + [fmt(x["num"]) for x in v] + [fmt(avg(v, "seconds")), fmt(avg(v, "loss"))]
        )
        costlines.append(
            [label]
            + [fmt(x["seconds"]) for x in v]
            + [int(sum(x["cert"] for x in v)), fmt(avg(v, "bound"))]
        )
    lines.insert(0, ["Offline"] + [fmt(x["minN"]) for x in v] + [fmt(avg(v, "minT")), "--"])
    costlines.insert(0, ["Offline"] + [fmt(x["minT"]) for x in v] + ["--", "--"])
    matrix("httpcounts", lines)
    matrix("httpcosts", costlines)
    comparisons = []
    for n, t, eps in it.product((3, 5, 7), (0, 0.05, 0.1), (0, 0.05)):
        v = select(summary, n=n, t=t, eps=eps)
        a = select(v, method="active")
        comparisons.append(
            [n, int(t * 100), int(eps * 100), int(sum(x["cert"] for x in a))]
            + [
                fmt(avg(select(v, method=m), "num"))
                for m in ["active", "low", "span", "step", "random"]
            ]
        )
    matrix("sensitivity", comparisons)
    matches = []
    for s, mode in it.product(sites, modes):
        z = {
            m: groups[7, mode, 0.05, 0, m][sites.index(s)]
            for m in ["active", "low", "span", "step", "upper", "priced"]
        }
        v = z["active"]
        matches.append(
            dict(
                site=s,
                mode=mode,
                **{m: v1["path"] for m, v1 in z.items()},
                offline=v["offline"],
                activeN=v["num"],
                activeT=v["seconds"],
                cheapest=v["cheapest"],
                lowN=z["low"]["num"],
                spanN=z["span"]["num"],
            )
        )
    write("http_matched", matches)
    print("Masked HTTP", len(paths), len(summary), "cells", len(matches), "primary site-mode pairs")
    print("Active and offline mean counts", avg(matches, "activeN"), avg(matches, "offline"))


if __name__ == "__main__":
    if "cached" not in sys.argv:
        measured()
    masked()
    summarize_http()
