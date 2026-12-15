from httpstudy import *


def audit(wire=True):
    a = []
    z = [list(ledger(replay(hist("seattle", 2), k, 128)[0])) for k in ALL]
    names = ["active", "low", "span", "all"]
    order = 0
    for task in schedule():
        if task[0] != "timed":
            continue
        _, b, m = task
        tag0 = f"wall-{b}-{m}"
        x = loadtag(tag0)
        name = x["base"]
        assert x["epoch"] > order and not x["exit"] and (b, m) == (x["b"], x["method"])
        order = x["epoch"] + x["elapsed"]
        y = loadtag(name + "-out")
        p = y["probes"]
        assert y["z"] == z
        got = []

        def oracle(j):
            i = len(got)
            k, t, wall, u = p[i]
            assert ALL[j] == k
            v = loadtag(name + "-" + str(k))
            assert (
                v["seconds"] == t
                and wall >= t
                and v["epoch"] >= x["epoch"]
                and v["epoch"] + t < order
            )
            if wire:
                probeAudit("seattle", k, "native", name + "-" + str(k))
                assert list(support(v, hist("seattle", 2), k, 128)) == u
            assert u == [1, 1] and not any(v["exit"])
            got.append(k)
            return u

        ans = search(z, [q], oracle, method=m, w=weights(z, q), inc=5)
        assert ans == y["ans"] and len(p) == len(got) and ans["status"] == "pass"
        assert x["elapsed"] > sum(r[2] for r in p)
        a.append(
            dict(
                block=b,
                method=m,
                sequence=".".join(map(str, got)),
                num=len(got),
                selected=ALL[ans["i"]],
                risk=100 * ans["risk"],
                elapsed=x["elapsed"],
                service=sum(r[1] for r in p),
                other=x["elapsed"] - sum(r[1] for r in p),
                lifecycle=sum(r[2] for r in p),
                driver=x["elapsed"] - sum(r[2] for r in p),
                start=x["epoch"],
            )
        )
    write("wall", a)
    summary = []
    lines = []
    pairs = []
    for m, label in zip(names, ["Active", "Leftmost", "Largest span", "Exhaustive"]):
        v = select(a, method=m)
        base1 = select(a, method="all")
        act = select(a, method="active")
        y = [x["elapsed"] for x in v]
        ratios = [100 * (1 - x["elapsed"] / b["elapsed"]) for x, b in zip(v, base1)]
        actdelta = [x["elapsed"] - z["elapsed"] for x, z in zip(v, act)]
        l, u = ci(ratios)
        g, h = ci(actdelta)
        assert len(v) == 5
        row = dict(
            method=m,
            mean=st.mean(y),
            median=st.median(y),
            low=min(y),
            high=max(y),
            service=avg(v, "service"),
            other=avg(v, "other"),
            meanSaving=st.mean(ratios),
            lower=l,
            upper=u,
            diff=st.mean(actdelta),
            diffLow=g,
            diffHigh=h,
            activeFaster=sum(x > 0 for x in actdelta),
            probes=avg(v, "num"),
        )
        summary.append(row)
        lines.append(
            [label, int(row["probes"])]
            + [fmt(row[k]) for k in ["mean", "service", "other", "median", "low", "high"]]
        )
    for i in range(5):
        v = [select(a, block=i, method=m)[0]["elapsed"] for m in names]
        pairs.append([i + 1] + list(map(fmt, v)) + [fmt(100 * (1 - v[0] / v[3]))])
    matrix("wallblocks", pairs)
    matrix("duration", lines)
    write("wallstats", summary)
    print("Timed campaigns", len(a), "episodes", sum(x["num"] for x in a))


if __name__ == "__main__":
    audit("cached" not in sys.argv)
