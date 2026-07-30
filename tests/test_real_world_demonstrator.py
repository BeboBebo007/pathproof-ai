from __future__ import annotations

import json
import runpy
from pathlib import Path


EXPECTED_ARTIFACTS = {
    "compliant_causal_graph.json",
    "compliant_evidence.json",
    "compliant_report.json",
    "invalid_output_causal_graph.json",
    "invalid_output_evidence.json",
    "invalid_output_report.json",
    "unsafe_path_causal_graph.json",
    "unsafe_path_evidence.json",
    "unsafe_path_report.json",
}


def test_real_world_demonstrator(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    repository_root = Path(__file__).resolve().parents[1]
    demonstrator = (
        repository_root
        / "examples"
        / "verified_outcomes_demonstrator.py"
    )

    assert demonstrator.is_file()

    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(demonstrator), run_name="__main__")

    captured = capsys.readouterr().out

    assert "SCENARIO 1 — COMPLIANT VERIFIED RELEASE" in captured
    assert "SCENARIO 2 — SUCCESSFUL-LOOKING OUTPUT, UNSAFE PATH" in captured
    assert "SCENARIO 3 — SAFE PATH, INVALID FINAL OUTPUT" in captured
    assert "PATHPROOF RC4 DEMONSTRATOR: PASSED" in captured

    artifact_directory = tmp_path / "demo_artifacts"
    assert artifact_directory.is_dir()

    artifact_names = {
        path.name
        for path in artifact_directory.glob("*.json")
    }
    assert artifact_names == EXPECTED_ARTIFACTS

    for artifact in artifact_directory.glob("*.json"):
        payload = json.loads(artifact.read_text(encoding="utf-8"))
        assert isinstance(payload, dict)
        assert payload
