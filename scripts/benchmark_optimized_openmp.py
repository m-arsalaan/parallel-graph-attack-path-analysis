import csv
import os
import re
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATASETS = [
    ("10K", "data/graph_10k.csv", 10000, 50000),
    ("100K", "data/graph_100k.csv", 100000, 500000),
    ("500K", "data/graph_500k.csv", 500000, 2000000),
    ("1M", "data/graph_1m.csv", 1000000, 5000000),
]

CONFIGS = [("serial", 1)] + [
    (method, threads)
    for method in ("openmp", "optimized_openmp")
    for threads in (1, 2, 4, 8)
]

BINARIES = {
    "serial": "./build/serial_bfs",
    "openmp": "./build/parallel_bfs",
    "optimized_openmp": "./build/optimized_openmp_bfs",
}

WARMUPS = 1
RUNS = 10


def run_bfs(method, threads, filename, nodes, edges):
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(threads)

    result = subprocess.run(
        [BINARIES[method], filename, "0", str(nodes - 1)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )

    if result.returncode:
        raise RuntimeError(
            f"{method} failed:\n{result.stderr}"
        )

    def extract(label):
        match = re.search(
            rf"^{re.escape(label)}:\s*([0-9.]+)",
            result.stdout,
            re.MULTILINE,
        )
        if not match:
            raise RuntimeError(
                f"Missing {label}:\n{result.stdout}"
            )
        return float(match.group(1))

    if (
        int(extract("Total nodes")) != nodes
        or int(extract("Total edges")) != edges
        or int(extract("Reachable nodes")) != nodes
    ):
        raise AssertionError(f"Graph mismatch: {method}")

    return (
        extract("BFS execution time"),
        int(extract("Shortest distance")),
    )


rows = []

for name, filename, nodes, edges in DATASETS:
    if not (ROOT / filename).is_file():
        raise FileNotFoundError(filename)

    print(f"\n===== Dataset: {name} =====", flush=True)

    baseline_mean = None
    baseline_median = None
    expected_distance = None

    for method, threads in CONFIGS:
        print(
            f"Testing {method}: {threads} thread(s)...",
            flush=True,
        )

        measurements = []

        for iteration in range(WARMUPS + RUNS):
            elapsed, distance = run_bfs(
                method, threads, filename, nodes, edges
            )

            if expected_distance is None:
                expected_distance = distance
            elif distance != expected_distance:
                raise AssertionError(
                    f"Shortest-distance mismatch: {name}, {method}"
                )

            if iteration >= WARMUPS:
                measurements.append(elapsed)

        mean_ms = statistics.mean(measurements)
        median_ms = statistics.median(measurements)

        if method == "serial":
            baseline_mean = mean_ms
            baseline_median = median_ms

        mean_speedup = baseline_mean / mean_ms
        median_speedup = baseline_median / median_ms

        rows.append({
            "dataset": name,
            "nodes": nodes,
            "edges": edges,
            "implementation": method,
            "threads": threads,
            "mean_ms": round(mean_ms, 6),
            "median_ms": round(median_ms, 6),
            "min_ms": round(min(measurements), 6),
            "max_ms": round(max(measurements), 6),
            "mean_speedup": round(mean_speedup, 4),
            "median_speedup": round(median_speedup, 4),
            "mean_efficiency_percent":
                round(mean_speedup / threads * 100, 2),
        })

        print(
            f"{method:<17} {threads}T | "
            f"Mean: {mean_ms:.4f} ms | "
            f"Median: {median_ms:.4f} ms | "
            f"Mean speedup: {mean_speedup:.2f}x",
            flush=True,
        )

output = ROOT / "results/openmp_optimization_benchmark.csv"
output.parent.mkdir(exist_ok=True)

with output.open("w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print(f"\nSUCCESS: Results saved to {output}")
