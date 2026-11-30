import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATASETS = [
    ("tests/fixtures/small_attack_graph.csv",
     [(0, 5), (5, 0), (2, 5), (0, 0)]),
    ("data/graph_10k.csv",
     [(0, 9999), (9999, 0), (0, 0)]),
    ("data/graph_100k.csv",
     [(0, 99999), (99999, 0), (0, 0)]),
    ("data/graph_500k.csv",
     [(0, 499999), (499999, 0), (0, 0)]),
    ("data/graph_1m.csv",
     [(0, 999999), (999999, 0), (0, 0)]),
]

def run(command):
    result = subprocess.run(
        command, cwd=ROOT,
        capture_output=True, text=True,
        timeout=120
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(command)}\n"
            f"{result.stderr}"
        )
    return result.stdout

def parse(output, source, target):
    def number(label):
        match = re.search(
            rf"{re.escape(label)}:\s*(\d+)", output
        )
        return int(match.group(1)) if match else None

    reachable = number("Reachable nodes")
    distance = number("Shortest distance")
    unreachable = "Target is unreachable." in output

    if reachable is None or (distance is None) == (not unreachable):
        raise AssertionError(f"Invalid BFS output:\n{output}")

    if not unreachable:
        match = re.search(
            r"Shortest path:\s*([0-9 ->]+)", output
        )
        if not match:
            raise AssertionError("Missing shortest path")

        path = [
            int(x.strip())
            for x in match.group(1).split("->")
        ]

        if (path[0] != source or
            path[-1] != target or
            len(path) - 1 != distance):
            raise AssertionError(
                f"Invalid path: {path}"
            )

    return reachable, distance, unreachable

checks = 0

for filename, cases in DATASETS:
    if not (ROOT / filename).is_file():
        raise FileNotFoundError(filename)

    print(f"\nDataset: {filename}", flush=True)

    for source, target in cases:
        expected = parse(
            run([
                "./build/serial_bfs",
                filename, str(source), str(target)
            ]),
            source, target
        )

        for processes in (1, 2, 4, 8):
            for repeat in range(3):
                output = run([
                    "mpirun", "-np", str(processes),
                    "./build/mpi_bfs",
                    filename, str(source), str(target)
                ])

                actual = parse(output, source, target)

                if actual != expected:
                    raise AssertionError(
                        f"Mismatch: {filename}, "
                        f"{source}->{target}, "
                        f"processes={processes}, "
                        f"repeat={repeat + 1}\n"
                        f"Expected: {expected}\n"
                        f"Actual: {actual}"
                    )

                checks += 1

    print("PASS: All tested process counts and cases",
          flush=True)

print(f"\nSUCCESS: {checks} MPI correctness checks passed.")
