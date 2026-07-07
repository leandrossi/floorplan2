from __future__ import annotations

from typing import Any

from app.db.models.floorplan_template import ENVIRONMENT_COUNT_KEYS, FloorplanTemplate

EXACT_SEARCH_LIMIT = 5

MATCH_WEIGHTS: dict[str, int] = {
    "dormitorios": 3,
    "banos": 3,
    "cocina": 2,
    "living_comedor": 2,
    "lavadero": 1,
    "cochera": 1,
    "oficina_escritorio": 1,
    "otros": 1,
}


def _normalize_counts(raw: dict[str, Any]) -> dict[str, int]:
    return {key: max(0, int(raw.get(key, 0) or 0)) for key in ENVIRONMENT_COUNT_KEYS}


def weighted_distance(requested: dict[str, int], candidate: dict[str, int]) -> int:
    return sum(MATCH_WEIGHTS[key] * abs(requested[key] - candidate[key]) for key in ENVIRONMENT_COUNT_KEYS)


def exact_match_count(requested: dict[str, int], candidate: dict[str, int]) -> int:
    return sum(1 for key in ENVIRONMENT_COUNT_KEYS if requested[key] == candidate[key])


def match_quality(distance: int, exact_count: int, total_keys: int = len(ENVIRONMENT_COUNT_KEYS)) -> str:
    if distance == 0:
        return "exact"
    if exact_count >= 4:
        return "very_close"
    return "close"


def match_explanation(requested: dict[str, int], candidate: dict[str, int]) -> str:
    diffs: list[str] = []
    labels = {
        "dormitorios": "dormitorios",
        "banos": "banos",
        "cocina": "cocina",
        "living_comedor": "living/comedor",
        "lavadero": "lavadero",
        "cochera": "cochera",
        "oficina_escritorio": "oficina",
        "otros": "otros",
    }
    for key in ENVIRONMENT_COUNT_KEYS:
        if requested[key] != candidate[key]:
            diffs.append(f"{labels[key]} {candidate[key]} vs {requested[key]} pedidos")
    if not diffs:
        return "Coincidencia exacta con los ambientes solicitados."
    return "Difiere en " + ", ".join(diffs[:3]) + "."


def rank_templates(
    templates: list[FloorplanTemplate],
    requested_counts: dict[str, Any],
    *,
    limit: int = 10,
) -> list[tuple[FloorplanTemplate, int, int, str, str]]:
    requested = _normalize_counts(requested_counts)
    scored: list[tuple[FloorplanTemplate, int, int, str, str]] = []
    for template in templates:
        candidate = _normalize_counts(template.environment_counts_json)
        distance = weighted_distance(requested, candidate)
        exact = exact_match_count(requested, candidate)
        quality = match_quality(distance, exact)
        explanation = match_explanation(requested, candidate)
        scored.append((template, distance, exact, quality, explanation))

    scored.sort(key=lambda row: (row[1], -row[2], row[0].template_id))
    return scored[:limit]


def filter_exact_templates(
    templates: list[FloorplanTemplate],
    requested_counts: dict[str, Any],
    *,
    limit: int = EXACT_SEARCH_LIMIT,
) -> list[tuple[FloorplanTemplate, int, int, str, str]]:
    requested = _normalize_counts(requested_counts)
    exact_rows: list[tuple[FloorplanTemplate, int, int, str, str]] = []
    for template in templates:
        candidate = _normalize_counts(template.environment_counts_json)
        distance = weighted_distance(requested, candidate)
        if distance != 0:
            continue
        exact = exact_match_count(requested, candidate)
        quality = "exact"
        explanation = match_explanation(requested, candidate)
        exact_rows.append((template, distance, exact, quality, explanation))

    exact_rows.sort(key=lambda row: (row[0].variant_index, row[0].template_id))
    return exact_rows[:limit]
