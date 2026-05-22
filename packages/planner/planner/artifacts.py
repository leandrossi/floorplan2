from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from infrastructure.artifact_store import ArtifactStore
from planner.errors import PlannerArtifactError


class ArtifactPlanner:
    def __init__(self, store: ArtifactStore | None = None) -> None:
        self._store = store or ArtifactStore()

    def read_json(self, path: str) -> Any:
        try:
            return self._store.read_json(Path(path))
        except (OSError, ValueError) as exc:
            raise PlannerArtifactError(str(exc)) from exc

    def write_json(self, path: str, payload: Any) -> str:
        try:
            written = self._store.write_json(Path(path), payload)
            return str(written)
        except OSError as exc:
            raise PlannerArtifactError(str(exc)) from exc

    def copy_if_exists(self, src: str, dest: str) -> str | None:
        copied = self._store.copy_if_exists(Path(src), Path(dest))
        return str(copied) if copied else None

    def write_rgb_image(self, path: str, rgb: np.ndarray) -> str:
        try:
            written = self._store.write_rgb_image(Path(path), rgb)
            return str(written)
        except OSError as exc:
            raise PlannerArtifactError(str(exc)) from exc
