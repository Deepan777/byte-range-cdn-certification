from run import *
import traceback


def schedule():
    r = random.Random(141203)
    jobs = []
    for block in range(1, 5):
        for j in (2, 3):
            order = list(sites)
            r.shuffle(order)
            for s in order:
                ks = list(K)
                r.shuffle(ks)
                for k in ks:
                    jobs.append(["repeat", s, j, block, k, int(k == 1024)])
    for b in range(5):
        order = ["low", "span", "active", "all"]
        r.shuffle(order)
        jobs.extend(["timed", b, m] for m in order)
    ref = [["http", s, k, m] for s, k, m in it.product(sites, ALL, ["single", "merged", "cap"])]
    r.shuffle(ref)
    jobs += ref
    return jobs


def verify_input():
    x = read("freeze.json")
    assert sha("freeze.json") == P("freeze.sha256").read_text()
    assert inputs() == x["inputs"]
    assert sha(old / "proxy/nginx.exe") == read(CONFIG / "nginx.json")["binary"]


def driver(base, method):
    h = hist("seattle", 2)
    q = 64 * M / 1000
    z = [ledger(replay(h, k, 128)[0]) for k in ALL]
    details = []

    def test(i):
        k = ALL[i]
        t = clock()
        x = measure(base + "-" + str(k), h, k, 128, 1, 64)
        b = support(x, h, k, 128)
        details.append([k, x["seconds"], clock() - t, b])
        return b

    ans = search(z, [q], test, method=method, w=weights(z, q), inc=5)
    save(P("records") / (base + "-out.json"), dict(ans=ans, probes=details, z=z))


def timed(b, m):
    key = f"wall-{b}-{m}"
    dest = P("records") / (key + ".json")
    if dest.exists():
        return
    base = key + "-" + str(time.time_ns())
    start = time.time()
    t = clock()
    child = sp.run(
        [sys.executable, "-B", str(SRC / "campaign.py"), "child", base, m],
        capture_output=True,
        creationflags=sp.CREATE_NO_WINDOW,
    )
    duration = clock() - t
    info = dict(
        b=b,
        method=m,
        base=base,
        epoch=start,
        elapsed=duration,
        exit=child.returncode,
        out=child.stdout.decode(errors="replace"),
        err=child.stderr.decode(errors="replace"),
    )
    if child.returncode:
        save(dest.with_name("failed-" + base + ".json"), info)
        raise RuntimeError(str(info)[-1100:])
    save(dest, info)
    print(key, round(duration, 2), flush=True)


def runall(stage):
    if stage == "repeat":
        verify_input()
    P("records").mkdir(exist_ok=True)
    lock = P("plan.json")
    if not lock.exists():
        avail = psutil.virtual_memory().available
        free = shutil.disk_usage(".").free
        assert avail > 1600 * M and free > 3000 * M
        save(
            lock,
            dict(
                stamp=time.time(),
                avail=avail,
                free=free,
                cpu=psutil.cpu_percent(0.5),
                cores=psutil.cpu_count(),
                python=sys.version,
                system=platform.platform(),
                jobs=schedule(),
                inputs=inputs(),
            ),
        )
        P("plan.sha256").write_text(sha(lock))
    a = read(lock)
    assert sha(lock) == P("plan.sha256").read_text() and inputs() == a["inputs"]
    for i, job in enumerate(a["jobs"]):
        if job[0] != stage:
            continue
        try:
            if job[0] == "repeat":
                _, s, j, b, k, w = job
                name = tag(s, j, b, k, w)
                if P("records", name + ".json").exists():
                    continue
                seq, cut = datafor(s, j, w)
                measure(name, seq, k, *profile(j), cut=cut)
            elif job[0] == "timed":
                timed(*job[1:])
            else:
                _, s, k, m = job
                name = f"ref-{s}-{k}-{m}"
                if not P("records", name + ".json").exists():
                    measure(name, hist(s, 2), k, 128, 1, 64, mode=m)
        except Exception:
            save(
                P("records") / f"error-{i}-{time.time_ns()}.json",
                dict(job=job, reason=traceback.format_exc()),
            )
            raise
    print(stage, "complete", flush=True)


if __name__ == "__main__" and sys.argv[1:2] == ["child"]:
    driver(*sys.argv[2:])
