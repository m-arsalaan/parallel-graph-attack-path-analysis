# Refined Parallelization and Mapping Plan

## 1. Sequential Baseline

The current C++ implementation uses BFS to explore a directed
attack graph with one CPU thread. It calculates reachable nodes,
shortest-hop distances, and one shortest path.

The sequential implementation will serve as the correctness
and performance baseline for the parallel versions.

## 2. OpenMP Parallelization

BFS will be implemented using level-by-level frontier processing.

- Nodes within the current frontier will be divided among threads.
- Each thread will explore the outgoing edges of its assigned nodes.
- Atomic discovery operations will prevent multiple threads from
  incorrectly updating the same node.
- Threads will synchronize before processing the next BFS level.

The main challenges will be synchronization overhead, load
imbalance, and contention when multiple threads discover the
same node.

## 3. Optimized OpenMP Implementation

The optimized version will investigate:

- Compressed Sparse Row (CSR) graph storage
- Thread-local buffers for newly discovered nodes
- Atomic operations for safe node discovery
- Improved workload distribution among threads

Performance will be compared with both sequential BFS and the
basic OpenMP implementation.

## 4. MPI Parallelization

MPI will provide a distributed-memory implementation.

- Graph nodes will be partitioned among MPI processes.
- Each process will manage its assigned nodes and outgoing edges.
- Cross-partition discoveries will be exchanged through messages.
- Processes will synchronize between BFS levels.
- A global termination check will determine when BFS is complete.

Initial MPI experiments will use multiple processes on one
Kali Linux virtual machine.

## 5. Experimental Mapping

Hardware: Intel Core i5-1135G7, 4 physical cores,
8 logical threads, with 8 vCPUs exposed to Kali Linux.

Planned OpenMP threads: 1, 2, 4, and 8.
Planned MPI processes: 1, 2, 4, and 8.

Graphs will contain approximately 10,000 to 500,000 nodes,
with larger stress tests performed if resources allow.

## 6. Correctness and Performance Evaluation

All implementations will use equivalent graph inputs.

Correctness will be checked against the sequential baseline
using reachable-node counts and shortest-hop distances.

Performance metrics will include:

- Execution time
- Speedup
- Parallel efficiency
- Strong scaling
- Weak scaling, where practical

Multiple runs will be conducted to reduce timing variation.
The main comparison will focus on graph traversal time, with
preprocessing and communication costs reported separately
where relevant.
