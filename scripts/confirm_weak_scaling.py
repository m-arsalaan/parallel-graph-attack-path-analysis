import csv
import os
import random
import re
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATA = {
    1: ("data/graph_100k.csv", 100000, 500000, 9),
    8: ("data/graph_800k.csv", 800000, 4000000, 8),
}

BINARIES = {
    "openmp": "./build/parallel_bfs",
    "optimized_openmp": "./build/optimized_openmp_bfs",
    "mpi": "./build/mpi_bfs",
}

CONFIGS = [
    (method, workers)
    for method in BINARIES
    for workers in (1, 8)
]

rng = random.Random(123)
records = []


def execute(method, workers):
    filename, nodes, edges, distance = DATA[workers]

    command = [
        BINARIES[method], filename, "0", str(nodes - 1)
    ]
    if method == "mpi":
        command = ["mpirun", "-np", str(workers)] + command

    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(workers)
    env["OMP_DYNAMIC"] = "FALSE"

    result = subprocess.run(
        command, cwd=ROOT, env=env,
        capture_output=True, text=True, timeout=180
    )
    if result.returncode:
        raise RuntimeError(result.stderr)

    def number(label):
        match = re.search(
            rf"^{re.escape(label)}:\s*([0-9.]+)",
            result.stdout, re.MULTILINE
        )
        if not match:
            raise AssertionError(
                f"Missing {label}:\n{result.stdout}"
            )
        return float(match.group(1))

    expected = {
        "Total nodes": nodes,
        "Total edges": edges,
        "Reachable nodes": nodes,
        "Shortest distance": distance,
    }

    for label, value in expected.items():
        assert number(label) == value, (
            f"Incorrect {label}: {method}/{workers}"
        )

    return number("BFS execution time")


for method, workers in CONFIGS:
    execute(method, workers)

print("Warmups complete.", flush=True)

for iteration in range(1, 11):
    order = CONFIGS.copy()
    rng.shuffle(order)

    for method, workers in order:
        elapsed = execute(method, workers)
        records.append({
            "iteration": iteration,
            "method": method,
            "workers": workers,
            "bfs_ms": elapsed,
        })

    print(f"Completed round {iteration}/10", flush=True)

output = ROOT / "results/phase3_weak_confirmation_raw.csv"
output.parent.mkdir(exist_ok=True)

with output.open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)

print("\n=== Confirmation results ===")

medians = {}

for method, workers in CONFIGS:
    times = [
        r["bfs_ms"] for r in records
        if r["method"] == method
        and r["workers"] == workers
    ]

    median = statistics.median(times)
    medians[(method, workers)] = median

    print(
        f"{method} / {workers} workers | "
        f"Median: {median:.2f} ms | "
        f"Mean: {statistics.mean(times):.2f} ms | "
        f"Max/Min: {max(times)/min(times):.2f}x | "
        f"Spikes: {sum(t > 2*median for t in times)}/10"
    )

print("\n=== Confirmed weak-scaling efficiency ===")

for method in BINARIES:
    efficiency = (
        medians[(method, 1)] /
        medians[(method, 8)] * 100
    )
    print(f"{method}: {efficiency:.2f}%")

print(f"\nSUCCESS: {len(records)} measurements recorded")
print(f"Saved: {output}")
