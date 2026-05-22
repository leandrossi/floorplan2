from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
PLANNER_PKG = ROOT / "packages" / "planner"
VENDOR = ROOT / "vendor" / "acala_engine" / "src"

for path in (str(SRC), str(PLANNER_PKG), str(VENDOR)):
    if path not in sys.path:
        sys.path.insert(0, path)


@pytest.fixture
def review_bundle_path() -> Path:
    candidates = sorted((ROOT / "workspaces").glob("session_*/review/review_bundle.json"))
    if not candidates:
        pytest.skip("No local review bundle fixture under workspaces/")
    return candidates[-1]
