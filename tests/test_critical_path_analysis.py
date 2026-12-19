import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "build" / "critical_path_analysis"


def run_analysis(csv_text, source, target):
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".csv", delete=False
    ) as f:
        f.write(csv_text)
        graph = Path(f.name)

    try:
        result = subprocess.run(
            [str(BINARY), str(graph), str(source), str(target)],
            capture_output=True, text=True, timeout=30
        )
    finally:
        graph.unlink(missing_ok=True)

    assert result.returncode == 0, result.stderr
    return result.stdout


def test_alternative_routes():
    output = run_analysis(
        "source,target\n"
        "0,1\n0,2\n1,3\n1,4\n2,3\n3,5\n4,5\n",
        0, 5
    )
    assert "Shortest distance: 3" in output
    assert "Target-critical nodes: 0" in output
    assert "Target-critical edges: 0" in output


def test_critical_chain():
    output = run_analysis(
        "source,target\n0,1\n1,2\n2,3\n3,4\n",
        0, 4
    )
    assert "Target-critical nodes: 3" in output
    assert "Target-critical edges: 4" in output
    for node in (1, 2, 3):
        assert f"Node {node}: TARGET-CRITICAL" in output


def test_unreachable_target():
    output = run_analysis(
        "source,target\n0,1\n2,3\n",
        0, 3
    )
    assert "Target is unreachable" in output
    assert "CRITICAL-NODE ANALYSIS" not in output


def test_path_disrupting_alternative_route():
    output = run_analysis(
        "source,target\n"
        "0,1\n"
        "0,2\n"
        "1,5\n"
        "2,3\n"
        "3,4\n"
        "4,5\n",
        0, 5
    )

    assert "Shortest distance: 2" in output

    assert "Node 1: PATH-DISRUPTING" in output
    assert "Edge 0 -> 1: PATH-DISRUPTING" in output
    assert "Edge 1 -> 5: PATH-DISRUPTING" in output

    assert "shortest distance=4" in output
    assert "Target-critical nodes: 0" in output
    assert "Path-disrupting nodes: 1" in output
    assert "Target-critical edges: 0" in output
    assert "Path-disrupting edges: 2" in output


def test_path_disrupting_alternative_route():
    output = run_analysis(
        "source,target\n"
        "0,1\n"
        "0,2\n"
        "1,5\n"
        "2,3\n"
        "3,4\n"
        "4,5\n",
        0, 5
    )

    assert "Shortest distance: 2" in output

    assert "Node 1: PATH-DISRUPTING" in output
    assert "Edge 0 -> 1: PATH-DISRUPTING" in output
    assert "Edge 1 -> 5: PATH-DISRUPTING" in output

    assert "shortest distance=4" in output
    assert "Target-critical nodes: 0" in output
    assert "Path-disrupting nodes: 1" in output
    assert "Target-critical edges: 0" in output
    assert "Path-disrupting edges: 2" in output
