"""Render only local CSV summaries, with no trace or measurement downloads."""

import csv
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot():
    count = 0

    def load(name):
        with open(name + ".csv", newline="", encoding="utf8") as f:
            return list(csv.DictReader(f))

    def save(fig, name):
        nonlocal count
        fig.tight_layout()
        fig.savefig(name + ".svg", metadata={"Date": None})
        plt.close(fig)
        count += 1
        print(name + ".svg")

    if Path("example.csv").exists():
        rows = load("example")
        fig, ax = plt.subplots()
        for key in ["slices", "runs", "adjacent"]:
            ax.plot([r["width"] for r in rows], [int(r[key]) for r in rows], marker="o", label=key)
        ax.set(xlabel="Slice width (KiB)", ylabel="Count")
        ax.legend()
        save(fig, "sample")
    for dispatch in ["merge", "single", "cap"]:
        name = "curve" + dispatch
        if not Path(name + ".csv").exists():
            continue
        rows = load(name)
        fig, ax = plt.subplots()
        for key in ["active", "low", "span", "random", "possible"]:
            ax.step(
                [int(r["budget"]) for r in rows],
                [float(r[key]) for r in rows],
                label=key,
                where="post",
            )
        ax.set(xlabel="Probe budget", ylabel="Certified (%)", title=dispatch, ylim=(-2, 102))
        ax.legend()
        save(fig, name)
    if Path("wallstats.csv").exists():
        fig, ax = plt.subplots()
        for r in load("wallstats"):
            ax.hlines(r["method"], float(r["lower"]), float(r["upper"]))
            ax.scatter(float(r["meanSaving"]), r["method"])
        ax.set(xlabel="Mean paired elapsed-time saving vs. exhaustive (%)")
        save(fig, "elapsed")
    if Path("pairs.csv").exists():
        fig, ax = plt.subplots()
        for r in load("pairs"):
            if r["cond"] == "C1024":
                ax.scatter(float(r["delta"]), r["site"] + " / " + r["j"], color="teal", alpha=0.65)
        ax.axvline(0, color="gray", linestyle=":")
        ax.set(xlabel="Paired excess of 256 over 1024 KiB (%)", ylabel="Site / profile")
        save(fig, "paired")
    if Path("http_summary.csv").exists():
        rows = [
            r
            for r in load("http_summary")
            if float(r["n"]) == 7 and float(r["t"]) == 0.05 and float(r["eps"]) == 0
        ]
        fig, ax = plt.subplots()
        for method in ["active", "low", "span", "random", "all"]:
            a = [r for r in rows if r["method"] == method]
            ax.plot([r["mode"] for r in a], [float(r["num"]) for r in a], marker="o", label=method)
        ax.set(xlabel="Dispatch profile", ylabel="Mean probes")
        ax.legend()
        save(fig, "reference")
    if not count:
        raise SystemExit("Run sample, historical or analyze first for this run ID.")
