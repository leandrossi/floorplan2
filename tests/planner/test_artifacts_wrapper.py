import json
from pathlib import Path

from planner.artifacts import ArtifactPlanner


def test_artifact_wrapper_json_round_trip(tmp_path: Path) -> None:
    artifacts = ArtifactPlanner()
    target = tmp_path / "nested" / "payload.json"
    payload = {"version": 1, "items": [1, 2]}

    written = artifacts.write_json(str(target), payload)
    assert written == str(target)
    assert json.loads(target.read_text(encoding="utf-8")) == payload

    copied = artifacts.copy_if_exists(str(target), str(tmp_path / "copy.json"))
    assert copied is not None
    assert Path(copied).is_file()
