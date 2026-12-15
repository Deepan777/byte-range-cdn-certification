from pathlib import Path as P
import hashlib, json, csv, platform, sys, psutil, shutil, collections as c, statistics as st, itertools as it
import os, shutil

SRC = P(__file__).resolve().parent
ROOT = SRC.parent
CONFIG = ROOT / "configs"
old = P(os.getenv("CDN_DATA_DIR", str(ROOT / "data"))).resolve()


def inputs():
    return {
        str(p.relative_to(ROOT).as_posix()): sha(p)
        for folder in [SRC, CONFIG]
        for p in sorted(folder.iterdir())
        if p.is_file() and p.suffix in (".py", ".json", ".conf")
    }


M = 2**20
K = (64, 256, 1024)
sites = ("seattle", "nha", "prn", "eag")


def sha(p):
    return hashlib.sha256(P(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(P(p).read_bytes())


def save(p, x):
    with P(p).open("x") as f:
        json.dump(x, f, indent=1)


def csvout(p, x):
    with P(p).open("x", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, list(x[0]))
        w.writeheader()
        w.writerows(x)


def stream(s, j, start, count, stable=False):
    p = old / f"inputs/{s}{j}.part"
    assert sha(p) == read(CONFIG / "fragments.json")[s + str(j)]["sha256"]
    ids = {}
    sizes = c.defaultdict(set)
    good = []
    with p.open("rb") as f:
        for i, row in enumerate(it.islice(f, 1 + start, 1 + start + count), 1 + start):
            assert row.endswith(b"\n")
            t, id, *z = row.split(b",", 8)
            op, n, r, h, a, b = map(int, z[:6])
            sizes[id].add(n)
            key = ids.setdefault(id if stable else (id, n), len(ids))
            if a == b == -1:
                a, b = 0, n - 1
            if (
                op == 1
                and 0 <= a <= b < n
                and r > 0
                and 0 <= h <= r
                and abs(r - h - b - 1 + a) <= max(512, (b + 1 - a) / 100)
            ):
                good.append((id, [key, n, a, b + 1, i, int(t)]))
    assert i == start + count
    return [x for id, x in good if not stable or len(sizes[id]) == 1]


def replay(seq, k, mb, init=None):
    w = k * 1024
    cache = {} if init is None else init.copy()
    size = sum(cache.values())
    out = []
    for key, n, a, b, *_ in seq:
        B = S = G = A = hole = ev = 0
        prev = None
        gaps = []
        hit = 0
        for x in range(a // w * w, b, w):
            tk = key, x
            l = min(n - x, w)
            if tk in cache:
                cache[tk] = cache.pop(tk)
                hit += min(b, x + l) - max(a, x)
                continue
            if x != prev:
                if prev != None:
                    hole += x - prev
                G += 1
                run = 0
            A += run // M != (run + l - 1) // M or run % M == 0
            run += l
            B += l
            S += 1
            prev = x + l
            if l <= mb * M:
                while size + l > mb * M:
                    size -= cache.pop(next(iter(cache)))
                    ev += 1
                cache[tk] = l
                size += l
        out.append((B, S, G, int(S > 0), A, hole, ev, hit, b - a))
    return out, cache
