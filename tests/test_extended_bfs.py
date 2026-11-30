import csv
import os
import re
import subprocess
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRAPH = "tests/fixtures/small_attack_graph.csv"

with (ROOT / GRAPH).open() as f:
    edges = [
        (int(r["source"]), int(r["target"]))
        for r in csv.DictReader(f)
    ]

n = max(max(u, v) for u, v in edges) + 1
adj = [[] for _ in range(n)]
edge_set = set(edges)

for u, v in edges:
    adj[u].append(v)

def reference_bfs(source):
    distances = [-1] * n
    distances[source] = 0
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v in adj[u]:
            if distances[v] == -1:
                distances[v] = distances[u] + 1
                queue.append(v)

    return distances

def run(command, source, target, threads=None):
    env = os.environ.copy()
    if threads is not None:
        env["OMP_NUM_THREADS"] = str(threads)

    result = subprocess.run(
        command + [GRAPH, str(source), str(target)],
        cwd=ROOT, env=env,
        capture_output=True, text=True, timeout=45
    )

    if result.returncode != 0:
        raise AssertionError(
            f"Command failed: {command}\n{result.stderr}"
        )

    output = result.stdout

    def get_number(label):
        match = re.search(
            rf"^{re.escape(label)}:\s*(\d+)",
            output, re.MULTILINE
        )
        return int(match.group(1)) if match else None

    distances = reference_bfs(source)
    expected = distances[target]
    reachable = sum(d >= 0 for d in distances)

    assert get_number("Total nodes") == n
    assert get_number("Total edges") == len(edges)
    assert get_number("Reachable nodes") == reachable

    if expected == -1:
        assert "Target is unreachable." in output
        assert get_number("Shortest distance") is None
    else:
        assert get_number("Shortest distance") == expected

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
        assert len(path) - 1 == expected
        assert all(
            (u, v) in edge_set
            for u, v in zip(path, path[1:])
        )

checks = 0

for source in range(n):
    for target in range(n):
        run(["./build/serial_bfs"], source, target)
        checks += 1

        for threads in (1, 2, 4, 8):
            for binary in (
                "./build/parallel_bfs",
                "./build/optimized_openmp_bfs"
            ):
                run([binary], source, target, threads)
                checks += 1

            run(
                ["mpirun", "-np", str(threads),
                 "./build/mpi_bfs"],
                source, target
            )
            checks += 1

    print(f"PASS: All targets from source {source}", flush=True)

print(f"\nSUCCESS: {checks} extended BFS checks passed.")
