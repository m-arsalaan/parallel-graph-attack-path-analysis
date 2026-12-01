# Phase 3 — Parallel BFS Experimental Report

## 1. Overview

This phase evaluates parallel Breadth-First Search (BFS) for
directed network attack graphs.

Four C++ implementations are compared:

1. Sequential BFS — reference implementation.
2. Original OpenMP BFS — parallel frontier processing.
3. Optimized OpenMP BFS — CSR storage, guided scheduling,
   atomic node discovery, and thread-local frontier buffers.
4. MPI BFS — partitioned graph processing with message passing.

The main objectives are to verify correctness, measure speedup,
study strong and weak scaling, and identify implementation
trade-offs.

## 2. Experimental Environment

- Host processor: Intel Core i5-1135G7, 4 cores / 8 threads.
- Operating environment: Kali Linux in VMware.
- Guest allocation: 8 vCPUs and approximately 8 GB RAM.
- Language: C++17.
- Parallel programming: OpenMP and MPI.
- Python used for dataset generation, testing, and benchmarking.

All experiments were performed within one virtual machine.
MPI was not evaluated across separate physical computers.

## 3. Parallelization Approach

### 3.1 Original OpenMP

The graph is explored level by level. Threads share the
current frontier and discover neighboring nodes using atomic
operations. Frontier updates require synchronization.

### 3.2 Optimized OpenMP

The optimized version uses Compressed Sparse Row (CSR)
storage, guided scheduling, and thread-local discovery
buffers. Local frontiers are merged after parallel work.

These modifications aim to improve memory access, workload
distribution, and synchronization overhead.

### 3.3 MPI

Graph vertices are assigned to processes using cyclic
ownership. Each rank stores its owned vertices' outgoing
edges and exchanges discoveries with other ranks.

The implementation uses MPI_Alltoallv for discovery
messages and collective operations for synchronization.

Each process currently reads the CSV input during setup.
Graph loading is therefore not fully distributed.

## 4. Correctness Validation

Validation included:

- 192 MPI correctness checks.
- 192 optimized OpenMP correctness checks.
- 468 exhaustive checks on the six-node graph.
- 260 checks across five graph structures.
- 12 checks on newly generated scaling datasets.

Total: 1,124 successful checks.

Tests compared reachable-node counts, shortest distances,
and, in extended tests, reconstructed shortest-path edges.

These checks provide experimental correctness evidence
but do not constitute proof for every possible input graph.

## 5. Benchmark Methodology

Main datasets:

| Dataset | Vertices | Edges |
|---|---:|---:|
| 10K | 10,000 | 50,000 |
| 100K | 100,000 | 500,000 |
| 500K | 500,000 | 2,000,000 |
| 1M | 1,000,000 | 5,000,000 |

The unified benchmark used:

- 1 warm-up per configuration.
- 10 measured repetitions.
- Randomized execution order in each measurement round.
- Sequential and parallel correctness checks.
- Raw timing preservation.
- Median, mean, minimum, maximum, and standard deviation.

The primary performance metric is BFS traversal time.
Graph loading and preprocessing are excluded from the
implementation-reported BFS timer.

Separate wall-clock measurements include process startup,
graph loading, and other application overhead.

Speedup is calculated as:

Speedup = Sequential BFS time / Parallel BFS time

Parallel efficiency is:

Efficiency (%) = Speedup / Number of workers * 100

Speedup results in this report use medians.

## 6. Strong-Scaling Results

Strong scaling keeps the graph fixed while the number
of workers increases.

### 6.1 One-Million-Vertex Graph

Results from the first full benchmark:

| Implementation | Workers | Median BFS (ms) | Speedup |
|---|---:|---:|---:|
| Sequential | 1 | 136.39 | 1.00x |
| Original OpenMP | 8 | 65.37 | 2.09x |
| Optimized OpenMP | 8 | 53.01 | 2.57x |
| MPI | 4 | 111.89 | 1.22x |
| MPI | 8 | 168.63 | 0.81x |

Optimized OpenMP was approximately 18.9% faster than
original OpenMP by median BFS time at eight threads
in the first full experiment.

An independent experiment reported:

- Sequential: 127.65 ms.
- Original OpenMP, 8 threads: 54.90 ms.
- Optimized OpenMP, 8 threads: 50.91 ms.
- MPI, 4 processes: 107.57 ms.
- MPI, 8 processes: 113.88 ms.

The optimized implementation achieved 2.51x speedup
in the independent experiment.

### 6.2 Figures

![Strong scaling execution time](../results/phase3_strong_scaling_time.png)

![Strong scaling speedup](../results/phase3_strong_scaling_speedup.png)

Figures use medians from the first full experiment.
Independent confirmation results are discussed separately.

## 7. Approximate Weak Scaling

The target workload was approximately 100,000 vertices
and 500,000 edges per parallel worker.

| Workers | Vertices | Edges |
|---|---:|---:|
| 1 | 100,000 | 500,000 |
| 2 | 200,000 | 1,000,000 |
| 4 | 400,000 | 2,000,000 |
| 8 | 800,000 | 4,000,000 |

Weak-scaling efficiency is calculated independently
for each parallel implementation:

Efficiency (%) = T(1 worker, 100K graph) /
                 T(p workers, p * 100K graph) * 100

### 7.1 Eight-Worker Results

| Implementation | Median BFS (ms) | Weak efficiency |
|---|---:|---:|
| Original OpenMP | 49.26 | 21.72% |
| Optimized OpenMP | 43.32 | 16.23% |
| MPI | 109.55 | 11.19% |

Independent confirmation efficiencies:

| Implementation | Confirmation efficiency |
|---|---:|
| Original OpenMP | 20.44% |
| Optimized OpenMP | 15.21% |
| MPI | 14.72% |

Optimized OpenMP had the lowest median execution time
among the parallel methods at eight workers.

However, all implementations showed declining
weak-scaling efficiency.

The experiment is approximate because graph structure,
frontier sizes, BFS depth, and communication work can
change as graph size increases.

### 7.2 Figures

![Weak scaling execution time](../results/phase3_weak_scaling_time.png)

![Weak scaling efficiency](../results/phase3_weak_scaling_efficiency.png)

## 8. Runtime Overhead and Variability

A separate MPI runtime probe measured:

| MPI processes | MPI_Init (ms) | Total wall time (ms) |
|---|---:|---:|
| 1 | 1,229 | 1,918 |
| 4 | 1,306 | 1,980 |
| 8 | 1,318 | 2,054 |

MPI_Finalize took approximately 48 ms in these probes.

These measurements show substantial initialization
overhead in this environment. MPI traversal timings
alone do not represent total application execution time.

Significant traversal-time outliers were also observed,
including in OpenMP configurations.

For the 1M-node graph, the first experiment recorded:

- Original OpenMP, 8 threads: maximum 535.25 ms.
- Optimized OpenMP, 8 threads: maximum 306.91 ms.
- MPI, 8 processes: maximum 502.02 ms.

The confirmation experiment also contained OpenMP
timing spikes, while MPI eight-process performance
was substantially different.

All recorded measurements were retained. The cause
of these fluctuations has not been conclusively
established. Virtual machine scheduling and resource
contention are possible contributors.

## 9. Performance Trade-Off Analysis

| Method | Strengths | Limitations |
|---|---|---|
| Sequential | Simple, reliable baseline | No parallel acceleration |
| Original OpenMP | Shared-memory parallelism | Synchronization and frontier overhead |
| Optimized OpenMP | Faster median traversal on large tested graphs | CSR preprocessing and remaining overhead |
| MPI | Separate process ownership and message passing | Communication, synchronization, and startup costs |

Optimized OpenMP provides the strongest median
traversal performance in the tested large-graph cases.

MPI demonstrates a second parallel programming
paradigm, but its performance is not consistently
better than the sequential baseline.

Performance conclusions apply to this implementation,
these synthetic workloads, and this virtualized system.
They should not be generalized to multi-node clusters.

## 10. Limitations

- Benchmarks were performed on one VMware guest.
- Eight vCPUs do not represent eight independent
  physical CPU cores.
- All main datasets are synthetically generated.
- Different graph topologies may produce other results.
- CSR construction is excluded from traversal timing.
- MPI initialization and input loading add overhead.
- MPI input loading is replicated across ranks.
- Weak scaling does not hold BFS work per worker
  exactly constant.
- The optimization components were evaluated together,
  not in a separate ablation experiment.
- Timing outliers remain unexplained.

## 11. Conclusions

Four BFS implementations were evaluated successfully.

The optimized OpenMP implementation achieved 2.57x
median speedup over sequential BFS on the one-million-
vertex graph in the first full experiment, with 2.51x
speedup in an independent confirmation experiment.

MPI successfully implemented distributed-process BFS,
but showed communication and runtime overhead as well
as unstable scaling at higher process counts.

Both strong and approximate weak scaling were studied
using repeatable scripts, saved raw timings, and
independent confirmation experiments.

Phase 3 provides an implementation and experimental
foundation for later attack-path analysis features.

## 12. Reproducibility and Evidence

Key scripts:

- scripts/benchmark_phase3.py
- scripts/benchmark_weak_scaling.py
- scripts/confirm_weak_scaling.py
- scripts/plot_phase3.py

Key tests:

- tests/test_mpi_bfs.py
- tests/test_optimized_openmp_bfs.py
- tests/test_extended_bfs.py
- tests/test_graph_topologies.py

Raw measurements and summary tables are preserved
in the results/ directory.

The original benchmark datasets can be regenerated
using scripts/generate_graph.py and seed 42.

## 13. Provisional Complex-Problem Evidence Mapping

| Project activity | Supporting evidence |
|---|---|
| Algorithm design | Sequential, OpenMP, optimized OpenMP, and MPI implementations |
| Parallel decomposition | Thread-level frontiers and MPI vertex ownership |
| Performance evaluation | Strong and weak scaling measurements |
| Experimental validation | Automated correctness checks and repeated benchmarks |
| Trade-off analysis | Memory, synchronization, communication, and startup costs |
| Technical communication | Experimental report, figures, and reproducible scripts |

This is an evidence mapping only. Official CP numbers
and wording must be aligned with the instructor's
actual assessment criteria before submission.
