from bench import *
from policy import *


def hist(s, j):
    return stream(s, j, 36000, 80 if j == 2 else 160)


def profile(j):
    return [(64, 1, 160, 1, 0), (128, 1, 64, 2, 0), (256, 1, 512, 4, 0.5)][j - 1]


def datafor(s, j, warm):
    n = 384 if j == 1 else 160 if j == 2 else 2048 if s == "seattle" else 512
    h = hist(s, j)
    a = stream(s, j, 36000, 6000)
    assert a[: len(h)] == h and len(a) >= n + len(h)
    return a[0 if warm else len(h) : len(h) + n], len(h) if warm else 0


def support(x, h, k, mb):
    seen = set()
    check = []
    for i, (id, n, a, b, *_) in enumerate(h):
        w = k * 1024
        for l in range(a // w * w, b, w):
            if (id, l) in seen:
                continue
            check.append([i, id, l, min(n, l + w), l + w])
            seen.add((id, l))
    z = ledger(replay(h, k, mb)[0])
    return (1, 1) if z[1] > z[2] and z[6] == 0 and check == [r[:5] for r in x["wire"]] else (0, 1)


def design():
    rng = random.Random(141214)
    out = {}
    jobs = []
    for j in [2, 1, 3]:
        for s in sites:
            mb, d, r, c1, J = profile(j)
            h = hist(s, j)
            q = d * r * M / 1000
            z = [ledger(replay(h, k, mb)[0]) for k in ALL]
            p = [(1, 1)] * 7
            active = None
            if j == 2:

                def oracle(i):
                    k = ALL[i]
                    v = measure(f"probe-{s}-{k}", h, k, mb, d, r)
                    p[i] = support(v, h, k, mb)
                    return p[i]

                active = search(z, [q], oracle, inc=5)
                left = [i for i in range(7) if i not in active["path"]]
                rng.shuffle(left)
                for i in left:
                    oracle(i)
            out[s + str(j)] = dict(h=len(h), z=z, p=p, active=active, **plan(z[1:6:2], q, p[1:6:2]))
    for j in [1, 2, 3]:
        for rep in range(5 if j == 1 else 1):
            order = list(sites)
            rng.shuffle(order)
            for s in order:
                arms = [
                    (k, w)
                    for k in K
                    for w in (0, 1)
                    if w == int(k == 1024) or j != 3 and (rep == 0 or s == "seattle")
                ]
                rng.shuffle(arms)
                jobs.extend([[s, j, rep, k, w] for k, w in arms])
    return dict(inputs=inputs(), decisions=out, jobs=jobs, time=time.time())


def tag(s, j, rep, k, w):
    return f"{s}{j}-{rep}-{k}-{w}"


def native():
    if not P("freeze.json").exists():
        save("freeze.json", design())
        P("freeze.sha256").write_text(sha("freeze.json"))
    x = read("freeze.json")
    assert sha("freeze.json") == P("freeze.sha256").read_text() and inputs() == x["inputs"]
    for s, j, rep, k, w in x["jobs"]:
        name = tag(s, j, rep, k, w)
        if P("records", name + ".json").exists():
            continue
        seq, cut = datafor(s, j, w)
        measure(name, seq, k, *profile(j), cut=cut)
