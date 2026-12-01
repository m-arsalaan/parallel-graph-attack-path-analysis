import argparse
import csv
import os
import random
import re
import statistics
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATASETS = {
    "10K": ("data/graph_10k.csv", 10000, 50000, 6),
    "100K": ("data/graph_100k.csv", 100000, 500000, 9),
    "500K": ("data/graph_500k.csv", 500000, 2000000, 11),
    "1M": ("data/graph_1m.csv", 1000000, 5000000, 9),
}

BINARIES = {
    "serial": "./build/serial_bfs",
    "openmp": "./build/parallel_bfs",
    "optimized_openmp": "./build/optimized_openmp_bfs",
    "mpi": "./build/mpi_bfs",
}

CONFIGS = [("serial", 1)] + [
    (method, workers)
    for method in ("openmp", "optimized_openmp", "mpi")
    for workers in (1, 2, 4, 8)
]


def execute(method, workers, dataset):
    filename, nodes, edges, expected_distance = dataset

    if method == "mpi":
        command = [
            "mpirun", "-np", str(workers),
            BINARIES[method], filename, "0", str(nodes - 1)
        ]
    else:
        command = [
            BINARIES[method], filename, "0", str(nodes - 1)
        ]

    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(workers)
    env["OMP_DYNAMIC"] = "FALSE"

    started = time.perf_counter()

    result = subprocess.run(
        command, cwd=ROOT, env=env,
        capture_output=True, text=True, timeout=180
    )

    wall_ms = (time.perf_counter() - started) * 1000

    if result.returncode != 0:
        raise RuntimeError(
            f"Failed: {' '.join(command)}\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )

    def extract(label):
        match = re.search(
            rf"^{re.escape(label)}:\s*([0-9.]+)",
            result.stdout, re.MULTILINE
        )
        if not match:
            raise AssertionError(
                f"Missing {label} in {method} output:\n"
                f"{result.stdout}"
            )
        return float(match.group(1))

    actual_nodes = int(extract("Total nodes"))
    actual_edges = int(extract("Total edges"))
    reachable = int(extract("Reachable nodes"))
    distance = int(extract("Shortest distance"))
    bfs_ms = extract("BFS execution time")

    if (
        actual_nodes != nodes
        or actual_edges != edges
        or reachable != nodes
        or distance != expected_distance
    ):
        raise AssertionError(
            f"Incorrect result: {method}, "
            f"{workers} workers, {filename}"
        )

    return bfs_ms, wall_ms


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="") as file:
        writer = csv.DictWriter(
            file, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)


parser = argparse.ArgumentParser()
parser.add_argument(
    "--datasets", nargs="+",
    choices=list(DATASETS), default=list(DATASETS)
)
parser.add_argument("--runs", type=int, default=10)
parser.add_argument("--warmups", type=int, default=1)
parser.add_argument("--seed", type=int, default=42)
parser.add_argument(
    "--prefix", default="phase3_comparison"
)
args = parser.parse_args()

if args.runs < 1 or args.warmups < 0:
    parser.error("runs must be >= 1 and warmups >= 0")

rng = random.Random(args.seed)
raw = []
summary = []

for dataset_name in args.datasets:
    dataset = DATASETS[dataset_name]
    filename = dataset[0]

    if not (ROOT / filename).is_file():
        raise FileNotFoundError(filename)

    print(f"\n=== Dataset {dataset_name} ===", flush=True)

    # Warm up every configuration before measurements.
    warmup_order = CONFIGS.copy()
    rng.shuffle(warmup_order)

    for method, workers in warmup_order:
        for _ in range(args.warmups):
            execute(method, workers, dataset)

    print("Warmups complete.", flush=True)

    # Interleave methods instead of running ten
    # consecutive measurements per configuration.
    for iteration in range(1, args.runs + 1):
        order = CONFIGS.copy()
        rng.shuffle(order)

        for position, (method, workers) in enumerate(
            order, start=1
        ):
            bfs_ms, wall_ms = execute(
                method, workers, dataset
            )

            raw.append({
                "dataset": dataset_name,
                "implementation": method,
                "workers": workers,
                "iteration": iteration,
                "execution_order": position,
                "bfs_ms": round(bfs_ms, 6),
                "wall_ms": round(wall_ms, 6),
                "timestamp_utc":
                    datetime.now(timezone.utc).isoformat(),
            })

        print(
            f"Completed round {iteration}/{args.runs}",
            flush=True
        )

    dataset_records = [
        row for row in raw
        if row["dataset"] == dataset_name
    ]

    serial_times = [
        row["bfs_ms"] for row in dataset_records
        if row["implementation"] == "serial"
    ]
    baseline = statistics.median(serial_times)

    print("\nMethod              Workers  Median(ms)  Speedup")

    for method, workers in CONFIGS:
        times = [
            row["bfs_ms"] for row in dataset_records
            if row["implementation"] == method
            and row["workers"] == workers
        ]

        median_ms = statistics.median(times)
        mean_ms = statistics.mean(times)
        speedup = baseline / median_ms

        summary.append({
            "dataset": dataset_name,
            "implementation": method,
            "workers": workers,
            "samples": len(times),
            "mean_ms": round(mean_ms, 6),
            "median_ms": round(median_ms, 6),
            "stddev_ms": round(
                statistics.stdev(times)
                if len(times) > 1 else 0.0, 6
            ),
            "min_ms": round(min(times), 6),
            "max_ms": round(max(times), 6),
            "median_speedup": round(speedup, 4),
            "efficiency_percent": round(
                speedup / workers * 100, 2
            ),
        })

        print(
            f"{method:<20}{workers:<9}"
            f"{median_ms:<12.4f}{speedup:.2f}x"
        )

output_dir = ROOT / "results"

raw_path = output_dir / f"{args.prefix}_raw.csv"
summary_path = output_dir / f"{args.prefix}_summary.csv"

write_csv(raw_path, raw)
write_csv(summary_path, summary)

print(f"\nSUCCESS: {len(raw)} measurements recorded")
print(f"Raw data: {raw_path}")
print(f"Summary: {summary_path}")
