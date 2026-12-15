from decision import *
import os, subprocess as sp, socket, threading, tempfile, traceback, concurrent.futures as cf, hashlib
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

host = "127.0.0.1"
clock = time.perf_counter


def data(id, x, y):
    p = hashlib.shake_256(str(id).encode()).digest(4093)
    return (p * ((y - x) // 4093 + 2))[x % 4093 : x % 4093 + y - x]


def port():
    with socket.socket() as s:
        s.bind((host, 0))
        return s.getsockname()[1]


def fetch(conn, r, i):
    key, n, a, b = r[:4]
    t = clock()
    conn.request("GET", f"/{key}/{n}", headers={"Range": f"bytes={a}-{b - 1}", "X-Seq": str(i)})
    res = conn.getresponse()
    x = res.read()
    elapsed = 1000 * (clock() - t)
    assert (
        res.status == 206
        and res.getheader("Content-Range") == f"bytes {a}-{b - 1}/{n}"
        and len(x) == b - a
    )
    assert x == data(key, a, b)
    return [
        i,
        elapsed,
        len(x),
        res.status,
        res.getheader("Content-Range"),
        res.getheader("X-State"),
    ], x


def request(h):
    key, n = map(int, h.path.strip("/").split("/"))
    i = int(h.headers["X-Seq"])
    a, b = map(int, h.headers["Range"][6:].split("-"))
    assert 0 <= a <= b and a < n
    return key, n, a, min(n, b + 1), i, b + 1


def send(h, x, a, b, n):
    h.send_response(206)
    h.send_header("Content-Length", str(b - a))
    h.send_header("Content-Range", f"bytes {a}-{b - 1}/{n}")
    h.send_header("Cache-Control", "public,max-age=3600")
    h.send_header("ETag", '"v1"')
    h.end_headers()
    h.wfile.write(x)


class Origin(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        global avail
        key, n, a, b, i, end = request(self)
        t = clock()
        with sem:
            u = clock()
            time.sleep(max(0, D + J * rng.uniform(-1, 1)) / 1000)
            with lock:
                start = max(clock(), avail)
                avail = start + (b - a) / (M * R)
                stop = avail
            time.sleep(max(0, stop - clock()))
            print(json.dumps([i, key, a, b, end, t, u, start, stop, clock()]), flush=True)
            send(self, data(key, a, b), a, b, n)


def runserver(cls, p):
    class S(ThreadingHTTPServer):
        request_queue_size = 128

    with S((host, p), cls) as server:
        server.timeout = 0.08
        while not P("stop").exists():
            server.handle_request()


def connect(p):
    for _ in range(120):
        try:
            h = HTTPConnection(host, p, timeout=25)
            h.connect()
            return h
        except OSError:
            time.sleep(0.03)
    raise TimeoutError(p)


def measure(
    tag,
    seq,
    k=256,
    mb=64,
    d=1,
    r=160,
    c=1,
    jitter=0,
    mode="native",
    cut=0,
    workers=4,
    share=1,
    pause=None,
):
    f = P("records") / (tag + ".json")
    f.parent.mkdir(exist_ok=True)
    if f.exists():
        return read(f)
    assert shutil.disk_usage(".").free > 1200 * M and psutil.virtual_memory().available > 380 * M
    o, p = port(), port()
    info = dict(
        k=k,
        mb=mb,
        d=d,
        r=r,
        c=c,
        jitter=jitter,
        mode=mode,
        cut=cut,
        workers=workers,
        share=share,
        epoch=time.time(),
        rows=[],
        samples=[],
        trace=hashlib.sha256(str(seq).encode()).hexdigest(),
    )
    with tempfile.TemporaryDirectory(dir=f.parent.resolve()) as wd:
        folder = P(wd)
        procs = []
        handles = []
        done = threading.Event()

        def launch(name, cmd):
            h = (folder / name).open("w")
            handles.append(h)
            proc = sp.Popen(
                cmd, cwd=wd, stdout=h, stderr=sp.STDOUT, creationflags=sp.CREATE_NO_WINDOW
            )
            procs.append(proc)
            return proc

        def monitor():
            ps = psutil.Process()
            psutil.cpu_percent()
            while not done.is_set():
                v = []
                for z in [ps] + ps.children(recursive=True):
                    try:
                        v.append(
                            [
                                z.name(),
                                z.pid,
                                sum(z.cpu_times()[:2]),
                                z.memory_info().rss,
                                *z.io_counters()[2:4],
                            ]
                        )
                    except psutil.Error:
                        pass
                disk = psutil.disk_io_counters()
                net = psutil.net_io_counters()
                info["samples"].append(
                    [
                        clock(),
                        psutil.cpu_percent(),
                        psutil.virtual_memory().available,
                        shutil.disk_usage(".").free,
                        disk.read_bytes if disk else None,
                        disk.write_bytes if disk else None,
                        net.bytes_recv if net else None,
                        v,
                    ]
                )
                done.wait(0.5)

        def cache():
            entries = {}
            for x in (folder / "cache").rglob("*"):
                try:
                    if x.is_file():
                        entries[x.name] = x.stat().st_size
                except OSError:
                    pass
            return entries

        clients = []
        ng = None
        th = None
        try:
            launch(
                "wire",
                [
                    sys.executable,
                    "-B",
                    str(P(__file__).resolve()),
                    str(o),
                    str(d),
                    str(r),
                    str(jitter),
                    str(workers),
                ],
            )
            time.sleep(0.27)
            connect(o).close()
            if mode == "native":
                for sub in ["logs", "cache", "temp"]:
                    (folder / sub).mkdir()
                script = (
                    (CONFIG / "proxy.conf")
                    .read_text()
                    .replace("PROXY", str(p))
                    .replace("ORIGIN", str(o))
                    .replace("WIDTH", str(k))
                    .replace("512m", str(mb) + "m")
                    .replace(
                        "use_temp_path=off",
                        "manager_files=400 manager_sleep=10ms use_temp_path=off",
                    )
                    .replace(
                        "proxy_cache pieces;",
                        "proxy_cache pieces;\n      add_header X-State $upstream_cache_status;",
                    )
                )
                info["config"] = script
                (folder / "nginx.conf").write_text(script)
                assert sha(old / "proxy/nginx.exe") == read(CONFIG / "nginx.json")["binary"]
                cmd = [str((old / "proxy/nginx.exe").resolve()), "-p", "./", "-c", "nginx.conf"]
                ng = launch("out", cmd)
            elif mode == "direct":
                p = o
            else:
                launch(
                    "ref",
                    [
                        sys.executable,
                        "-B",
                        str(SRC / "reference.py"),
                        str(o),
                        str(p),
                        str(k),
                        str(mb),
                        mode,
                        str(share),
                    ],
                )
            time.sleep(0.22)
            clients = [connect(p) for _ in range(c)]
            th = threading.Thread(target=monitor)
            th.start()

            def one(i):
                return fetch(clients[i % c], seq[i], i)[0]

            snap = {}
            info["disk"] = []
            with cf.ThreadPoolExecutor(c) as pool:
                for l, h in [(0, cut), (cut, len(seq))]:
                    if l == h:
                        continue
                    if l == cut and pause is not None:
                        time.sleep(pause)
                        st1 = cache()
                        info["afterPause"] = [
                            len(st1),
                            sum(st1.values()),
                            len(snap.keys() - st1.keys()),
                        ]
                    t = clock()
                    for i in range(l, h, c):
                        info["rows"] += (
                            list(pool.map(one, range(i, min(i + c, h)))) if c > 1 else [one(i)]
                        )
                        if ng and (i + c >= h or (i - l + c) % 256 == 0):
                            state = cache()
                            info["disk"].append(
                                [
                                    min(i + c, h),
                                    len(state),
                                    sum(state.values()),
                                    len(snap.keys() - state.keys()),
                                ]
                            )
                            snap = state
                    info["seconds"] = clock() - t
            if ng:
                time.sleep(0.12)
                state = cache()
                info["disk"].append(
                    [len(seq), len(state), sum(state.values()), len(snap.keys() - state.keys())]
                )
        except Exception:
            info["failure"] = traceback.format_exc()
        finally:
            for client in clients:
                client.close()
            done.set()
            if th:
                th.join()
            if ng and ng.poll() is None:
                sp.run(
                    cmd + ["-s", "quit"],
                    cwd=wd,
                    capture_output=True,
                    timeout=12,
                    creationflags=sp.CREATE_NO_WINDOW,
                )
                ng.wait(timeout=22)
            (folder / "stop").touch()
            for z in procs:
                z.wait(timeout=15)
            for h in handles:
                h.close()
            info["exit"] = [z.returncode for z in procs]
            info["logs"] = {
                x: (folder / x).read_text(errors="replace")
                for x in ["out", "logs/error.log", "ref"]
                if (folder / x).exists()
            }
            raw = (folder / "wire").read_text()
            try:
                info["wire"] = [json.loads(line) for line in raw.splitlines()]
                for i, key, a, b, end, *_ in info["wire"]:
                    assert seq[i][0] == key and b == min(seq[i][1], end)
                    if ng:
                        assert (
                            a % (k * 1024) == 0
                            and end - a == k * 1024
                            and a < seq[i][3]
                            and b > seq[i][2]
                        )
                assert not any(info["exit"])
            except Exception:
                info.update(
                    wiretext=raw, failure=traceback.format_exc() + " " + str(info.get("failure"))
                )
            if ng and "failure" not in info:
                import ctypes, re

                func = ctypes.windll.kernel32.GetCompressedFileSizeW
                func.restype = ctypes.c_ulong
                # Sample only after process exit to avoid extending any scored batch.
                from collections import Counter

                stats = Counter()
                keys = []
                for path in (folder / "cache").rglob("*"):
                    if not path.is_file():
                        continue
                    logical = path.stat().st_size
                    if pause is not None:
                        from allocation import allocation

                        alloc = allocation(path)
                    else:
                        alloc = func(ctypes.c_wchar_p(str(path)), None)
                    stats["total"] += logical
                    if alloc != 4294967295:
                        stats["allocated"] += alloc
                    else:
                        stats["alloc_error"] += 1
                    if not re.fullmatch("[a-f0-9]{32}", path.name):
                        stats["temporary"] += logical
                        continue
                    with path.open("rb") as file:
                        h = file.read(2048)
                    hit = re.search(rb"Content-Range: bytes (\d+)-(\d+)/(\d+)", h, re.I)
                    key = re.search(rb"KEY: /(\d+)/(\d+)\|bytes=", h)
                    if hit and key:
                        l, u, n = map(int, hit.groups())
                        stats["payload"] += u - l + 1
                        keys.append([int(key[1]), l, u + 1])
                    else:
                        stats["unknown"] += logical
                info["closed"] = dict(stats)
                info["keys"] = keys
            if "failure" in info:
                save(f.with_name("failed-" + tag + str(time.time_ns()) + ".json"), info)
                raise RuntimeError(str(info["logs"])[:300] + info["failure"][:600])
            save(f, info)
            print(
                tag,
                len(seq) - cut,
                round(info["seconds"], 2),
                len(info["wire"]),
                info["disk"][-1:],
                flush=True,
            )
            return info


if __name__ == "__main__":
    p, D, R, J, W = map(float, sys.argv[1:])
    avail = 0
    lock = threading.Lock()
    sem = threading.Semaphore(int(W))
    rng = random.Random(142)
    runserver(Origin, int(p))
