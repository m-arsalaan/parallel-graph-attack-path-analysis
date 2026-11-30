import csv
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

CONFIGS = [
    ("serial", 1),
    ("mpi", 1),
    ("mpi", 2),
    ("mpi", 4),
    ("mpi", 8),
]

WARMUPS = 1
RUNS = 10


def run_bfs(method, processes, filename, target, nodes, edges):
    if method == "serial":
        command = [
            "./build/serial_bfs", filename, "0", str(target)
        ]
    else:
        command = [
            "mpirun", "-np", str(processes),
            "./build/mpi_bfs", filename, "0", str(target)
        ]

    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=180
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(command)}\n"
            f"{result.stderr}"
        )

    def extract(label):
        match = re.search(
            rf"^{re.escape(label)}:\s*([0-9.]+)",
            result.stdout,
            re.MULTILINE
        )
        if not match:
            raise RuntimeError(
                f"Missing {label}:\n{result.stdout}"
            )
        return float(match.group(1))

    actual_nodes = int(extract("Total nodes"))
    actual_edges = int(extract("Total edges"))
    reachable = int(extract("Reachable nodes"))
    distance = int(extract("Shortest distance"))
    time_ms = extract("BFS execution time")

    if (actual_nodes != nodes or
        actual_edges != edges or
        reachable != nodes):
        raise AssertionError(
            f"Incorrect graph result: {method}, {filename}"
        )

    return time_ms, distance


rows = []

for name, filename, nodes, edges in DATASETS:
    if not (ROOT / filename).is_file():
        raise FileNotFoundError(filename)

    print(f"\n===== Dataset: {name} =====", flush=True)

    baseline = None
    expected_distance = None

    for method, processes in CONFIGS:
        print(
            f"Testing {method}, {processes} process(es)...",
            flush=True
        )

        times = []

        for iteration in range(WARMUPS + RUNS):
            elapsed, distance = run_bfs(
                method, processes, filename,
                nodes - 1, nodes, edges
            )

            if expected_distance is None:
                expected_distance = distance
            elif distance != expected_distance:
                raise AssertionError(
                    f"Distance mismatch: {name}, "
                    f"{method}, processes={processes}"
                )

            if iteration >= WARMUPS:
                times.append(elapsed)

        mean_ms = statistics.mean(times)

        if method == "serial":
            baseline = mean_ms

        speedup = baseline / mean_ms
        efficiency = speedup / processes * 100

        rows.append({
            "dataset": name,
            "nodes": nodes,
            "edges": edges,
            "implementation": method,
            "processes": processes,
            "mean_ms": round(mean_ms, 6),
            "median_ms": round(statistics.median(times), 6),
            "min_ms": round(min(times), 6),
            "max_ms": round(max(times), 6),
            "speedup": round(speedup, 4),
            "efficiency_percent": round(efficiency, 2),
        })

        print(
            f"{method:6} {processes} process(es) | "
            f"Mean: {mean_ms:.4f} ms | "
            f"Speedup: {speedup:.2f}x | "
            f"Efficiency: {efficiency:.1f}%",
            flush=True
        )

output = ROOT / "results/mpi_benchmark.csv"
output.parent.mkdir(exist_ok=True)

with output.open("w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print(f"\nSUCCESS: MPI benchmarks saved to {output}")
