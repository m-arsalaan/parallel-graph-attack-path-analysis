import os
import re
import subprocess

SERIAL = "./build/serial_bfs"
PARALLEL = "./build/optimized_openmp_bfs"

datasets = [
    ("tests/fixtures/small_attack_graph.csv",
     [(0, 5), (5, 0), (2, 5), (0, 0)]),
    ("data/graph_10k.csv",
     [(0, 9999), (5000, 9999), (9999, 0)]),
    ("data/graph_100k.csv",
     [(0, 99999), (50000, 99999), (99999, 0)]),
    ("data/graph_500k.csv",
     [(0, 499999), (250000, 499999), (499999, 0)]),
    ("data/graph_1m.csv",
     [(0, 999999), (500000, 999999), (999999, 0)]),
]

def run(program, filename, source, target, threads=None):
    env = os.environ.copy()
    if threads is not None:
        env["OMP_NUM_THREADS"] = str(threads)

    result = subprocess.run(
        [program, filename, str(source), str(target)],
        capture_output=True,
        text=True,
        check=True,
        env=env
    )

    output = result.stdout

    def extract(pattern):
        match = re.search(pattern, output)
        return int(match.group(1)) if match else None

    return (
        extract(r"Reachable nodes:\s*(\d+)"),
        extract(r"Shortest distance:\s*(\d+)"),
        "Target is unreachable." in output
    )

passed = 0

for filename, cases in datasets:
    print(f"\nDataset: {filename}", flush=True)

    for source, target in cases:
        expected = run(SERIAL, filename, source, target)

        for threads in [1, 2, 4, 8]:
            for repeat in range(3):
                actual = run(
                    PARALLEL, filename, source, target, threads
                )

                assert actual == expected, (
                    f"FAIL: {filename}, {source}->{target}, "
                    f"threads={threads}, repeat={repeat+1}, "
                    f"expected={expected}, actual={actual}"
                )
                passed += 1

    print("PASS: All tested source/target pairs and thread counts",
          flush=True)

print(f"\nSUCCESS: {passed} parallel correctness checks passed.")
