import csv
import os
import random
import re
import subprocess
import tempfile
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINARY = "./build/hybrid_bfs"

# Each graph has a source and target.
GRAPHS = {}

GRAPHS["chain"] = (
    [(i, i + 1) for i in range(11)],
    0, 11
)

GRAPHS["multiple_paths"] = (
    [
        (0, 1), (0, 2),
        (1, 3), (2, 3),
        (1, 4), (2, 4),
        (3, 5), (4, 5),
        (5, 6), (6, 7)
    ],
    0, 7
)

GRAPHS["duplicates"] = (
    [
        (0, 1), (0, 1), (0, 1),
        (1, 2), (1, 2),
        (2, 3), (3, 4),
        (4, 5), (5, 5)
    ],
    0, 5
)

GRAPHS["disconnected"] = (
    [
        (0, 1), (1, 2), (2, 3),
        (4, 5), (5, 6), (6, 7)
    ],
    0, 7
)

GRAPHS["branching"] = (
    [
        (0, 1), (0, 2), (0, 3),
        (1, 4), (2, 4), (3, 5),
        (4, 6), (5, 6), (6, 7),
        (7, 8), (2, 9), (9, 10)
    ],
    0, 10
)

rng = random.Random(2026)
random_edges = [(i, i + 1) for i in range(31)]

for u in range(32):
    for _ in range(3):
        v = rng.randrange(32)
        if u != v:
            random_edges.append((u, v))

GRAPHS["random"] = (random_edges, 0, 31)

CONFIGURATIONS = [
    (1, 2),
    (2, 2),
    (4, 2),
    (2, 4),
]


def reference_bfs(edges, source, target):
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

    return (
        n,
        len(edges),
        sum(d >= 0 for d in distance),
        distance[target],
    )


def parse_number(output, label):
    match = re.search(
        rf"^{re.escape(label)}:\s*(-?\d+)",
        output,
        re.MULTILINE,
    )

    if not match:
        return None

    return int(match.group(1))


def run_hybrid(graph_file, source, target, processes, threads):
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(threads)
    env["OMP_DYNAMIC"] = "FALSE"
    env["OMP_PLACES"] = "cores"
    env["OMP_PROC_BIND"] = "close"

    command = [
        "mpirun",
        "--map-by", "slot",
        "--bind-to", "none",
        "-np", str(processes),
        BINARY,
        str(graph_file),
        str(source),
        str(target),
    ]

    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )

    if result.returncode != 0:
        raise AssertionError(
            f"Hybrid execution failed.\n"
            f"Configuration: {processes} MPI x {threads} threads\n"
            f"Command: {' '.join(command)}\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )

    return result.stdout


def validate(output, edges, source, target):
    n, edge_count, reachable, expected_distance = reference_bfs(
        edges, source, target
    )

    assert parse_number(output, "Total nodes") == n
    assert parse_number(output, "Total edges") == edge_count
    assert parse_number(output, "Reachable nodes") == reachable

    actual_distance = parse_number(output, "Shortest distance")

    if expected_distance == -1:
        assert actual_distance == -1, output
        assert "Shortest path: Not reachable" in output
        return

    assert actual_distance == expected_distance, output

    match = re.search(
        r"^Shortest path:\s*(.+)$",
        output,
        re.MULTILINE,
    )

    assert match, f"Missing shortest path:\n{output}"

    path = [
        int(value.strip())
        for value in match.group(1).split("->")
    ]

    assert path[0] == source
    assert path[-1] == target
    assert len(path) - 1 == expected_distance

    edge_set = set(edges)

    assert all(
        (u, v) in edge_set
        for u, v in zip(path, path[1:])
    )


def main():
    if not (ROOT / BINARY).is_file():
        raise FileNotFoundError(ROOT / BINARY)

    checks = 0

    print("=" * 72)
    print("HYBRID MPI + OPENMP CORRECTNESS TEST")
    print("=" * 72)
    print(f"Graph types: {len(GRAPHS)}")
    print(f"Configurations: {len(CONFIGURATIONS)}")
    print(f"Expected checks: {len(GRAPHS) * len(CONFIGURATIONS)}")
    print("=" * 72)

    with tempfile.TemporaryDirectory() as directory:
        for name, (edges, source, target) in GRAPHS.items():
            graph_file = Path(directory) / f"{name}.csv"

            with graph_file.open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(["source", "target"])
                writer.writerows(edges)

            for processes, threads in CONFIGURATIONS:
                output = run_hybrid(
                    graph_file,
                    source,
                    target,
                    processes,
                    threads,
                )

                validate(output, edges, source, target)
                checks += 1

                print(
                    f"PASS: {name:<16} "
                    f"{processes} MPI x {threads} threads",
                    flush=True,
                )

    expected = len(GRAPHS) * len(CONFIGURATIONS)

    assert checks == expected

    print("\n" + "=" * 72)
    print(f"SUCCESS: {checks}/{expected} HYBRID TESTS PASSED")
    print("=" * 72)


if __name__ == "__main__":
    main()
