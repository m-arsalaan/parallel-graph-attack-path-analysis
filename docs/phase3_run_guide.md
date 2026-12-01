# Phase 3 — Build, Test and Reproduction Guide

## 1. Environment

- OS: Kali Linux in VMware
- CPU: Intel Core i5-1135G7 (4 physical cores / 8 threads)
- VM: 8 vCPUs, approximately 8 GB RAM
- Language: C++17
- Tools: g++, OpenMP, Open MPI, Python 3, Matplotlib

## 2. Build Implementations

Run from the project root:

    mkdir -p build data results

    g++ -std=c++17 -O2 -Wall -Wextra src/serial_bfs.cpp -o build/serial_bfs

    g++ -std=c++17 -O2 -Wall -Wextra -fopenmp src/parallel_bfs.cpp -o build/parallel_bfs

    g++ -std=c++17 -O2 -Wall -Wextra -fopenmp src/optimized_openmp_bfs.cpp -o build/optimized_openmp_bfs

    mpic++ -std=c++17 -O2 -Wall -Wextra src/mpi_bfs.cpp -o build/mpi_bfs

## 3. Run the Sample Graph

    ./build/serial_bfs tests/fixtures/small_attack_graph.csv 0 5

    OMP_NUM_THREADS=4 ./build/parallel_bfs tests/fixtures/small_attack_graph.csv 0 5

    OMP_NUM_THREADS=4 ./build/optimized_openmp_bfs tests/fixtures/small_attack_graph.csv 0 5

    mpirun -np 4 ./build/mpi_bfs tests/fixtures/small_attack_graph.csv 0 5

Expected shortest distance: 3.

Equivalent shortest paths may differ.

## 4. Correctness Tests

    python3 tests/test_serial_bfs.py
    python3 tests/test_parallel_bfs.py
    python3 tests/test_optimized_openmp_bfs.py
    python3 tests/test_mpi_bfs.py
    python3 tests/test_extended_bfs.py
    python3 tests/test_graph_topologies.py

## 5. Dataset Generation

Generate CSV graphs using scripts/generate_graph.py.

Example for the one-million-node dataset:

    python3 scripts/generate_graph.py --nodes 1000000 --edges 5000000 --output data/graph_1m.csv --seed 42

Main benchmark datasets:

| Nodes | Edges |
|---:|---:|
| 10,000 | 50,000 |
| 100,000 | 500,000 |
| 500,000 | 2,000,000 |
| 1,000,000 | 5,000,000 |

Additional weak-scaling graphs:

| Nodes | Edges |
|---:|---:|
| 200,000 | 1,000,000 |
| 400,000 | 2,000,000 |
| 800,000 | 4,000,000 |

Generate each missing graph using the same generator
with the required node count, edge count, and seed 42.

## 6. Unified Performance Benchmark

    python3 scripts/benchmark_phase3.py --datasets 10K 100K 500K 1M --runs 10 --warmups 1 --seed 42 --prefix phase3_full_comparison

Expected: 520 measured runs.

## 7. Independent Confirmation

    python3 scripts/benchmark_phase3.py --datasets 1M --runs 10 --warmups 1 --seed 123 --prefix phase3_1m_confirmation

Expected: 130 measured runs.

## 8. Approximate Weak Scaling

    python3 scripts/benchmark_weak_scaling.py --runs 10 --warmups 1 --seed 42

Expected: 160 measured runs.

Endpoint confirmation:

    python3 scripts/confirm_weak_scaling.py

Expected: 60 measured runs.

## 9. Generate Performance Charts

    python3 scripts/plot_phase3.py

Generated figures:

- results/phase3_strong_scaling_time.png
- results/phase3_strong_scaling_speedup.png
- results/phase3_weak_scaling_time.png
- results/phase3_weak_scaling_efficiency.png

## 10. Measurement Interpretation

BFS execution time measures traversal only.
Graph loading and preprocessing are excluded.

Python benchmark wall-clock measurements include
process startup, graph loading, and other overhead.

MPI initialization introduces additional costs.
MPI experiments used multiple processes on one VM,
not separate physical computers.

Benchmark times may vary because of virtualization,
CPU scheduling, memory usage, and system conditions.

Weak scaling is approximate because graph topology
and traversal characteristics change with graph size.

Raw samples, including timing outliers, are retained
in the results directory.

## 11. Detailed Results

See docs/phase3_experimental_report.md for:

- Correctness evidence
- Strong-scaling performance
- Weak-scaling performance
- MPI runtime overhead
- Implementation trade-offs
- Experimental limitations
- Conclusions
