import argparse
import csv
import os
import random
import re
import statistics
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATASETS = {
    1: ("100K", "data/graph_100k.csv", 100000, 500000, 9),
    2: ("200K", "data/graph_200k.csv", 200000, 1000000, 7),
    4: ("400K", "data/graph_400k.csv", 400000, 2000000, 8),
    8: ("800K", "data/graph_800k.csv", 800000, 4000000, 8),
}

BINARIES = {
    "serial": "./build/serial_bfs",
    "openmp": "./build/parallel_bfs",
    "optimized_openmp": "./build/optimized_openmp_bfs",
    "mpi": "./build/mpi_bfs",
}

METHODS = list(BINARIES)


def extract(output, label):
    match = re.search(
        rf"^{re.escape(label)}:\s*([0-9.]+)",
        output, re.MULTILINE
    )
    if not match:
        raise AssertionError(f"Missing {label}:\n{output}")
    return float(match.group(1))


def execute(method, scale):
    name, filename, nodes, edges, distance = DATASETS[scale]
    workers = 1 if method == "serial" else scale

    command = [
        BINARIES[method], filename, "0", str(nodes - 1)
    ]

    if method == "mpi":
        command = ["mpirun", "-np", str(workers)] + command

    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(workers)
    env["OMP_DYNAMIC"] = "FALSE"

    start = time.perf_counter()
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180
    )
    wall_ms = (time.perf_counter() - start) * 1000

    if result.returncode:
        raise RuntimeError(
            f"{name} {method} failed:\n{result.stderr}"
        )

    output = result.stdout

    checks = {
        "Total nodes": nodes,
        "Total edges": edges,
        "Reachable nodes": nodes,
        "Shortest distance": distance,
    }

    for label, expected in checks.items():
        actual = extract(output, label)
        if actual != expected:
            raise AssertionError(
                f"{name} {method}: {label} "
                f"expected {expected}, got {actual}"
            )

    return extract(output, "BFS execution time"), wall_ms


def save_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


parser = argparse.ArgumentParser()
parser.add_argument("--runs", type=int, default=10)
parser.add_argument("--warmups", type=int, default=1)
parser.add_argument("--seed", type=int, default=42)
args = parser.parse_args()

if args.runs < 1 or args.warmups < 0:
    parser.error("Invalid runs or warmups")

for dataset in DATASETS.values():
    if not (ROOT / dataset[1]).is_file():
        raise FileNotFoundError(dataset[1])

jobs = [
    (method, scale)
    for scale in DATASETS
    for method in METHODS
]

rng = random.Random(args.seed)
raw = []

print("=== Weak Scaling Benchmark ===", flush=True)
print("Constant target: 100K nodes + 500K edges per worker")
print(f"Configurations: {len(jobs)}", flush=True)

warmup_jobs = jobs.copy()
rng.shuffle(warmup_jobs)

for method, scale in warmup_jobs:
    for _ in range(args.warmups):
        execute(method, scale)

print("Warmups complete.", flush=True)

output_dir = ROOT / "results"
raw_path = output_dir / "phase3_weak_scaling_raw.csv"
summary_path = output_dir / "phase3_weak_scaling_summary.csv"

for iteration in range(1, args.runs + 1):
    order = jobs.copy()
    rng.shuffle(order)

    for position, (method, scale) in enumerate(order, 1):
        bfs_ms, wall_ms = execute(method, scale)
        name, filename, nodes, edges, distance = DATASETS[scale]

        raw.append({
            "iteration": iteration,
            "execution_order": position,
            "dataset": name,
            "scale_workers": scale,
            "implementation": method,
            "actual_workers": 1 if method == "serial" else scale,
            "nodes": nodes,
            "edges": edges,
            "shortest_distance": distance,
            "bfs_ms": round(bfs_ms, 6),
            "wall_ms": round(wall_ms, 6),
        })

    # Preserve completed rounds, even if later runs fail.
    save_csv(raw_path, raw)
    print(
        f"Completed round {iteration}/{args.runs}",
        flush=True
    )

summaries = {}

for method, scale in jobs:
    samples = [
        r for r in raw
        if r["implementation"] == method
        and r["scale_workers"] == scale
    ]

    bfs = [r["bfs_ms"] for r in samples]
    wall = [r["wall_ms"] for r in samples]

    summaries[(method, scale)] = {
        "mean_ms": statistics.mean(bfs),
        "median_ms": statistics.median(bfs),
        "stddev_ms": statistics.stdev(bfs)
            if len(bfs) > 1 else 0.0,
        "min_ms": min(bfs),
        "max_ms": max(bfs),
        "median_wall_ms": statistics.median(wall),
    }

summary = []

for method, scale in jobs:
    name, filename, nodes, edges, distance = DATASETS[scale]
    s = summaries[(method, scale)]

    own_baseline = summaries[(method, 1)]["median_ms"]
    serial_same_graph = summaries[("serial", scale)]["median_ms"]

    weak_efficiency = (
        own_baseline / s["median_ms"] * 100
        if method != "serial" else None
    )

    summary.append({
        "dataset": name,
        "scale_workers": scale,
        "implementation": method,
        "actual_workers": 1 if method == "serial" else scale,
        "nodes": nodes,
        "edges": edges,
        "bfs_distance": distance,
        "samples": args.runs,
        "mean_ms": round(s["mean_ms"], 6),
        "median_ms": round(s["median_ms"], 6),
        "stddev_ms": round(s["stddev_ms"], 6),
        "min_ms": round(s["min_ms"], 6),
        "max_ms": round(s["max_ms"], 6),
        "median_wall_ms": round(s["median_wall_ms"], 6),
        "weak_efficiency_percent": (
            round(weak_efficiency, 2)
            if weak_efficiency is not None else ""
        ),
        "speedup_vs_serial_same_graph": round(
            serial_same_graph / s["median_ms"], 4
        ),
    })

save_csv(summary_path, summary)

print("\n=== Weak Scaling Results ===")
print(f"{'Method':<20}{'Workers':<10}"
      f"{'Median(ms)':<14}Weak efficiency")

for row in summary:
    efficiency = row["weak_efficiency_percent"]
    efficiency_text = (
        f"{efficiency:.2f}%"
        if efficiency != "" else "N/A"
    )

    print(
        f"{row['implementation']:<20}"
        f"{row['scale_workers']:<10}"
        f"{row['median_ms']:<14.4f}"
        f"{efficiency_text}"
    )

print(f"\nSUCCESS: {len(raw)} measurements recorded")
print(f"Raw results: {raw_path}")
print(f"Summary: {summary_path}")
