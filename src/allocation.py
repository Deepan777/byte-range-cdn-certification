"""Unscored diagnostic. A new cache for each arm. AllocationSize per final file."""

from model import *
import ctypes, msvcrt, struct


def allocation(path):
    with path.open("rb") as f:
        buf = ctypes.create_string_buffer(24)
        ok = ctypes.windll.kernel32.GetFileInformationByHandleEx(
            ctypes.c_void_p(msvcrt.get_osfhandle(f.fileno())), 1, buf, len(buf)
        )
        if not ok:
            raise ctypes.WinError()
        alloc, eof = struct.unpack_from("qq", buf)
        assert eof == path.stat().st_size
        return alloc


def diagnostic():
    out = []
    for wait, mb in [(0, 64), (14, 64), (14, 256)]:
        seq = [[i, M, 0, M] for i in range(96)] * 2
        x = measure(f"space-{mb}-{wait}", seq, 1024, mb, 1, 160, cut=96, pause=wait)
        misses = [v[1] for v in x["wire"] if v[0] >= 96]
        z = parts(seq, 1024, mb, 96)[0]
        out.append(
            dict(
                mb=mb,
                wait=wait,
                start=x["disk"][0][1],
                after=x["afterPause"][0],
                miss=len(misses),
                oldest=sum(i < 32 for i in misses),
                newest=sum(i >= 64 for i in misses),
                lru=z[1],
                **x["closed"],
            )
        )
        print(out[-1])
    write("space", out)


if __name__ == "__main__":
    diagnostic()
