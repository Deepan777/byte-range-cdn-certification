from score import *


def avg(z, key):
    return st.mean(r[key] for r in z)


def tot(z, key):
    return sum(r[key] for r in z)


def select(a, **kw):
    return [x for x in a if all(x[k] == v for k, v in kw.items())]


def matrix(f, rows):
    with open(f + "-rows.csv", "w", newline="") as fp:
        csv.writer(fp).writerows(rows)


def fmt(x):
    return f"{x:.2f}"


def audit3():
    a = []
    sg = [0, 0, 0]
    for s, j, mb, z in historical():
        v = z[1:6:2]
        for row in v:
            for i in range(3):
                sg[i] += row[i + 1]
        for d, r in profiles:
            q = d * r * M / 1000
            dec, common, box = rules(v, q)
            b = costs(v, q, [0] * 3)
            h = costs(v, q, [1] * 3)
            u = arg(b)
            w = arg(h)
            a.append(
                dict(
                    s=s,
                    j=j,
                    mb=mb,
                    d=d,
                    r=r,
                    diff=int(u != w),
                    one=int(u != dec["one"]),
                    merge=100 * (b[w] / b[u] - 1),
                    single=100 * (h[u] / h[w] - 1),
                    common=int(min(common) <= 0.05),
                    box=int(min(box) <= 0.05),
                )
            )
    write("subset", a)
    print(sg, avg(a, "merge"), avg(a, "single"))


def summarize():
    audit3()
    a = table("grid")
    out = []
    lines = []
    curve = []
    bud = []
    local = []
    mm = [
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
    names = [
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
    for label in ["fixed", "wide", "exact", "loose"]:
        g = select(a, label=label)
        for mode in ["merge", "cap", "single"]:
            t = select(g, mode=mode)
            for m in mm:
                b = select(t, method=m)
                passed = select(b, cert=1)
                n = len(b) / 216
                w = select(b, attain=1)
                row = dict(
                    label=label,
                    mode=mode,
                    method=m,
                    attain=tot(b, "attain") / n,
                    cert=tot(b, "cert") / n,
                    num=avg(b, "num"),
                    paid=100 * avg(b, "paid"),
                    offline=avg(w, "offline") if w else "",
                    best=100 * avg(w, "bestweight") if w else "",
                    gap=avg(passed, "num") - avg(passed, "offline") if passed else "",
                    wgap=100 * (avg(passed, "paid") - avg(passed, "bestweight")) if passed else "",
                    bound=avg(b, "bound"),
                    loss=avg(b, "loss"),
                )
                out.append(row)
                if label == "fixed":
                    for s in sites:
                        v = select(b, s=s)
                        local.append(
                            dict(
                                site=s,
                                mode=mode,
                                method=m,
                                num=avg(v, "num"),
                                paid=100 * avg(v, "paid"),
                                offline=avg(v, "offline"),
                                best=100 * avg(v, "bestweight"),
                                cert=avg(v, "cert"),
                                loss=avg(v, "loss"),
                            )
                        )
        if label == "fixed":
            for m, name in zip(mm, names):
                z = select(out, method=m)
                lines.append(
                    [name] + [fmt(v["num"]) for v in z] + [fmt(z[-1]["paid"]), fmt(z[-1]["loss"])]
                )
            lines.insert(
                0, ["Offline"] + [fmt(v["offline"]) for v in z] + [fmt(z[-1]["best"]), "--"]
            )
            matrix("probes", lines)
            lookup = {(s, j, mb): z for s, j, mb, z in historical()}
            for mode in ["merge", "cap", "single"]:
                t = select(g, mode=mode)
                for m in mm:
                    b = select(t, method=m)
                    bb = []
                    for row in b:
                        z = lookup[row["s"], row["period"], row["mb"]]
                        q = row["d"] * row["r"] * M / 1000
                        path = list(map(int, row["path"].split("."))) if row["path"] else []
                        p = answers(z, mode)
                        v = costs(z, q, [l for l, h in p])
                        w = weights(z, q)
                        lo = [0] * 7
                        hi = [1] * 7
                        for j in path[:3]:
                            lo[j], hi[j] = p[j]
                        r = regret(z, [q], lo, hi, True)
                        bb.append(
                            dict(
                                cert=int(min(r) <= 0.05 + 1e-12),
                                bound=100 * min(r),
                                loss=100 * (v[arg(r)] / min(v) - 1),
                                paid=100 * sum(w[j] for j in path[:3]) / sum(w),
                            )
                        )
                    bud.append(dict(mode=mode, method=m, **{k: avg(bb, k) for k in bb[0]}))
                for u in range(8):
                    curve.append(
                        dict(
                            mode=mode,
                            budget=u,
                            **{
                                m: 100
                                * st.mean(
                                    r["num"] <= u and r["cert"] == 1 for r in select(t, method=m)
                                )
                                for m in mm
                                if m != "all"
                            },
                        )
                    )
    write("efficiency", out)
    write("siteCost", local)
    write("curves", curve)
    write("budget3", bud)
    for mode in ["single", "merge", "cap"]:
        write("curve" + mode, select(curve, mode=mode))
    a = table("partial")
    x = []
    for mode in ["merge", "cap", "single"]:
        for eps in [0, 0.01, 0.025, 0.05, 0.10]:
            v = select(a, mode=mode, eps=eps)
            x.append(
                dict(
                    mode=mode, eps=eps, cert=tot(v, "cert"), num=avg(v, "num"), risk=avg(v, "risk")
                )
            )
    write("noise", x)


def charge_summary():
    mm = [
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
    names = mm
    a = table("charges")
    histlog = table("history")
    lines = []
    summary = []
    for m, name in zip(mm, names):
        v = select(a, method=m)
        r = dict(
            method=m,
            cert=4 * avg(v, "cert"),
            num=4 * avg(v, "num"),
            sec=4 * avg(v, "seconds"),
            opt=4 * avg(v, "bestseconds"),
            model=100 * avg(v, "paid"),
            bound=avg(v, "bound"),
            loss=avg(v, "loss"),
        )
        summary.append(r)
        lines.append([name] + [fmt(r[k]) for k in ("cert", "num", "sec", "bound", "loss")])
    matrix("seconds", lines)
    write("timeSummary", summary)


if __name__ == "__main__":
    summarize()
