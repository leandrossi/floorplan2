from __future__ import annotations

from pathlib import Path

from app.catalog.floorplan_templates.generate_procedural_templates import enumerate_supported_profiles
from app.catalog.floorplan_templates.generate_tiered_catalog import generate_tiered_catalog
from app.catalog.floorplan_templates.layout_catalog_builder import is_tier1_profile, select_top_variants, tier1_profiles


def test_tier1_profile_count() -> None:
    assert len(tier1_profiles()) == 176


def test_generate_tiered_catalog_smoke(tmp_path: Path) -> None:
    sample_counts = tier1_profiles()[0]
    profile_index = enumerate_supported_profiles().index(sample_counts)

    from app.catalog.floorplan_templates.layout_catalog_builder import collect_candidates_for_profile, write_template_artifacts

    review_tmp = tmp_path / "review"
    review_tmp.mkdir()
    candidates = collect_candidates_for_profile(
        sample_counts,
        profile_index,
        review_tmp=review_tmp,
        skip_review_planner=True,
        approaches=("module", "graph_first"),
        max_per_approach=16,
    )
    selected = select_top_variants(candidates, count=5, require_visual_pass=True)
    assert len(selected) == 5

    report = generate_tiered_catalog(
        tmp_path,
        tier1_only=True,
        skip_review_planner=True,
        variants_per_profile=5,
    )
    assert report["templates_valid"] > 0
    assert (tmp_path / "catalog.json").is_file()
    assert (tmp_path / "generation_report.json").is_file()
    catalog = (tmp_path / "catalog.json").read_text(encoding="utf-8")
    assert "realistic-v1" in catalog
    assert "box_legacy" not in catalog


def test_is_tier1_profile_rules() -> None:
    assert is_tier1_profile(
        {
            "dormitorios": 2,
            "banos": 1,
            "cocina": 1,
            "living_comedor": 1,
            "lavadero": 0,
            "cochera": 0,
            "oficina_escritorio": 0,
            "otros": 0,
        }
    )
    assert not is_tier1_profile(
        {
            "dormitorios": 4,
            "banos": 1,
            "cocina": 1,
            "living_comedor": 1,
            "lavadero": 0,
            "cochera": 0,
            "oficina_escritorio": 0,
            "otros": 0,
        }
    )
