from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


CanvasPreset = Literal["small", "medium", "large"]


class DrawnFloorplanCreateRequest(BaseModel):
    canvas_preset: CanvasPreset = "medium"


class DrawnFloorplanGridRequest(BaseModel):
    struct: list[list[int]] = Field(min_length=1)


class DrawnFloorplanGridResponse(BaseModel):
    cell_size_m: float
    grid_shape: list[int]
    estimated_width_m: float
    estimated_height_m: float
    review_bundle_artifact_id: UUID | None = None
    review_bundle_url: str | None = None
