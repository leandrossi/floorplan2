from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class FloorEnvironmentCounts(BaseModel):
    dormitorios: int = Field(ge=0, le=4)
    banos: int = Field(ge=0, le=3)
    cocina: int = Field(default=1, ge=0, le=1)
    living_comedor: int = Field(default=1, ge=0, le=1)
    lavadero: int = Field(default=0, ge=0, le=1)
    cochera: int = Field(default=0, ge=0, le=1)
    oficina_escritorio: int = Field(default=0, ge=0, le=1)
    otros: int = Field(default=0, ge=0, le=3)


class GeneratedFloorplanSearchRequest(BaseModel):
    floor_profiles: list[FloorEnvironmentCounts] = Field(min_length=1, max_length=3)


class GeneratedFloorplanCandidateResponse(BaseModel):
    candidate_id: UUID
    rank: int
    sample_id: str
    preview_url: str
    preview_urls: list[str]
    sample_floor_count: int
    environment_counts: dict[str, int]
    environment_counts_by_floor: list[dict[str, int]]
    match_quality: Literal["exact", "very_close", "close"]
    match_explanation: str


class GeneratedFloorplanSearchResponse(BaseModel):
    search_id: UUID
    limit: int
    total_candidates_found: int
    variants_returned: int
    coverage_status: Literal["full", "partial", "similar", "none"]
    candidates: list[GeneratedFloorplanCandidateResponse]
