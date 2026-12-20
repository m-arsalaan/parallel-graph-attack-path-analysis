# Parallel Graph and Attack-Path Analysis

![C++](https://img.shields.io/badge/C++-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![OpenMP](https://img.shields.io/badge/OpenMP-239120?style=for-the-badge)
![MPI](https://img.shields.io/badge/MPI-Distributed-orange?style=for-the-badge)
![Linux](https://img.shields.io/badge/Linux-FCC624?style=for-the-badge&logo=linux&logoColor=black)


A C++ project that evaluates sequential, shared-memory parallel, distributed-process, and hybrid MPI + OpenMP implementations of Breadth-First Search (BFS) on synthetic directed attack-graph datasets.

The current implementation focuses on graph reachability and shortest-path traversal. It also provides correctness tests, reproducible benchmark scripts, and strong- and approximate weak-scaling analysis.

## BFS implementations

The following BFS implementations are included:

| Implementation | Description |
|---|---|
| Sequential BFS | Single-threaded reference implementation |
| Original OpenMP BFS | Level-synchronous frontier processing using shared-memory threads |
| CSR-Optimized OpenMP BFS | CSR graph storage, guided scheduling, atomic node discovery, and thread-local frontier buffers |
| MPI-Based Distributed BFS | Cyclic vertex ownership, discovery-message exchange with `MPI_Alltoallv`, and collective synchronization |
| Hybrid MPI + OpenMP BFS | Distributed vertex ownership, local CSR storage, parallel frontier processing, and MPI communication |

The MPI implementation was evaluated using multiple processes within one VMware virtual machine. It has not been benchmarked across separate physical machines. Each MPI process currently reads the CSV input during setup, so input loading is replicated rather than fully distributed.

**Scope note:** The project focuses on BFS-based reachability and shortest-path analysis on synthetic directed attack graphs. The hybrid implementation combines MPI distributed processing with OpenMP shared-memory parallelism.

## Technology stack

- **C++17** — BFS implementations
- **OpenMP** — Shared-memory parallel processing
- **Open MPI** — Multi-process message passing
- **Python 3** — Dataset generation, automated tests, benchmarking, and plotting
- **Matplotlib** — Performance charts

## Repository structure

```text
.
├── src/       # Sequential, OpenMP, optimized OpenMP, MPI, and hybrid BFS
├── scripts/   # Dataset generation, benchmarks, confirmation, and plotting
├── tests/     # Automated correctness and graph-topology tests
├── results/   # Raw benchmark CSVs, summaries, and performance charts
└── docs/      # Project run guides and experimental documentation
```

Generated graph datasets are created locally in `data/` when needed. The generated CSV files are excluded from Git to avoid committing large reproducible datasets.

## Build the implementations

### Requirements

Install a C++17 compiler, OpenMP support, Open MPI development tools, Python 3, and Matplotlib.

From the repository root, build all five implementations:

```bash
mkdir -p build data results

g++ -std=c++17 -O2 -Wall -Wextra \
  src/serial_bfs.cpp -o build/serial_bfs

g++ -std=c++17 -O2 -Wall -Wextra -fopenmp \
  src/parallel_bfs.cpp -o build/parallel_bfs

g++ -std=c++17 -O2 -Wall -Wextra -fopenmp \
  src/optimized_openmp_bfs.cpp -o build/optimized_openmp_bfs

mpic++ -std=c++17 -O2 -Wall -Wextra \
  src/mpi_bfs.cpp -o build/mpi_bfs

mpic++ -std=c++17 -O3 -Wall -Wextra -fopenmp \
  src/hybrid_bfs.cpp -o build/hybrid_bfs
```

## Run the sample graph

The included small graph fixture can be used to run each implementation:

```bash
./build/serial_bfs tests/fixtures/small_attack_graph.csv 0 5

OMP_NUM_THREADS=4 ./build/parallel_bfs \
  tests/fixtures/small_attack_graph.csv 0 5

OMP_NUM_THREADS=4 ./build/optimized_openmp_bfs \
  tests/fixtures/small_attack_graph.csv 0 5

mpirun -np 4 ./build/mpi_bfs \
  tests/fixtures/small_attack_graph.csv 0 5

OMP_NUM_THREADS=2 OMP_DYNAMIC=FALSE mpirun --oversubscribe \
  -np 2 ./build/hybrid_bfs tests/fixtures/small_attack_graph.csv 0 5
```

The expected shortest distance for this fixture is **3**. Equivalent shortest paths may differ because parallel discovery order can vary.

## Run correctness tests

Run the automated tests from the repository root:

```bash
python3 tests/test_serial_bfs.py
python3 tests/test_parallel_bfs.py
python3 tests/test_optimized_openmp_bfs.py
python3 tests/test_mpi_bfs.py
python3 tests/test_extended_bfs.py
python3 -u tests/test_hybrid_bfs.py
python3 tests/test_graph_topologies.py
```

The Phase 3 experimental report records **1,124 successful correctness checks** across the documented validation categories. These are test results, not a proof for every possible graph.

## Generate datasets and reproduce benchmarks

Example: generate the 1-million-vertex, 5-million-edge graph:

```bash
python3 scripts/generate_graph.py \
  --nodes 1000000 \
  --edges 5000000 \
  --output data/graph_1m.csv \
  --seed 42
```

Run the main strong-scaling benchmark:

```bash
python3 scripts/benchmark_phase3.py \
  --datasets 10K 100K 500K 1M \
  --runs 10 \
  --warmups 1 \
  --seed 42 \
  --prefix phase3_full_comparison
```

Run the 1M-graph independent confirmation:

```bash
python3 scripts/benchmark_phase3.py \
  --datasets 1M \
  --runs 10 \
  --warmups 1 \
  --seed 123 \
  --prefix phase3_1m_confirmation
```

Run weak-scaling experiments and their confirmation:

```bash
python3 scripts/benchmark_weak_scaling.py \
  --runs 10 --warmups 1 --seed 42

python3 scripts/confirm_weak_scaling.py
```

Generate the four Phase 3 charts:

```bash
python3 scripts/plot_phase3.py
```

See [Phase 3 Run Guide](docs/phase3_run_guide.md) for the complete reproduction instructions and [Phase 3 Experimental Report](docs/phase3_experimental_report.md) for methodology, raw-result interpretation, and limitations.

## Selected Phase 3 results

On the 1-million-vertex graph in the first full benchmark campaign:

| Implementation | Configuration | Median BFS time | Speedup |
|---|---:|---:|---:|
| Sequential BFS | 1 process | 136.39 ms | 1.00x |
| Original OpenMP BFS | 8 threads | 65.37 ms | 2.09x |
| CSR-Optimized OpenMP BFS | 8 threads | 53.01 ms | 2.57x |
| MPI-Based Distributed BFS | 4 processes | 111.89 ms | 1.22x |
| MPI-Based Distributed BFS | 8 processes | 168.63 ms | 0.81x |

An independent 1M-graph confirmation recorded **2.51x speedup** for CSR-Optimized OpenMP with eight threads.

The experiments were run in Kali Linux under VMware on an Intel Core i5-1135G7 host, using an 8-vCPU VM allocation. MPI results therefore describe multi-process execution within one VM, not a multi-node cluster. BFS traversal timings exclude graph loading and preprocessing. Weak scaling is approximate because graph topology and traversal characteristics change with dataset size.

The committed `results/` directory contains benchmark CSVs, summary files, and the Phase 2 and Phase 3 performance charts. Raw samples are retained, including timing outliers; consult the experimental report before drawing conclusions from individual measurements.

## Documentation

- [Phase 3 Run Guide](docs/phase3_run_guide.md)
- [Phase 3 Experimental Report](docs/phase3_experimental_report.md)
- [Phase 2 Run Guide](docs/phase2_run_guide.md)
- [Phase 1 Run Guide](docs/phase1_run_guide.md)
- [Parallelization Plan](docs/parallelization_plan.md)

## Development branches

- `main` — default branch
- `develop` — development and integration branch
- `feature/*` — feature-specific development branches



## Phase 4 — Hybrid BFS

### Hybrid MPI + OpenMP BFS

Combines MPI distributed processing with OpenMP shared-memory parallelism using cyclic vertex ownership, local CSR storage, parallel frontier processing, thread-local communication buffers, and MPI collective communication.

Build: `mpic++ -O3 -fopenmp -std=c++17 -Wall -Wextra -pedantic src/hybrid_bfs.cpp -o build/hybrid_bfs`

Run: `OMP_NUM_THREADS=4 OMP_DYNAMIC=FALSE mpirun --oversubscribe --map-by slot --bind-to none -np 2 ./build/hybrid_bfs data/graph_1m.csv 0 999999`

Hybrid correctness tests: 24 checks across six graph types and four MPI/OpenMP configurations. Run with `python3 -u tests/test_hybrid_bfs.py`.

Generate the 1M test graph using the dataset-generation instructions earlier in this README.

### Critical-Path Analysis

Analyzes intermediate nodes and edges on one selected shortest path. Classifications are TARGET-CRITICAL, PATH-DISRUPTING, and NOT PATH-CRITICAL.

Build: `g++ -O3 -march=native -std=c++17 -Wall -Wextra -pedantic src/critical_path_analysis.cpp -o build/critical_path_analysis`

Run: `./build/critical_path_analysis data/graph_15m.csv 0 14999999`

Tests: `python3 -m pytest -q tests/test_critical_path_analysis.py` (4 tests).

Limitation: This is targeted analysis of one selected shortest path, not exhaustive graph-wide criticality or attack-risk scoring.

### Controlled 15M-Node Benchmark

Seven measured rounds on a graph with 15 million nodes and 75 million edges:

| Configuration | Median BFS time | Speedup |
|---|---:|---:|
| Serial | 3368.34 ms | 1.000x |
| Original OpenMP (8 threads) | 1567.07 ms | 2.149x |
| Optimized OpenMP (8 threads) | 1400.75 ms | 2.405x |
| MPI (8 processes) | 1734.18 ms | 1.942x |
| Hybrid (2 MPI x 4 threads) | 1900.55 ms | 1.772x |

All configurations reached the target at shortest distance 11. Hybrid demonstrates MPI/OpenMP integration but was not fastest on this VM.

The controlled 15M benchmark used seven measured rounds per configuration. Its raw CSV contains 35 measurements. The CSV records BFS execution time; saved execution logs contain whole-program wall-clock measurements.

The 1M benchmark runner is `scripts/benchmark_phase4.py`. It requires the Phase 3 serial, OpenMP, optimized OpenMP, MPI binaries, the Phase 4 hybrid binary, and `data/graph_1m.csv`. Run it with `python3 scripts/benchmark_phase4.py`.

Evidence: `results/phase4_15m_fiveway_controlled_raw.csv`, `results/phase4_15m_fiveway_controlled_summary.csv`, `results/phase4_final_15m/`, and `results/phase4_critical_analysis_15m_distance_aware.txt`.
