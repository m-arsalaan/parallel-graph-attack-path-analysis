import csv
import re
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = ROOT / "build" / "serial_bfs"

DATASETS = [
    ("Small", "graph_10k.csv", 10000, 50000),
    ("Medium", "graph_100k.csv", 100000, 500000),
    ("Large", "graph_500k.csv", 500000, 2000000),
]

RUNS = 10
results = []

def run_bfs(filename, nodes, edges):
    target = nodes - 1

    completed = subprocess.run(
        [str(PROGRAM), str(ROOT / "data" / filename),
         "0", str(target)],
        capture_output=True,
        text=True,
        check=True
    )

    output = completed.stdout

    assert f"Total nodes: {nodes}\n" in output
    assert f"Total edges: {edges}\n" in output
    assert f"Reachable nodes: {nodes}\n" in output

    match = re.search(
        r"BFS execution time:\s*([\d.]+)\s*ms", output
    )

    if not match:
        raise RuntimeError("BFS timing not found.")

    return float(match.group(1))

print("Sequential BFS Benchmark")
print("-" * 50)

for name, filename, nodes, edges in DATASETS:
    run_bfs(filename, nodes, edges)  # Warm-up

    timings = [
        run_bfs(filename, nodes, edges)
        for _ in range(RUNS)
    ]

    row = {
        "dataset": name,
        "nodes": nodes,
        "edges": edges,
        "runs": RUNS,
        "mean_ms": round(statistics.mean(timings), 6),
        "median_ms": round(statistics.median(timings), 6),
        "min_ms": round(min(timings), 6),
        "max_ms": round(max(timings), 6),
    }

    results.append(row)

    print(f"{name}: {nodes:,} nodes, {edges:,} edges")
    print(f"  Mean:   {row['mean_ms']:.6f} ms")
    print(f"  Median: {row['median_ms']:.6f} ms")
    print(f"  Min:    {row['min_ms']:.6f} ms")
    print(f"  Max:    {row['max_ms']:.6f} ms")

output_file = ROOT / "results" / "serial_benchmark.csv"

with open(output_file, "w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=results[0].keys())
    writer.writeheader()
    writer.writerows(results)

print("-" * 50)
print(f"Results saved to: {output_file}")
