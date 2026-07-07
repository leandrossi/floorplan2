from __future__ import annotations

from app.db.models.floorplan_template import FloorplanTemplate
from app.services.floorplan_template_matcher import (
    filter_exact_templates,
    rank_templates,
    weighted_distance,
)


def _template(template_id: str, counts: dict[str, int]) -> FloorplanTemplate:
    row = FloorplanTemplate(template_id=template_id, version=1)
    row.label = template_id
    row.environment_counts_json = counts
    return row


_ONE_BED = {
    "dormitorios": 1,
    "banos": 1,
    "cocina": 1,
    "living_comedor": 1,
    "lavadero": 0,
    "cochera": 0,
    "oficina_escritorio": 0,
    "otros": 0,
}

_TWO_BED = {
    "dormitorios": 2,
    "banos": 1,
    "cocina": 1,
    "living_comedor": 1,
    "lavadero": 0,
    "cochera": 0,
    "oficina_escritorio": 0,
    "otros": 0,
}

_STUDIO = {
    "dormitorios": 0,
    "banos": 1,
    "cocina": 1,
    "living_comedor": 1,
    "lavadero": 0,
    "cochera": 0,
    "oficina_escritorio": 0,
    "otros": 0,
}


def test_filter_exact_templates_excludes_partials() -> None:
    templates = [
        _template("exact-2bed", _TWO_BED),
        _template("partial-3bed", {**_TWO_BED, "dormitorios": 3}),
        _template("partial-1bed", _ONE_BED),
    ]
    results = filter_exact_templates(templates, _TWO_BED)
    assert [row[0].template_id for row in results] == ["exact-2bed"]
    assert all(row[1] == 0 for row in results)
    assert all(row[3] == "exact" for row in results)


def test_weighted_distance_bedroom_weighs_more() -> None:
    requested = _TWO_BED
    bedroom_mismatch = weighted_distance(requested, {**_TWO_BED, "dormitorios": 3})
    lavadero_mismatch = weighted_distance(requested, {**_TWO_BED, "lavadero": 1})
    assert bedroom_mismatch > lavadero_mismatch


def test_zero_means_environment_absent() -> None:
    templates = [
        _template("with-garage", {**_TWO_BED, "cochera": 1}),
        _template("no-garage", _TWO_BED),
    ]
    results = filter_exact_templates(templates, _TWO_BED)
    assert [row[0].template_id for row in results] == ["no-garage"]


def test_filter_exact_templates_includes_otros_in_exact_match() -> None:
    templates = [
        _template("without-otros", _TWO_BED),
        _template("with-otros", {**_TWO_BED, "otros": 1}),
    ]
    results = filter_exact_templates(templates, {**_TWO_BED, "otros": 1})
    assert [row[0].template_id for row in results] == ["with-otros"]


def test_filter_exact_templates_excludes_candidate_with_extra_otros() -> None:
    templates = [
        _template("with-otros", {**_TWO_BED, "otros": 1}),
        _template("without-otros", _TWO_BED),
    ]
    results = filter_exact_templates(templates, _TWO_BED)
    assert [row[0].template_id for row in results] == ["without-otros"]


def test_filter_exact_templates_defaults_missing_otros_to_zero() -> None:
    legacy_counts = {key: value for key, value in _TWO_BED.items() if key != "otros"}
    templates = [_template("legacy", legacy_counts)]
    results = filter_exact_templates(templates, _TWO_BED)
    assert [row[0].template_id for row in results] == ["legacy"]


def test_filter_exact_templates_sorts_by_template_id() -> None:
    templates = [
        _template("z-last", _ONE_BED),
        _template("a-first", _ONE_BED),
        _template("m-middle", _ONE_BED),
    ]
    results = filter_exact_templates(templates, _ONE_BED)
    assert [row[0].template_id for row in results] == ["a-first", "m-middle", "z-last"]


def test_rank_templates_still_returns_partials() -> None:
    templates = [
        _template("partial-3bed", {**_TWO_BED, "dormitorios": 3}),
        _template("exact-2bed", _TWO_BED),
    ]
    results = rank_templates(templates, _TWO_BED, limit=10)
    assert len(results) == 2
    assert results[0][0].template_id == "exact-2bed"
    assert results[1][1] > 0


def test_rank_templates_weights_otros_low_but_nonzero() -> None:
    otros_mismatch = weighted_distance(_TWO_BED, {**_TWO_BED, "otros": 1})
    assert otros_mismatch == 1


def test_filter_exact_templates_respects_limit() -> None:
    templates = [_template(f"bed-{index:02d}", _ONE_BED) for index in range(15)]
    results = filter_exact_templates(templates, _ONE_BED, limit=10)
    assert len(results) == 10
    assert all(row[1] == 0 for row in results)


def test_studio_excluded_from_one_bedroom_search() -> None:
    templates = [
        _template("res-1bed-1bath-001", _ONE_BED),
        _template("res-1bed-1bath-studio-001", _STUDIO),
    ]
    results = filter_exact_templates(templates, _ONE_BED)
    assert [row[0].template_id for row in results] == ["res-1bed-1bath-001"]


def test_studio_included_for_zero_bedroom_search() -> None:
    templates = [
        _template("res-1bed-1bath-001", _ONE_BED),
        _template("res-1bed-1bath-studio-001", _STUDIO),
    ]
    results = filter_exact_templates(templates, _STUDIO)
    assert [row[0].template_id for row in results] == ["res-1bed-1bath-studio-001"]
