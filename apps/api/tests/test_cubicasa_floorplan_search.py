from pathlib import Path

from app.services.cubicasa_floorplan_search import clear_index_cache, get_index, resolve_sample_preview_path, search_plans


def _write_sample(
    data_root: Path,
    sample_id: str,
    space_types: list[str],
    *,
    floor_groups: list[list[str]] | None = None,
) -> None:
    sample_dir = data_root / sample_id
    sample_dir.mkdir(parents=True)
    if floor_groups is None:
        spaces = "\n".join(
            f'<g class="Space {space_type}"><polygon points="0,0 10,0 10,10 0,10 " /></g>'
            for space_type in space_types
        )
        svg = f"<svg>{spaces}</svg>"
    else:
        floors = []
        for index, floor_spaces in enumerate(floor_groups, start=1):
            spaces = "\n".join(
                f'<g class="Space {space_type}"><polygon points="0,0 10,0 10,10 0,10 " /></g>'
                for space_type in floor_spaces
            )
            floors.append(f'<g id="Floor-{index}" class="Floorplan Floor-{index}">{spaces}</g>')
        svg = f"<svg>{''.join(floors)}</svg>"
    (sample_dir / "model.svg").write_text(svg, encoding="utf-8")
    floor_count = len(floor_groups) if floor_groups else 1
    for floor_index in range(1, floor_count + 1):
        (sample_dir / f"F{floor_index}_scaled.png").write_bytes(b"png")


def test_get_index_uses_cache(tmp_path: Path) -> None:
    clear_index_cache()
    data_root = tmp_path / "cubicasa"
    _write_sample(data_root, "high_quality/1", ["Bedroom", "Bath", "Kitchen", "LivingRoom"])

    first = get_index(data_root)
    _write_sample(data_root, "high_quality/2", ["Bedroom", "Bath", "Kitchen", "LivingRoom"])
    second = get_index(data_root)

    assert len(first) == 1
    assert len(second) == 1

    clear_index_cache()
    third = get_index(data_root)
    assert len(third) == 2


def test_search_plans_exact_only(tmp_path: Path) -> None:
    clear_index_cache()
    data_root = tmp_path / "cubicasa"
    exact_spaces = ["Bedroom", "Bedroom", "Bath", "Kitchen", "LivingRoom"]
    _write_sample(data_root, "high_quality/exact-a", exact_spaces)
    _write_sample(data_root, "high_quality/exact-b", exact_spaces)
    _write_sample(data_root, "high_quality/near", ["Bedroom", "Bath", "Kitchen", "LivingRoom"])

    summary = search_plans(
        data_root,
        [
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
        ],
        limit=10,
        exact_only=True,
    )

    assert summary.total_candidates_found == 2
    assert len(summary.candidates) == 2
    assert all(result.distance == 0 for result in summary.candidates)


def test_search_plans_filters_by_floor_count(tmp_path: Path) -> None:
    clear_index_cache()
    data_root = tmp_path / "cubicasa"
    floor_one = ["Bedroom", "Bedroom", "Bath", "Kitchen", "LivingRoom"]
    floor_two = ["Bedroom", "Bath", "Kitchen", "LivingRoom"]
    _write_sample(data_root, "high_quality/two-floor", floor_one, floor_groups=[floor_one, floor_two])
    _write_sample(data_root, "high_quality/one-floor", floor_one)

    summary = search_plans(
        data_root,
        [
            {
                "dormitorios": 2,
                "banos": 1,
                "cocina": 1,
                "living_comedor": 1,
                "lavadero": 0,
                "cochera": 0,
                "oficina_escritorio": 0,
                "otros": 0,
            },
            {
                "dormitorios": 1,
                "banos": 1,
                "cocina": 0,
                "living_comedor": 0,
                "lavadero": 0,
                "cochera": 0,
                "oficina_escritorio": 0,
                "otros": 0,
            },
        ],
        limit=10,
        exact_only=True,
    )

    assert summary.total_candidates_found == 1
    assert summary.candidates[0].plan.sample_id == "high_quality/two-floor"


def test_search_plans_ignores_hidden_upper_floor_counts(tmp_path: Path) -> None:
    clear_index_cache()
    data_root = tmp_path / "cubicasa"
    floor_one = ["Bedroom", "Bedroom", "Bath", "Kitchen", "LivingRoom"]
    floor_two = ["Bedroom", "Bedroom", "Bath", "Undefined"]
    _write_sample(data_root, "high_quality/two-floor", floor_one, floor_groups=[floor_one, floor_two])

    summary = search_plans(
        data_root,
        [
            {
                "dormitorios": 2,
                "banos": 1,
                "cocina": 1,
                "living_comedor": 1,
                "lavadero": 0,
                "cochera": 0,
                "oficina_escritorio": 0,
                "otros": 0,
            },
            {
                "dormitorios": 2,
                "banos": 1,
                "cocina": 0,
                "living_comedor": 0,
                "lavadero": 0,
                "cochera": 0,
                "oficina_escritorio": 0,
                "otros": 0,
            },
        ],
        limit=10,
        exact_only=True,
    )

    assert summary.total_candidates_found == 1
    assert summary.candidates[0].plan.sample_id == "high_quality/two-floor"


def test_resolve_sample_preview_path_supports_floor_param(tmp_path: Path) -> None:
    clear_index_cache()
    data_root = tmp_path / "cubicasa"
    floor_one = ["Bedroom", "Bath", "Kitchen", "LivingRoom"]
    floor_two = ["Bedroom", "Kitchen", "LivingRoom"]
    _write_sample(data_root, "high_quality/multi", floor_one, floor_groups=[floor_one, floor_two])

    assert resolve_sample_preview_path(data_root, "high_quality/multi", floor=2).name == "F2_scaled.png"
