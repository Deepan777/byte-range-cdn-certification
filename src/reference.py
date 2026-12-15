"""Independent buffered HTTP proxy. No replay ledger is consulted."""

from bench import *

origin, p, k, mb, mode, share = sys.argv[1:]
w = int(k) * 1024
capacity = int(mb) * M
state = c.OrderedDict()
used = 0
flight = {}
mu = threading.Lock()
pool = cf.ThreadPoolExecutor(4)
local = threading.local()


def fill(key, n, i, pieces):
    global used
    a, b = pieces[0][0], pieces[-1][1]
    if not hasattr(local, "conn"):
        local.conn = connect(int(origin))
    _, raw = fetch(local.conn, [key, n, a, b], i)
    with mu:
        for x, y, f in pieces:
            id = (key, n, x)
            z = raw[x - a : y - a]
            if id in state:
                used -= len(state.pop(id))
            while used + len(z) > capacity:
                used -= len(state.popitem(last=False)[1])
            state[id] = z
            used += len(z)
            if share == "1":
                flight.pop(id)
            f.set_result(z)


class Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        key, n, a, b, i, _ = request(self)
        parts = []
        groups = []
        joined = 0
        with mu:
            for x in range(a // w * w, b, w):
                id = key, n, x
                y = min(n, x + w)
                if id in state:
                    state.move_to_end(id)
                    parts.append(state[id])
                    continue
                if id in flight:
                    parts.append(flight[id])
                    joined += 1
                    continue
                f = cf.Future()
                parts.append(f)
                if share == "1":
                    flight[id] = f
                if groups and (
                    mode == "bridge"
                    or mode != "single"
                    and groups[-1][-1][1] == x
                    and (mode != "cap" or y - groups[-1][0][0] <= M)
                ):
                    groups[-1].append((x, y, f))
                else:
                    groups.append([(x, y, f)])
            jobs = [pool.submit(fill, key, n, i, g) for g in groups]
            print(i, len(groups), joined, flush=True)
        for j in jobs:
            j.result(timeout=20)
        raw = b"".join(x if isinstance(x, bytes) else x.result(timeout=20) for x in parts)
        send(self, raw[a % w : a % w + b - a], a, b, n)


runserver(Proxy, int(p))
