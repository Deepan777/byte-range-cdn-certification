from display import *


def study(verify=True):
    a = table("arms")
    f = read("freeze.json")
    detail = []
    summ = []
    cases = []
    for j in (1, 2, 3):
        for s in sites:
            d = f["decisions"][s + str(j)]
            idx = d["queries"]["active"]["i"]
            r = []
            for b in range(5):
                arms = [select(a, j=j, site=s, k=k, warm=int(k == 1024), rep=b)[0] for k in K]
                t = [x["total"] for x in arms]
                p = [x["p95"] for x in arms]
                row = dict(
                    j=j,
                    site=s,
                    block=b,
                    order=".".join(
                        str(int(x["k"])) for x in sorted(arms, key=lambda y: y["epoch"])
                    ),
                    winner=K[arg(t)],
                    tail=K[arg(p)],
                    selected=K[idx],
                    risk=d["queries"]["active"]["risk"] * 100,
                    delta=100 * (t[1] / t[2] - 1),
                    tdelta=100 * (p[1] / p[2] - 1),
                    loss=100 * (t[idx] / min(t) - 1),
                    loss1=100 * (t[2] / min(t) - 1),
                    t256=t[1] / 1000,
                    t1024=t[2] / 1000,
                    tail256=p[1],
                    tail1024=p[2],
                    cpu256=arms[1]["cpu"],
                    cpu1024=arms[2]["cpu"],
                    wire=K[arg([x["obs"] for x in arms])],
                )
                r.append(row)
                detail.append(row)
            y = [x["delta"] for x in r]
            l, h = ci(y)
            v = select(table("panels"), j=j, cond="C1024", site=s)[0]
            assert math.isclose(
                v["delta"],
                100 * (st.median(x["t256"] for x in r) / st.median(x["t1024"] for x in r) - 1),
                abs_tol=1.0e-8,
            )
            assert [
                m["k"]
                for m in select(table("methods"), j=j, cond="C1024", site=s, method="probe_active")
            ] == [K[idx]]
            summ.append(
                dict(
                    j=j,
                    site=s,
                    **{"b" + str(i): p for i, p in enumerate(y)},
                    mean=st.mean(y),
                    lower=l,
                    upper=h,
                    positive=sum(x > 0 for x in y),
                    above=sum(x > 5 for x in y),
                    tailabove=sum(x["tdelta"] > 5 for x in r),
                    measured=v["delta"],
                    pooledwinner=v["winner"],
                    pooledtail=v["tail"],
                    chosen=K[idx],
                    failed=sum(x["loss"] > 5 for x in r),
                    fixedfailed=sum(x["loss1"] > 5 for x in r),
                    switchwins=sum(x["winner"] == 256 for x in r),
                    repeatRatio=100
                    * (
                        st.median(x["t256"] for x in r[1:]) / st.median(x["t1024"] for x in r[1:])
                        - 1
                    ),
                )
            )
    for j in (1, 2, 3):
        for mode in ["A", "B", "C64", "C256", "C1024"] if j != 3 else ["C1024"]:
            p = select(table("panels"), j=j, cond=mode)
            cases.append(
                [str(j) + " " + mode]
                + [int(select(p, site=s)[0]["winner"]) for s in sites]
                + [
                    fmt(avg(p, "retLoss")),
                    fmt(
                        st.mean(
                            100 * (x["t1024"] / min(x["t64"], x["t256"], x["t1024"]) - 1) for x in p
                        )
                    ),
                    sum(x["retLoss"] > 5 for x in p),
                ]
            )
    write("blocks", detail)
    write("contrasts", summ)
    matrix("starts", cases)
    matrix(
        "blockrows",
        [
            [x["site"].capitalize() if x["site"] == "seattle" else x["site"], x["j"]]
            + [fmt(x["b" + str(i)]) for i in range(5)]
            + [x["failed"]]
            for x in summ
        ],
    )
    matrix(
        "rates",
        [
            [name]
            + [
                fmt(select(table("methodSummary"), j=j, method=m, cond="C1024")[0]["tail"])
                for j in (1, 2, 3)
            ]
            + [
                fmt(select(table("methodSummary"), j=j, method=m, cond="C1024")[0][key])
                for j in (2, 3)
                for key in ["low", "high"]
            ]
            for name, m in [
                ("Fixed 64", "fix64"),
                ("Fixed 256", "fix256"),
                ("Fixed 1,024", "fix1024"),
                ("Common", "robust"),
                ("Point", "point"),
                ("Independent", "box"),
                ("Active", "probe_active"),
            ]
        ],
    )
    if not verify:
        return
    # Charge intervals on the same history were frozen before this study.
    for s in sites:
        for j in (1, 2, 3):
            d = f["decisions"][s + str(j)]
            h = hist(s, j)
            mb, delay, rate, _, _ = profile(j)
            z = [ledger(replay(h, k, mb)[0]) for k in ALL]
            assert [list(x) for x in z] == d["z"]
            rec = plan(z[1:6:2], delay * rate * M / 1000, d["p"][1:6:2])
            assert all(d[k] == v for k, v in rec.items())
    print("Recovered frozen decisions from prefixes, paired 60 comparisons and 97,536 timings.")
