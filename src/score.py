from model import *
from collections import Counter, defaultdict
import math

datafor = lru_cache(None)(datafor)


def pct(v, t=0.95):
    return sorted(v)[math.ceil(len(v) * t) - 1]


def ci(v):
    vals = [st.mean(x) for x in it.product(v, repeat=len(v))]
    return [pct(vals, 0.025), pct(vals, 0.975)]


def calc(s, j, r, k, warm):
    name = tag(s, j, r, k, warm)
    x = loadtag(name)
    seq, cut = datafor(s, j, warm)
    assert x["cut"] == cut and hashlib.sha256(str(seq).encode()).hexdigest() == x["trace"]
    assert len(seq) == len(x["rows"]) and all(
        rr[0] == i and rr[1] > 0 and rr[2:5] == [b - a, 206, f"bytes {a}-{b - 1}/{n}"]
        for i, (rr, (key, n, a, b, *_)) in enumerate(zip(x["rows"], seq))
    )
    assert not any(x["exit"])
    mb, d, rate, clients, J = profile(j)
    q = d * rate * M / 1000
    z, exp, keys = parts(seq, k, mb, cut, True)
    act = [tuple(y[:4]) for y in x["wire"] if y[0] >= cut]
    for i, id, a, b in act:
        key, N, l, u = seq[i][:4]
        assert id == key and a % (1024 * k) == 0 and b == min(a + k * 1024, N) and a < u and b > l
    assert len(act) == len(set(act))
    count = len(act)
    B = sum(y - x0 for i, key, x0, y in act)
    per = Counter(i for i, *_ in act)
    hits = len(seq) - cut - len(per)
    missing = set(exp) - set(act)
    extra = set(act) - set(exp)
    rad = len(missing) + len(extra)
    endset = set(map(tuple, x["keys"]))
    assert sum(u - l for key, l, u in endset) == x["closed"].get("payload", 0)
    expected = Counter((k, x) for i, k, x, b in exp)
    actual = Counter((k, x) for i, k, x, b in act)
    # Distinguish discordance by demand and discordance after discarding order.
    bet = sum((actual - expected).values()) + sum((expected - actual).values())
    cost = z[0] + q * z[1]
    obs = B + q * count
    assert abs(cost - obs) <= rad * (k * 1024 + q) + 0.01
    steps = sum((u - 1) // (k * 1024) - l // (k * 1024) + 1 for _, _, l, u, *_ in seq[cut:])
    y = [v[1] for v in x["rows"][cut:]]
    mon = x["samples"]
    procs = defaultdict(list)
    for sample in mon:
        for _, pid, cpu, *_ in sample[-1]:
            procs[pid].append(cpu)
    return dict(
        name=name,
        site=s,
        j=j,
        rep=r,
        k=k,
        warm=warm,
        n=len(y),
        epoch=x["epoch"],
        total=sum(y),
        p95=pct(y),
        median=st.median(y),
        p99=pct(y, 0.99) if len(y) >= 1000 else "",
        rps=len(y) / x["seconds"],
        hit=hits / len(y),
        B=B,
        gets=count,
        refB=z[0],
        refS=z[1],
        refG=z[2],
        cost=cost,
        obs=obs,
        extra=len(extra),
        absent=len(missing),
        rad=rad,
        unordered=bet,
        access=steps,
        endkeys=len(endset),
        stateDiff=len(keys ^ endset),
        union=len(keys | endset),
        peak=max(row[2] for row in x["disk"]) / M,
        target=mb,
        removed=sum(row[-1] for row in x["disk"]),
        logical=x["closed"]["total"],
        payload=x["closed"].get("payload", 0),
        unknown=x["closed"].get("unknown", 0),
        tmp=x["closed"].get("temporary", 0),
        cpu=st.mean(v[1] for v in mon),
        proc=sum(max(v) - min(v) for v in procs.values()),
        rss=max(sum(v[3] for v in row[-1]) for row in mon) / M,
        diskW=mon[-1][5] - mon[0][5] if mon[-1][5] != None else "",
    )


def choice_rows(data, free):
    panels = []
    details = []
    intervals = []
    pairs = []
    for j in (1, 2, 3):
        for s in sites:
            z = [x for x in data if x["site"] == s and x["j"] == j]
            panel = s + str(j)
            d = free["decisions"][panel]
            choices = d["base"].copy()
            for m, v in d["queries"].items():
                choices["probe_" + m] = v["i"]
            choices["gate"] = (
                choices["probe_active"] if d["queries"]["active"]["status"] == "pass" else 2
            )
            for cond in ["A", "B", "C64", "C256", "C1024"] if j != 3 else ["C1024"]:
                reps = 5 if cond == "C1024" or (j == 1 and s == "seattle") else 1
                arms = [
                    [
                        next(
                            x
                            for x in z
                            if x["rep"] == r
                            and x["k"] == k
                            and x["warm"] == int(cond in ("B", "C" + str(k)))
                        )
                        for k in K
                    ]
                    for r in range(reps)
                ]
                med = lambda key: [st.median(a[i][key] for a in arms) for i in range(3)]
                v = med("total")
                p = med("p95")
                if cond.startswith("C"):
                    inc = K.index(int(cond[1:]))
                else:
                    inc = 2
                ratios = [100 * (a[1]["total"] / a[2]["total"] - 1) for a in arms]
                for rep, a in enumerate(arms):
                    obs = [x["obs"] for x in a]
                    nom = [x["cost"] for x in a]
                    measured = [x["total"] for x in a]
                    rad = [x["rad"] for x in a]
                    pairs.append(
                        dict(
                            site=s,
                            j=j,
                            cond=cond,
                            rep=rep,
                            delta=ratios[rep],
                            order=int(a[1]["epoch"] < a[2]["epoch"]),
                            winner=K[arg(measured)],
                            retention=100 * (a[inc]["total"] / min(measured) - 1),
                        )
                    )
                    for frac in [0, 0.001, 0.005, 0.01, 0.05, "observed"]:
                        Q = profile(j)[1] * profile(j)[2] * M / 1000
                        num = (
                            rad
                            if frac == "observed"
                            else [math.floor(x["access"] * frac) for x in a]
                        )
                        err = [n * (k * 1024 + Q) for n, k in zip(num, K)]
                        L = [c - e for c, e in zip(nom, err)]
                        H = [c + e for c, e in zip(nom, err)]
                        # Division-free robust threshold test. No certificate with nonpositive lower cost.
                        cert = [
                            i
                            for i in range(3)
                            if min(L) > 0 and all(H[i] <= 1.05 * L[t] for t in range(3) if i != t)
                        ]
                        i = min(cert, key=nom.__getitem__) if cert else arg(nom)
                        inside = all(x >= y for x, y in zip(num, rad))
                        loss = 100 * (obs[i] / min(obs) - 1)
                        if inside and cert:
                            assert loss <= 5 + 1e-8
                        intervals.append(
                            dict(
                                site=s,
                                j=j,
                                cond=cond,
                                rep=rep,
                                frac=frac,
                                inside=int(inside),
                                cert=int(bool(cert)),
                                loss=loss,
                                violate=int(bool(cert) and loss > 5 + 1e-8),
                                client=100 * (measured[i] / min(measured) - 1),
                                nom=K[arg(nom)],
                                wire=K[arg(obs)],
                                fastest=K[arg(measured)],
                            )
                        )
                ci0 = ci(ratios) if reps > 1 else ["", ""]
                panels.append(
                    dict(
                        site=s,
                        j=j,
                        cond=cond,
                        reps=reps,
                        n=arms[0][0]["n"],
                        t64=v[0],
                        t256=v[1],
                        t1024=v[2],
                        p64=p[0],
                        p256=p[1],
                        p1024=p[2],
                        winner=K[arg(v)],
                        tail=K[arg(p)],
                        inc=K[inc],
                        retLoss=100 * (v[inc] / min(v) - 1),
                        delta=100 * (v[1] / v[2] - 1),
                        wins256=sum(u < 0 for u in ratios),
                        low=ci0[0],
                        high=ci0[1],
                        minDelta=min(ratios),
                        maxDelta=max(ratios),
                    )
                )
                for name, i in dict(
                    choices, retain=inc, fix64=0, fix256=1, fix1024=2, oracle=arg(v)
                ).items():
                    bound = (
                        d["queries"][name[6:]]["risk"]
                        if name.startswith("probe_")
                        else d["common"][i]
                        if name == "robust"
                        else d["box"][i]
                        if name == "box"
                        else None
                    )
                    details.append(
                        dict(
                            site=s,
                            j=j,
                            cond=cond,
                            method=name,
                            k=K[i],
                            loss=100 * (v[i] / min(v) - 1),
                            tail=100 * (p[i] / min(p) - 1),
                            cert=int(bound <= 0.05 + 1e-12) if bound != None else "",
                            bound=100 * bound if bound != None else "",
                            seconds=v[i] / 1000,
                        )
                    )
    write("panels", panels)
    write("methods", details)
    write("state", intervals)
    write("pairs", pairs)
    agg = []
    for j, cond, m in sorted(set((r["j"], r["cond"], r["method"]) for r in details)):
        a = [r for r in details if (r["j"], r["cond"], r["method"]) == (j, cond, m)]
        assert len(a) == 4
        y = [x["loss"] for x in a]
        l, h = ci(y)
        agg.append(
            dict(
                j=j,
                cond=cond,
                method=m,
                wins=y.count(0),
                loss=st.mean(y),
                low=l,
                high=h,
                worst=max(y),
                tail=st.mean(x["tail"] for x in a),
                cert=sum(x["cert"] == 1 for x in a),
                failed=sum(x["cert"] == 1 and x["loss"] > 5 for x in a),
            )
        )
    write("methodSummary", agg)


def score():
    x = read("freeze.json")
    assert sha("freeze.json") == P("freeze.sha256").read_text()
    assert inputs() == x["inputs"]
    from campaign import schedule, verify_input

    verify_input()
    a = read("plan.json")
    assert sha("plan.json") == P("plan.sha256").read_text()
    assert inputs() == a["inputs"] and a["jobs"] == schedule()
    data = [calc(*job) for job in x["jobs"]] + [
        calc(*job[1:]) for job in a["jobs"] if job[0] == "repeat"
    ]
    assert len(data) == 216 and data[120]["epoch"] >= x["time"]
    assert min(row["epoch"] for row in data) > x["time"]
    assert all(b["epoch"] > a["epoch"] for a, b in zip(data, data[1:]))
    write("arms", data)
    choice_rows(data, x)


if __name__ == "__main__":
    score()
