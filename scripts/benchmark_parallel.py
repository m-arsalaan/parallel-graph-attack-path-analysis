import csv
import os
import re
import statistics
import subprocess
from pathlib import Path

DATASETS = [
    ("10k", "data/graph_10k.csv", 9999),
    ("100k", "data/graph_100k.csv", 99999),
    ("500k", "data/graph_500k.csv", 499999),
    ("1m", "data/graph_1m.csv", 999999),
]
CONFIGS = [
    ("serial", 1),
    ("openmp", 1),
    ("openmp", 2),
    ("openmp", 4),
    ("openmp", 8),
]

RUNS = 10


def execute(method, threads, filename, target):
    program = (
        "./build/serial_bfs"
        if method == "serial"
        else "./build/parallel_bfs"
    )

    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(threads)
    env["OMP_DYNAMIC"] = "FALSE"

    result = subprocess.run(
        [program, filename, "0", str(target)],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )

    def extract(pattern):
        match = re.search(pattern, result.stdout)
        if not match:
            raise RuntimeError(
                f"Missing output field: {pattern}\n{result.stdout}"
            )
        return match.group(1)

    time_ms = float(
        extract(r"BFS execution time:\s*([\d.]+)")
    )
    reachable = int(
        extract(r"Reachable nodes:\s*(\d+)")
    )
    distance = int(
        extract(r"Shortest distance:\s*(\d+)")
    )

    return time_ms, reachable, distance


rows = []

for name, filename, target in DATASETS:
    print(f"\n===== Dataset: {name} =====", flush=True)

    measurements = {}
    expected = None

    for method, threads in CONFIGS:
        print(f"Testing {method}, {threads} thread(s)...",
              flush=True)

        times = []

        for attempt in range(RUNS + 1):
            time_ms, reachable, distance = execute(
                method, threads, filename, target
            )

            if expected is None:
                expected = (reachable, distance)

            if (reachable, distance) != expected:
                raise RuntimeError(
                    f"Correctness mismatch: {name}, "
                    f"{method}, threads={threads}"
                )

            if attempt > 0:
                times.append(time_ms)

        measurements[(method, threads)] = times

    baseline = statistics.mean(
        measurements[("serial", 1)]
    )

    for method, threads in CONFIGS:
        times = measurements[(method, threads)]
        mean_ms = statistics.mean(times)
        median_ms = statistics.median(times)

        speedup = baseline / mean_ms
        efficiency = speedup / threads * 100

        row = {
            "dataset": name,
            "implementation": method,
            "threads": threads,
            "mean_ms": round(mean_ms, 6),
            "median_ms": round(median_ms, 6),
            "min_ms": round(min(times), 6),
            "max_ms": round(max(times), 6),
            "speedup": round(speedup, 4),
            "efficiency_percent": round(efficiency, 2),
        }
        rows.append(row)

        print(
            f"{method:8} {threads} thread(s) | "
            f"Mean: {mean_ms:.4f} ms | "
            f"Speedup: {speedup:.2f}x | "
            f"Efficiency: {efficiency:.1f}%"
        )

Path("results").mkdir(exist_ok=True)

output = "results/parallel_benchmark.csv"

with open(output, "w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print(f"\nBenchmark completed. Results saved to {output}")
