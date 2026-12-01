import csv
import os
import re
import subprocess
import tempfile
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

GRAPHS = {
    "chain": (
        [(i, i + 1) for i in range(11)],
        [(0, 11), (11, 0), (3, 9), (6, 6)]
    ),
    "branching": (
        [(0, 1), (0, 2), (1, 3), (2, 3),
         (3, 4), (3, 5), (4, 6), (5, 6), (6, 7)],
        [(0, 7), (1, 7), (2, 4), (7, 0)]
    ),
    "cycles": (
        [(i, (i + 1) % 8) for i in range(8)]
        + [(1, 5), (5, 2), (2, 7)],
        [(0, 7), (7, 6), (5, 5), (6, 3)]
    ),
    "disconnected": (
        [(0, 1), (1, 2), (2, 3),
         (4, 5), (5, 6), (6, 7), (8, 8)],
        [(0, 7), (4, 7), (8, 0), (3, 3)]
    ),
    "uneven_degree": (
        [(0, i) for i in range(1, 41)]
        + [(0, 1), (0, 1), (0, 0),
           (1, 2), (2, 3), (3, 3)],
        [(0, 40), (40, 0), (1, 3), (20, 20)]
    )
}

def expected_bfs(edges, source, target):
    n = max(max(u, v) for u, v in edges) + 1
    graph = [[] for _ in range(n)]

    for u, v in edges:
        graph[u].append(v)

    distance = [-1] * n
    distance[source] = 0
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v in graph[u]:
            if distance[v] == -1:
                distance[v] = distance[u] + 1
                queue.append(v)

    return n, sum(d >= 0 for d in distance), distance[target]


def check(command, file, source, target, edges, threads=None):
    env = os.environ.copy()
    if threads is not None:
        env["OMP_NUM_THREADS"] = str(threads)

    result = subprocess.run(
        command + [str(file), str(source), str(target)],
        cwd=ROOT, env=env,
        capture_output=True, text=True, timeout=60
    )

    if result.returncode != 0:
        raise AssertionError(
            f"Failed: {command}\n{result.stderr}"
        )

    output = result.stdout
    n, reachable, distance = expected_bfs(
        edges, source, target
    )

    def number(label):
        match = re.search(
            rf"^{re.escape(label)}:\s*(\d+)",
            output, re.MULTILINE
        )
        return int(match.group(1)) if match else None

    assert number("Total nodes") == n
    assert number("Total edges") == len(edges)
    assert number("Reachable nodes") == reachable

    if distance == -1:
        assert "Target is unreachable." in output
        assert number("Shortest distance") is None
    else:
        assert number("Shortest distance") == distance

        match = re.search(
            r"^Shortest path:\s*(.+)$",
            output, re.MULTILINE
        )
        assert match, f"Missing path:\n{output}"

        path = [
            int(x.strip())
            for x in match.group(1).split("->")
        ]

        assert path[0] == source
        assert path[-1] == target
        assert len(path) - 1 == distance

        edge_set = set(edges)
        assert all(
            (u, v) in edge_set
            for u, v in zip(path, path[1:])
        )


checks = 0

with tempfile.TemporaryDirectory() as directory:
    for name, (edges, cases) in GRAPHS.items():
        file = Path(directory) / f"{name}.csv"

        with file.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["source", "target"])
            writer.writerows(edges)

        for source, target in cases:
            check(
                ["./build/serial_bfs"],
                file, source, target, edges
            )
            checks += 1

            for workers in (1, 2, 4, 8):
                for binary in (
                    "./build/parallel_bfs",
                    "./build/optimized_openmp_bfs"
                ):
                    check(
                        [binary], file, source,
                        target, edges, workers
                    )
                    checks += 1

                check(
                    ["mpirun", "-np", str(workers),
                     "./build/mpi_bfs"],
                    file, source, target, edges
                )
                checks += 1

        print(f"PASS: {name}", flush=True)

print(f"\nSUCCESS: {checks} graph-topology checks passed.")
