# Parallel Graph and Attack-Path Analysis

A graph-based cybersecurity analysis project designed to identify potential attack paths in simulated networks and evaluate sequential and parallel graph-processing techniques.

## Overview

The project uses Breadth-First Search (BFS) to analyze network reachability, shortest attack paths, and critical nodes and connections. It explores parallel computing approaches to improve processing performance on large attack graphs.

## Planned Features

- Sequential and parallel BFS implementations
- Shared-memory processing using OpenMP
- Distributed-memory processing using MPI
- Shortest-path and critical-node/edge analysis
- Synthetic attack-graph generation and visualization
- Performance benchmarking and scalability analysis

## Tech Stack

- **C++17** — Graph processing and core algorithms
- **OpenMP** — Shared-memory parallelism
- **MPI** — Distributed-memory parallelism
- **Python** — Dataset generation, visualization, and analysis

## Development Strategy

- `main` — Stable versions
- `develop` — Active development
- `feature/*` — Individual features
- Version tags — Milestone and stable releases

## Status

Under active development.

## Getting Started

The sequential BFS baseline is implemented and tested.

For installation, compilation, dataset generation, correctness
testing, and benchmarking instructions, see:

[Build and Run Guide](docs/phase1_run_guide.md)

## Implementation Progress

- [x] Sequential BFS and shortest-path reconstruction
- [x] Synthetic graph dataset generator
- [x] Automated correctness tests
- [x] Sequential performance benchmarks
- [ ] OpenMP parallel BFS
- [ ] Optimized OpenMP BFS
- [ ] MPI distributed BFS
- [ ] Advanced attack-path analysis and visualization
