import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

def read_csv(filename):
    with (RESULTS / filename).open(newline="") as f:
        return list(csv.DictReader(f))

strong = read_csv("phase3_full_comparison_summary.csv")
weak = read_csv("phase3_weak_scaling_summary.csv")

names = {
    "serial": "Sequential",
    "openmp": "Original OpenMP",
    "optimized_openmp": "Optimized OpenMP",
    "mpi": "MPI",
}

methods = ("openmp", "optimized_openmp", "mpi")
workers = (1, 2, 4, 8)

plt.rcParams.update({
    "figure.figsize": (9, 5.5),
    "figure.dpi": 140,
    "font.size": 10,
    "axes.grid": True,
    "grid.alpha": 0.2,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

def get(rows, dataset, method, worker, field, worker_field):
    matches = [
        r for r in rows
        if r["dataset"] == dataset
        and r["implementation"] == method
        and int(r[worker_field]) == worker
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one row: {dataset}, {method}, {worker}"
        )
    return float(matches[0][field])

def save(filename):
    plt.tight_layout()
    plt.savefig(RESULTS / filename, dpi=200, bbox_inches="tight")
    plt.close()
    print(f"Created: results/{filename}")

# 1. Strong-scaling execution time
plt.figure()

baseline = get(
    strong, "1M", "serial", 1,
    "median_ms", "workers"
)

plt.axhline(
    baseline, linestyle="--",
    color="gray",
    label="Sequential baseline"
)

for method in methods:
    values = [
        get(strong, "1M", method, w, "median_ms", "workers")
        for w in workers
    ]
    plt.plot(workers, values, marker="o", linewidth=2,
             label=names[method])

plt.xticks(workers)
plt.xlabel("Workers")
plt.ylabel("Median BFS execution time (ms)")
plt.title("Strong Scaling — 1M Nodes, 5M Edges")
plt.legend()
save("phase3_strong_scaling_time.png")

# 2. Strong-scaling speedup
plt.figure()

plt.axhline(
    1, linestyle="--", color="gray",
    label="Sequential baseline (1x)"
)

for method in methods:
    values = [
        get(strong, "1M", method, w,
            "median_speedup", "workers")
        for w in workers
    ]
    plt.plot(workers, values, marker="o", linewidth=2,
             label=names[method])

plt.xticks(workers)
plt.xlabel("Workers")
plt.ylabel("Speedup relative to sequential BFS")
plt.title("Strong Scaling — Speedup on 1M-Node Graph")
plt.legend()
save("phase3_strong_scaling_speedup.png")

# 3. Weak-scaling execution time
plt.figure()

datasets = ("100K", "200K", "400K", "800K")

for method in ("serial",) + methods:
    values = [
        get(
            weak, dataset, method, w,
            "median_ms", "scale_workers"
        )
        for dataset, w in zip(datasets, workers)
    ]
    label = (
        "Sequential (1 worker)"
        if method == "serial" else names[method]
    )
    plt.plot(workers, values, marker="o", linewidth=2,
             label=label)

plt.xticks(workers, [
    "1\n100K", "2\n200K", "4\n400K", "8\n800K"
])
plt.xlabel("Workers / Graph nodes")
plt.ylabel("Median BFS execution time (ms)")
plt.title("Approximate Weak Scaling — 5 Edges per Node")
plt.legend()
save("phase3_weak_scaling_time.png")

# 4. Weak-scaling efficiency
plt.figure()

for method in methods:
    values = [
        get(
            weak, dataset, method, w,
            "weak_efficiency_percent", "scale_workers"
        )
        for dataset, w in zip(datasets, workers)
    ]
    plt.plot(workers, values, marker="o", linewidth=2,
             label=names[method])

plt.xticks(workers)
plt.xlabel("Workers")
plt.ylabel("Weak-scaling efficiency (%)")
plt.title("Approximate Weak-Scaling Efficiency")
plt.ylim(bottom=0)
plt.legend()
save("phase3_weak_scaling_efficiency.png")

print("\nSUCCESS: 4 Phase 3 charts generated.")
