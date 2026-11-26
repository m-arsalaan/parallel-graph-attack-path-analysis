import argparse
import csv
import random

parser = argparse.ArgumentParser()
parser.add_argument("--nodes", type=int, required=True)
parser.add_argument("--edges", type=int, required=True)
parser.add_argument("--output", required=True)
parser.add_argument("--seed", type=int, default=42)
args = parser.parse_args()

n = args.nodes
m = args.edges

if n < 2 or m < n - 1 or m > n * (n - 1):
    parser.error("Invalid graph size or edge count.")

rng = random.Random(args.seed)
seen = set()

with open(args.output, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["source", "target"])

    # Connect nodes so all are reachable from node 0
    for u in range(n - 1):
        v = u + 1
        writer.writerow([u, v])
        seen.add((u, v))

    # Add extra directed connections
    while len(seen) < m:
        u = rng.randrange(n)
        v = rng.randrange(n)

        if u == v or (u, v) in seen:
            continue

        seen.add((u, v))
        writer.writerow([u, v])

print(f"Generated {n:,} nodes and {m:,} edges")
print(f"Saved to: {args.output}")
