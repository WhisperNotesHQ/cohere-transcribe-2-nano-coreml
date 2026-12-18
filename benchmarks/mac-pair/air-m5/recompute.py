"""Recompute the six-pair M5 Air profile. Python 3.10+, standard library."""
import csv
import hashlib
import math
from pathlib import Path
from statistics import fmean, median

SOURCE = Path(__file__).with_name("windows.csv")
DIGEST = "7a5e620b7f0aa64a9dd030a6eda259bc9ff5d53065e564f2a79d452e793e26a3"
ROUNDS = range(1, 7)
HOSTS = ("wn", "sdk")


def profile():
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected windows.csv digest")
    groups = {(n, host): {} for n in ROUNDS for host in HOSTS}
    with SOURCE.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            group = groups[int(row["round"]), row["host"]]
            window = int(row["window"])
            if window in group or (row["decoder_setup_ms"] == "") != (row["host"] == "wn"):
                raise ValueError("Duplicate window or unexpected setup field")
            group[window] = row

    result = {}
    for key, windows in groups.items():
        if set(windows) != set(range(33)):
            raise ValueError(f"Incomplete process {key}")

        def seconds(column):
            return math.fsum(float(row[column + "_ms"] or 0) for row in windows.values()) / 1000

        total = seconds("total")
        encoder = seconds("encoder")
        # WN setup was timed inside decoder. SDK setup was a separate interval.
        decode = seconds("cross_kv") + seconds("decoder_setup") + seconds("decoder")
        align = seconds("alignment")
        other = total - encoder - decode - align
        result[key] = (encoder, decode, align, other, total, seconds("decoder"))
    return result


def report():
    p = profile()
    gaps = []
    print("All times in seconds. Positive differences mean FluidAudio took longer.")
    print("Round     WN     SDK   encoder   decode    align    other    total")
    for n in ROUNDS:
        wn, sdk = p[n, "wn"], p[n, "sdk"]
        gap = [b - a for a, b in zip(wn[:5], sdk[:5])]
        gaps.append(gap)
        print(f"{n:5} {wn[4]:6.3f}  {sdk[4]:6.3f}", *(f"{v:+8.3f}" for v in gap))
    means = [fmean(column) for column in zip(*gaps)]
    if not math.isclose(math.fsum(means[:4]), means[4], abs_tol=1e-9):
        raise ValueError("Stage differences did not reconcile")
    totals = [fmean(p[n, host][4] for n in ROUNDS) for host in HOSTS]
    print(f"Mean  {totals[0]:6.3f}  {totals[1]:6.3f}", *(f"{v:+8.3f}" for v in means))
    print(f"Decode share of mean gap {100 * means[1] / means[4]:.2f}%")
    print("Six-run medians in milliseconds, with the original narrower decoder interval")
    for host in HOSTS:
        print(host, *(f"{name} {1000 * median(p[n, host][col] for n in ROUNDS):.2f}"
                      for name, col in [("encoder", 0), ("decoder", 5), ("total", 4)]))


if __name__ == "__main__":
    report()
