# Phase 1 — Sequential BFS: Build and Run Guide

## Requirements

- Linux (tested on Kali Linux)
- C++17 compiler (g++)
- Python 3
- Git

No additional Python packages are required for Phase 1.

## 1. Prepare the Project

Clone the repository and enter the project directory.
For development, use the develop branch.

```bash
git clone https://github.com/m-arsalaan/parallel-graph-attack-path-analysis.git
cd parallel-graph-attack-path-analysis
git switch develop
mkdir -p build data results
```

Note: This is a private repository, so GitHub authentication
and repository access are required.

## 2. Compile Sequential BFS

```bash
g++ -std=c++17 -O2 -Wall -Wextra \
src/serial_bfs.cpp -o build/serial_bfs
```

## 3. Run the Small Correctness Example

```bash
./build/serial_bfs tests/fixtures/small_attack_graph.csv 0 5
```

Expected:
- Total nodes: 6
- Total edges: 7
- Reachable nodes: 6
- Shortest distance: 3
- Shortest path: 0 -> 1 -> 3 -> 5

## 4. Generate Benchmark Datasets

```bash
python3 scripts/generate_graph.py \
  --nodes 10000 --edges 50000 \
  --output data/graph_10k.csv

python3 scripts/generate_graph.py \
  --nodes 100000 --edges 500000 \
  --output data/graph_100k.csv

python3 scripts/generate_graph.py \
  --nodes 500000 --edges 2000000 \
  --output data/graph_500k.csv
```

The generator uses a fixed random seed by default, making
the generated graph datasets reproducible.

## 5. Run Sequential BFS

```bash
./build/serial_bfs data/graph_10k.csv 0 9999
./build/serial_bfs data/graph_100k.csv 0 99999
./build/serial_bfs data/graph_500k.csv 0 499999
```

## 6. Run Automated Correctness Tests

```bash
python3 tests/test_serial_bfs.py
```

All four tests should pass.

## 7. Run Performance Benchmarks

```bash
python3 scripts/benchmark_serial.py
```

The benchmark performs one warm-up and 10 measured runs
for each graph size.

Results are saved to:

results/serial_benchmark.csv

## 8. Measurement Methodology

The C++ timer measures BFS traversal only, excluding CSV
loading and adjacency-list construction.

For each dataset, the benchmark records:
- Mean execution time
- Median execution time
- Minimum execution time
- Maximum execution time

Results may vary between machines and between runs.

## 9. Current Implementation Scope

Phase 1 supports:
- Directed graph loading from CSV
- Reachability analysis
- Shortest-hop distance calculation
- Reconstruction of one shortest path
- Sequential BFS performance measurement

OpenMP, MPI, multiple shortest-path tracking, and other
advanced analysis features are planned for later phases.
