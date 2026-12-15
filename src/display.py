from summarize import *


def display():
    a = table("arms")
    p = table("panels")
    x = table("pairs")
    u = table("methodSummary")
    b = table("state")
    f = table("methods")
    label = {"seattle": "Seattle", "nha": "nha", "prn": "prn", "eag": "eag"}
    m = [
        "fix64",
        "fix256",
        "fix1024",
        "expected",
        "point",
        "robust",
        "box",
        "probe_active",
        "probe_all",
        "gate",
    ]
    names = [
        "Fixed 64",
        "Fixed 256",
        "Fixed 1,024",
        "Expected",
        "Point",
        "Common",
        "Independent",
        "Active",
        "Exhaustive",
        "Gated",
    ]
    lines = []
    side = []
    for key, name in zip(m, names):
        rows = [select(u, j=j, method=key, cond="C1024")[0] for j in [1, 2, 3]]
        lines.append(
            [name]
            + [fmt(t["loss"]) for t in rows]
            + [fmt(rows[0][k]) for k in ("low", "high", "tail")]
        )
        if key in ["robust", "box", "probe_active", "probe_all"]:
            side.append(
                [name]
                + [f"{int(t['cert'])}/4" for t in rows]
                + [f"{int(t['failed'])}/{int(t['cert'])}" if t["cert"] > 0 else "--" for t in rows]
            )
    matrix("excess", lines)
    matrix("operational", side)
    lines = []
    effects = []
    serial = []
    choices = []
    for j in [1, 2, 3]:
        for s in sites:
            row = select(p, site=s, cond="C1024", j=j)[0]
            lines.append(
                [label[s] + " " + str(j)]
                + [fmt(row["t" + str(k)] / 1000) for k in K]
                + [fmt(row["p" + str(k)]) for k in K]
            )
            choices.append(
                [label[s] + " " + str(j)]
                + [
                    int(select(f, site=s, j=j, cond="C1024", method=k)[0]["k"])
                    for k in ["expected", "point", "robust", "box", "probe_active", "probe_all"]
                ]
            )
            if j in [1, 2, 3]:
                v = select(x, site=s, j=j, cond="C1024")
                effects.append(
                    [label[s] + str(j)]
                    + [
                        fmt(y)
                        for y in [
                            avg(v, "delta"),
                            row["low"],
                            row["high"],
                            row["minDelta"],
                            row["maxDelta"],
                        ]
                    ]
                    + [str(int(row["wins256"])) + "/5"]
                )
                if j == 1:
                    serial.append(
                        dict(
                            site=s,
                            mean=avg(v, "delta"),
                            minus=avg(v, "delta") - row["low"],
                            plus=row["high"] - avg(v, "delta"),
                            **{"rep" + str(i + 1): v[i]["delta"] for i in range(5)},
                        )
                    )
    matrix("native", lines)
    matrix("effects", effects)
    matrix("decisions", choices)
    write("serial", serial)
    lines = []
    init = []
    for j in (1, 2):
        for cond in ["A", "B", "C64", "C256", "C1024"]:
            v = select(p, j=j, cond=cond)

            def loss(key):
                return select(u, j=j, cond=cond, method=key)[0]["loss"]

            row = dict(
                panel=j,
                cond=cond,
                **{s: int(select(v, site=s)[0]["winner"]) for s in sites},
                **{k: loss(k) for k in ["retain", "fix1024", "probe_active", "robust", "point"]},
                over=sum(x["retLoss"] > 5 for x in v),
            )
            lines.append(
                [str(j) + " " + cond]
                + [row[s] for s in sites]
                + [fmt(row[k]) for k in ("retain", "fix1024")]
                + [row["over"]]
            )
            init.append(row)
    write("init", init)
    alt = table("alternates")
    states = []
    summary = []
    resources = []
    diag = []
    for j in [1, 2, 3]:
        data = select(a, j=j)
        cmp = select(alt, j=j)
        v = select(b, j=j, cond="C1024", frac=0)
        for r in v:
            arms = [
                next(
                    t
                    for t in data
                    if t["site"] == r["site"]
                    and t["rep"] == r["rep"]
                    and t["k"] == k
                    and t["warm"] == int(k == 1024)
                )
                for k in K
            ]
            alts = [next(t for t in cmp if t["name"] == x["name"]) for x in arms]
            diag.append(
                dict(
                    j=j,
                    site=r["site"],
                    rep=r["rep"],
                    **{
                        z: K[arg([x[z + "Cost"] for x in alts])]
                        for z in ["lru", "fifo", "unbounded"]
                    },
                    wire=r["wire"],
                    fastest=r["fastest"],
                )
            )
        states.append(
            dict(
                j=j,
                n=len(data),
                hits=tot(data, "n"),
                gets=tot(data, "gets"),
                B=tot(data, "B"),
                extra=tot(data, "extra"),
                absent=tot(data, "absent"),
                ordered=tot(data, "rad"),
                unordered=tot(data, "unordered"),
                peak=max(t["peak"] for t in data),
                above=sum(t["peak"] > t["target"] for t in data),
                removed=tot(data, "removed"),
                keydiff=tot(data, "stateDiff") / tot(data, "union"),
                payload=tot(data, "payload"),
                logical=tot(data, "logical"),
                unknown=tot(data, "unknown"),
                tmp=tot(data, "tmp"),
                fifo=tot(cmp, "fifo"),
                infinite=tot(cmp, "unbounded"),
                runs=len(v),
                modelWire=sum(t["nom"] != t["wire"] for t in v),
                wireTime=sum(t["wire"] != t["fastest"] for t in v),
            )
        )
        resources.append(
            dict(
                j=j,
                **{
                    k + suffix: func([t[k] for t in data])
                    for k in ["cpu", "proc", "rss", "rps", "diskW"]
                    for suffix, func in [("Min", min), ("Max", max), ("Med", st.median)]
                },
            )
        )
        for frac in [0, 0.001, 0.005, 0.01, 0.05, "observed"]:
            y = select(b, j=j, cond="C1024", frac=frac)
            summary.append(
                dict(
                    j=j,
                    frac=frac,
                    n=len(y),
                    inside=tot(y, "inside"),
                    cert=tot(y, "cert"),
                    violate=tot(y, "violate"),
                    contained=sum(t["cert"] and t["inside"] for t in y),
                    client=sum(t["cert"] and t["client"] > 5 for t in y),
                )
            )
    write("stateSummary", states)
    write("radii", summary)
    write("resources", resources)
    write("changewinner", diag)
    matrix(
        "resource",
        [
            [int(r["j"])]
            + [fmt(r[k]) for k in ["cpuMin", "cpuMax", "procMed", "rssMax", "rpsMed"]]
            + [fmt(r["diskWMed"] / M) if r["diskWMed"] != "" else "--"]
            for r in resources
        ],
    )
    matrix(
        "bounds",
        [
            [v["j"], str(v["frac"]) if v["frac"] == "observed" else f"{100 * v['frac']:g}%"]
            + [int(v[k]) for k in ["n", "inside", "cert", "contained", "violate", "client"]]
            for v in summary
        ],
    )
    matrix(
        "stateTable",
        [
            [v["j"]]
            + [int(v[k]) for k in ["n", "above"]]
            + [fmt(v["peak"])]
            + [int(v[k]) for k in ["extra", "absent", "unordered"]]
            + [fmt(100 * v["keydiff"])]
            for v in states
        ],
    )
    z = select(x, j=1, site="seattle", cond="C1024")
    print("Seattle (256 first=1)", [(r["order"], round(r["delta"], 2)) for r in z])
    print("prefix counts", [(s, read("freeze.json")["decisions"][s + "2"]["h"]) for s in sites])


if __name__ == "__main__":
    display()
