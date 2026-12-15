"""Command line for isolated Windows runs. Every measurement targets loopback."""

import argparse
import os
import re
import sys

if not __debug__:
    sys.exit("Use Python with assertions enabled")
try:
    import psutil
except ImportError:
    sys.exit("Install the packages in requirements.txt first.")
from recover import CONFIG, ROOT, old, sha, read, inputs, save, M, shutil, P, stream, replay
import acquire
import run
import campaign
import model
import summarize
import crosscheck
import httpstudy
import wallstats
import score
import display
import repeatstats
from bench import measure


def prepare():
    for site in run.sites:
        for j in (1, 2, 3):
            rows = stream(site, j, 0, 36000, True)
            hist = run.hist(site, j)
            print(
                site,
                j,
                "eligible after warmup",
                sum(r[4] > 6000 for r in rows),
                "prefix",
                len(hist),
            )
            for warm in (False, True):
                run.datafor(site, j, warm)


def preflight(native=False, full=True):
    if os.name != "nt":
        sys.exit("Use Windows for the loopback timing harness.")
    if native:
        exe = old / "proxy/nginx.exe"
        if not exe.is_file() or sha(exe) != read(CONFIG / "nginx.json")["binary"]:
            sys.exit("Run the nginx command to obtain the pinned proxy.")
    if (
        shutil.disk_usage(".").free < (3000 if full else 1200) * M
        or psutil.virtual_memory().available < (1600 if full else 380) * M
    ):
        sys.exit(
            "Insufficient resources. For full measurement allow 3 GiB disk and 1.6 GiB available memory."
        )
    if P("inputs.json").exists():
        if read("inputs.json") != inputs():
            sys.exit("Code or configuration changed. Choose a new run ID.")
    else:
        save("inputs.json", inputs())


def quick_http(native=False):
    preflight(native, False)
    seq = [[5, 2200000, 1024, 1735000], [5, 2200000, 9000, 50000], [8, 512000, 0, 235000]]
    for mode in ["native"] if native else ["merged", "single", "cap"]:
        raw = measure("sample-" + mode, seq, k=256, mb=64, mode=mode)
        z = run.ledger(replay(seq, 256, 64)[0])
        assert len(raw["wire"]) == z[{"native": 1, "single": 1, "merged": 2, "cap": 4}[mode]]
        assert sum(b - a for _, _, a, b, *rest in raw["wire"]) == z[0]
        print("Synthetic HTTP checks passed:", mode)


def report():
    if P("inputs.json").exists() and read("inputs.json") != inputs():
        sys.exit("Source fingerprint mismatch. Use the original checkout.")
    found = False
    if P("grid.csv").exists():
        summarize.summarize()
        crosscheck.independent()
        found = True
    if P("freeze.json").exists():
        model.native_charges()
        summarize.charge_summary()
        score.score()
        crosscheck.raw()
        display.display()
        repeatstats.study()
        found = True
    if P("records/wall-0-active.json").exists():
        wallstats.audit()
        found = True
    if P("records/ref-seattle-32-single.json").exists():
        httpstudy.measured()
        httpstudy.masked()
        httpstudy.summarize_http()
        found = True
    if not found:
        sys.exit("No completed records here. Choose the appropriate run ID.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "stage",
        choices=[
            "smoke",
            "math",
            "fetch",
            "nginx",
            "prepare",
            "sample",
            "historical",
            "http-check",
            "nginx-check",
            "native",
            "overhead",
            "reference",
            "pressure",
            "analyze",
            "plot",
            "full",
        ],
    )
    p.add_argument("--run", default="local")
    args = p.parse_args()
    if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", args.run):
        p.error("Use a short alphanumeric run ID.")
    folder = P(os.getenv("CDN_RUN_DIR", ROOT / "runs")).resolve() / args.run
    folder.mkdir(parents=True, exist_ok=True)
    os.chdir(folder)
    stage = args.stage
    if stage == "smoke":
        import unittest

        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
        assert suite.countTestCases()
        if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
            sys.exit(1)
        return
    if stage == "math":
        import formal, availability, runpy

        runpy.run_path(str(ROOT / "src" / "decision.py"), run_name="__main__")
        formal.check()
        availability.enumeration()
        return
    if stage == "http-check":
        return quick_http()
    if stage == "nginx-check":
        return quick_http(True)
    if stage == "plot":
        sys.path.insert(0, str(ROOT / "plotting"))
        from graphs import plot

        return plot()
    if stage in ("fetch", "full"):
        acquire.fragments()
    if stage in ("nginx", "full"):
        acquire.nginx()
    if stage in ("fetch", "nginx"):
        return
    if stage == "pressure":
        preflight(True)
        import allocation

        return allocation.diagnostic()
    if stage == "analyze":
        return report()
    if not (old / "inputs/seattle2.part").is_file():
        sys.exit("Use fetch first or supply the input fragments in CDN_DATA_DIR.")
    if stage in ("prepare", "full"):
        prepare()
    if stage == "sample":
        h = run.hist("seattle", 2)
        z = [model.parts(h, k, 128, 0)[0] for k in run.ALL]
        q = 64 * M / 1000
        a = run.search(z, [q], lambda i: (1, 1))
        print("Replay with assumed separate dispatch", a)
        for k, r in zip(run.ALL, z):
            assert r[:4] == list(run.ledger(replay(h, k, 128)[0]))[:4]
        model.write(
            "example",
            [
                dict(width=k, bytes=b, slices=s, runs=g, adjacent=s - g)
                for k, (b, s, g, *_) in zip(run.ALL, z)
            ],
        )
    if stage in ("historical", "full"):
        model.generate()
        model.summary()
        summarize.summarize()
        crosscheck.independent()
    if stage in ("native", "full"):
        preflight(True)
        run.native()
        campaign.runall("repeat")
    if stage in ("overhead", "full"):
        preflight(True)
        campaign.runall("timed")
    if stage in ("reference", "full"):
        preflight()
        campaign.runall("http")
    if stage == "full":
        report()
        sys.path.insert(0, str(ROOT / "plotting"))
        from graphs import plot

        plot()


if __name__ == "__main__":
    main()
