import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = ROOT / "build" / "serial_bfs"
GRAPH = ROOT / "tests" / "fixtures" / "small_attack_graph.csv"

class TestSequentialBFS(unittest.TestCase):

    def run_bfs(self, source, target):
        result = subprocess.run(
            [str(PROGRAM), str(GRAPH),
             str(source), str(target)],
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout

    def test_normal_shortest_path(self):
        output = self.run_bfs(0, 5)
        self.assertIn("Reachable nodes: 6", output)
        self.assertIn("Shortest distance: 3", output)
        self.assertIn("Shortest path: 0 -> 1 -> 3 -> 5", output)

    def test_unreachable_target(self):
        output = self.run_bfs(5, 0)
        self.assertIn("Reachable nodes: 1", output)
        self.assertIn("Target is unreachable.", output)

    def test_different_source(self):
        output = self.run_bfs(2, 5)
        self.assertIn("Reachable nodes: 3", output)
        self.assertIn("Shortest distance: 2", output)
        self.assertIn("Shortest path: 2 -> 3 -> 5", output)

    def test_source_equals_target(self):
        output = self.run_bfs(0, 0)
        self.assertIn("Shortest distance: 0", output)
        self.assertIn("Shortest path: 0\n", output)

if __name__ == "__main__":
    unittest.main(verbosity=2)
