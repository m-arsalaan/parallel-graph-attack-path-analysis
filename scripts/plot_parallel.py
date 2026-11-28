import csv
import matplotlib.pyplot as plt

with open("results/parallel_benchmark.csv", newline="") as f:
    rows = list(csv.DictReader(f))

threads = [1, 2, 4, 8]
datasets = ["10k", "100k", "500k", "1m"]

def values(dataset, metric):
    selected = [
        r for r in rows
        if r["dataset"] == dataset
        and r["implementation"] == "openmp"
    ]
    by_threads = {
        int(r["threads"]): float(r[metric])
        for r in selected
    }
    return [by_threads[t] for t in threads]

# Figure 1: Observed vs ideal speedup
plt.figure(figsize=(8, 5))

for dataset in datasets:
    plt.plot(
        threads, values(dataset, "speedup"),
        marker="o", label=f"{dataset} nodes"
    )

plt.plot(
    threads, threads, linestyle="--",
    label="Ideal linear speedup"
)

plt.xlabel("Number of OpenMP Threads")
plt.ylabel("Speedup (×)")
plt.title("OpenMP BFS: Observed vs Ideal Speedup")
plt.xticks(threads)
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig("results/phase2_speedup.png", dpi=200)
plt.close()

# Figure 2: Parallel efficiency
plt.figure(figsize=(8, 5))

for dataset in datasets:
    plt.plot(
        threads,
        values(dataset, "efficiency_percent"),
        marker="o", label=f"{dataset} nodes"
    )

plt.axhline(
    100, linestyle="--",
    label="Ideal efficiency (100%)"
)

plt.xlabel("Number of OpenMP Threads")
plt.ylabel("Parallel Efficiency (%)")
plt.title("OpenMP BFS: Parallel Efficiency")
plt.xticks(threads)
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig("results/phase2_efficiency.png", dpi=200)
plt.close()

print("Generated:")
print("results/phase2_speedup.png")
print("results/phase2_efficiency.png")
