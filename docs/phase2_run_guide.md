# Phase 2: OpenMP Parallel BFS

## Overview
This phase implements level-synchronous parallel BFS using OpenMP.
The original sequential BFS remains unchanged for comparison.

## Build
mkdir -p build

g++ -std=c++17 -O2 -Wall -Wextra \
src/serial_bfs.cpp -o build/serial_bfs

g++ -std=c++17 -O2 -Wall -Wextra -fopenmp \
src/parallel_bfs.cpp -o build/parallel_bfs

## Run
Sequential:
./build/serial_bfs tests/fixtures/small_attack_graph.csv 0 5

Parallel (4 threads):
OMP_NUM_THREADS=4 ./build/parallel_bfs \
tests/fixtures/small_attack_graph.csv 0 5

## Correctness Testing
python3 tests/test_parallel_bfs.py

192 parallel checks passed across five datasets (including the test fixture),
four thread counts, and selected source/target pairs.

## Performance Evaluation
Datasets:
- 10,000 nodes / 50,000 edges
- 100,000 nodes / 500,000 edges
- 500,000 nodes / 2,000,000 edges
- 1,000,000 nodes / 5,000,000 edges

The generated CSV datasets belong in data/.
See docs/phase1_run_guide.md for dataset preparation.

Run benchmarks:
python3 scripts/benchmark_parallel.py

Generate graphs:
python3 scripts/plot_parallel.py

The plotting script requires matplotlib.

## Methodology
- OpenMP thread counts: 1, 2, 4, 8
- One warm-up and ten measured runs per configuration
- BFS traversal time only; graph loading is excluded
- Speedup = Sequential mean time / Parallel mean time
- Efficiency = Speedup / Thread count * 100

## Results
The best measured mean speedup in the fan-on benchmark was
2.27x with eight OpenMP threads on the 1M-node graph.
Parallel efficiency was 28.3%.

Results are saved in:
- results/parallel_benchmark.csv
- results/phase2_speedup.png
- results/phase2_efficiency.png

Parallel BFS may return a different equally short path
because node discovery order can vary between threads.

## Phase 2 Experiment Environment

- Host CPU: Intel Core i5-1135G7 (4 cores / 8 threads)
- Operating system: Kali Linux in VMware
- VM memory: 8 GB
- VM processors: 8 vCPUs
- External laptop cooling fan: ON during final benchmark
- All four graph sizes were benchmarked under this VM configuration.
- Cooling was not independently verified as the cause of performance changes.

## Reproduce the 1M-Node Dataset

```bash
python3 scripts/generate_graph.py \
    --nodes 1000000 \
    --edges 5000000 \
    --output data/graph_1m.csv \
    --seed 42
```

The generated dataset is excluded from Git because it can be reproduced.
