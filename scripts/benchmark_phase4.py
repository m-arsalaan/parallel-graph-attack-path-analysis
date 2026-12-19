import csv
import os
import random
import re
import statistics
import subprocess
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = "data/graph_1m.csv"
NODES = 1_000_000
EDGES = 5_000_000
TARGET = NODES - 1

BINARIES = {
    "serial": "./build/serial_bfs",
    "openmp": "./build/parallel_bfs",
    "optimized_openmp": "./build/optimized_openmp_bfs",
    "mpi": "./build/mpi_bfs",
    "hybrid": "./build/hybrid_bfs",
}

CONFIGS = [
    {"method": "serial", "processes": 1, "threads": 1},
]

for method in ("openmp", "optimized_openmp"):
    for threads in (1, 2, 4, 8):
        CONFIGS.append({
            "method": method,
            "processes": 1,
            "threads": threads,
        })

for processes in (1, 2, 4, 8):
    CONFIGS.append({
        "method": "mpi",
        "processes": processes,
        "threads": 1,
    })

for processes, threads in ((2, 2), (2, 4), (4, 2)):
    CONFIGS.append({
        "method": "hybrid",
        "processes": processes,
        "threads": threads,
    })

WARMUPS = 1
RUNS = 10
SEED = 42


def extract(output, label):
    match = re.search(
        rf"^{re.escape(label)}:\s*([0-9.]+)",
        output,
        re.MULTILINE,
    )
    if not match:
        raise RuntimeError(
            f"Missing '{label}' in output:\n{output}"
        )
    return float(match.group(1))


def execute(config):
    method = config["method"]
    processes = config["processes"]
    threads = config["threads"]

    if method in ("serial", "openmp", "optimized_openmp"):
        command = [
            BINARIES[method],
            DATASET,
            "0",
            str(TARGET),
        ]

    elif method == "mpi":
        command = [
            "mpirun",
            "--map-by", "slot",
            "--bind-to", "core",
            "-np", str(processes),
            BINARIES[method],
            DATASET,
            "0",
            str(TARGET),
        ]

    else:
        command = [
            "mpirun",
            "--map-by", "slot",
            "--bind-to", "none",
            "-np", str(processes),
            BINARIES[method],
            DATASET,
            "0",
            str(TARGET),
        ]

    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(threads)
    env["OMP_DYNAMIC"] = "FALSE"
    env["OMP_PLACES"] = "cores"
    env["OMP_PROC_BIND"] = "close"

    started = time.perf_counter()

    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )

    wall_ms = (time.perf_counter() - started) * 1000

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(command)}\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )

    nodes = int(extract(result.stdout, "Total nodes"))
    edges = int(extract(result.stdout, "Total edges"))
    reachable = int(extract(result.stdout, "Reachable nodes"))
    distance = int(extract(result.stdout, "Shortest distance"))
    bfs_ms = extract(result.stdout, "BFS execution time")

    if nodes != NODES or edges != EDGES:
        raise AssertionError(
            f"Graph mismatch: {method}, {processes} processes, "
            f"{threads} threads"
        )

    if reachable != NODES:
        raise AssertionError(
            f"Reachability mismatch: {method}, "
            f"reachable={reachable}"
        )

    return bfs_ms, wall_ms, distance


def config_name(c):
    method = c["method"]
    if method == "serial":
        return "serial"
    if method in ("openmp", "optimized_openmp"):
        return f"{method}_{c['threads']}T"
    if method == "mpi":
        return f"mpi_{c['processes']}P"
    return f"hybrid_{c['processes']}P_{c['threads']}T"


def main():
    if not (ROOT / DATASET).is_file():
        raise FileNotFoundError(ROOT / DATASET)

    for name, path in BINARIES.items():
        if not (ROOT / path).is_file():
            raise FileNotFoundError(ROOT / path)

    print("PHASE 4 BENCHMARK")
    print("=" * 72)
    print(f"Dataset: {DATASET}")
    print(f"Nodes: {NODES:,}")
    print(f"Edges: {EDGES:,}")
    print(f"Configurations: {len(CONFIGS)}")
    print(f"Warm-ups: {WARMUPS}")
    print(f"Measured runs: {RUNS}")
    print("=" * 72)

    rng = random.Random(SEED)
    raw = []
    distances = {}

    print("\nStarting warm-up runs...", flush=True)

    warmup_order = CONFIGS.copy()
    rng.shuffle(warmup_order)

    for index, config in enumerate(warmup_order, 1):
        bfs_ms, _, distance = execute(config)
        distances[config_name(config)] = distance

        print(
            f"Warm-up {index}/{len(CONFIGS)}: "
            f"{config_name(config)} | {bfs_ms:.4f} ms",
            flush=True,
        )

    expected_distance = distances["serial"]

    for name, distance in distances.items():
        if distance != expected_distance:
            raise AssertionError(
                f"Shortest-distance mismatch: {name}, "
                f"expected={expected_distance}, actual={distance}"
            )

    print(
        f"\nWarm-ups complete. Expected shortest distance: "
        f"{expected_distance}",
        flush=True,
    )

    for iteration in range(1, RUNS + 1):
        order = CONFIGS.copy()
        rng.shuffle(order)

        print(
            f"\n===== ROUND {iteration}/{RUNS} =====",
            flush=True,
        )

        for position, config in enumerate(order, 1):
            name = config_name(config)
            bfs_ms, wall_ms, distance = execute(config)

            if distance != expected_distance:
                raise AssertionError(
                    f"Distance mismatch in {name}"
                )

            raw.append({
                "dataset": "1M",
                "nodes": NODES,
                "edges": EDGES,
                "configuration": name,
                "implementation": config["method"],
                "processes": config["processes"],
                "threads_per_process": config["threads"],
                "total_workers": (
                    config["processes"] * config["threads"]
                ),
                "iteration": iteration,
                "execution_order": position,
                "bfs_ms": round(bfs_ms, 6),
                "wall_ms": round(wall_ms, 6),
                "timestamp_utc": datetime.now(
                    timezone.utc
                ).isoformat(),
            })

            print(
                f"{position:02d}/{len(order)} "
                f"{name:<24} BFS={bfs_ms:10.4f} ms "
                f"Wall={wall_ms:10.4f} ms",
                flush=True,
            )

    grouped = defaultdict(list)

    for record in raw:
        grouped[record["configuration"]].append(
            record["bfs_ms"]
        )

    serial_mean = statistics.mean(grouped["serial"])
    summary = []

    for config in CONFIGS:
        name = config_name(config)
        values = grouped[name]
        mean_ms = statistics.mean(values)
        median_ms = statistics.median(values)
        std_ms = statistics.stdev(values) if len(values) > 1 else 0

        workers = config["processes"] * config["threads"]
        speedup = serial_mean / mean_ms

        summary.append({
            "dataset": "1M",
            "configuration": name,
            "implementation": config["method"],
            "processes": config["processes"],
            "threads_per_process": config["threads"],
            "total_workers": workers,
            "mean_ms": round(mean_ms, 6),
            "median_ms": round(median_ms, 6),
            "stddev_ms": round(std_ms, 6),
            "min_ms": round(min(values), 6),
            "max_ms": round(max(values), 6),
            "speedup": round(speedup, 4),
            "efficiency_percent": round(
                speedup / workers * 100, 2
            ),
        })

    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)

    raw_path = results_dir / "phase4_1m_raw.csv"
    summary_path = results_dir / "phase4_1m_summary.csv"

    for path, rows in (
        (raw_path, raw),
        (summary_path, summary),
    ):
        with path.open("w", newline="") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=list(rows[0].keys()),
            )
            writer.writeheader()
            writer.writerows(rows)

    print("\n" + "=" * 72)
    print("PHASE 4 SUMMARY — 1M GRAPH")
    print("=" * 72)
    print(
        f"{'Configuration':<25} {'Mean ms':>12} "
        f"{'Std dev':>12} {'Speedup':>10}"
    )

    for row in sorted(summary, key=lambda x: x["mean_ms"]):
        print(
            f"{row['configuration']:<25} "
            f"{row['mean_ms']:>12.4f} "
            f"{row['stddev_ms']:>12.4f} "
            f"{row['speedup']:>9.2f}x"
        )

    print(f"\nRaw results: {raw_path}")
    print(f"Summary:     {summary_path}")
    print("BENCHMARK COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    main()
