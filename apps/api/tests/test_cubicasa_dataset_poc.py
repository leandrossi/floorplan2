import gzip
import json
from pathlib import Path

from app.catalog.floorplan_templates.cubicasa_dataset_poc import (
    counts_from_space_types,
    parse_cubicasa_svg_floor_profile,
    search_cubicasa_dataset,
    search_cubicasa_svg_cache,
    write_search_output,
)


def test_counts_from_space_types_maps_cubicasa_rooms_to_project_counts() -> None:
    counts = counts_from_space_types(
        [
            "Bedroom",
            "Bedroom",
            "Bath",
            "Kitchen",
            "LivingRoom",
            "Dining",
            "Utility",
            "Garage",
            "Office",
            "Storage",
            "HallWay",
        ]
    )

    assert counts == {
        "dormitorios": 2,
        "banos": 1,
        "cocina": 1,
        "living_comedor": 1,
        "lavadero": 1,
        "cochera": 1,
        "oficina_escritorio": 1,
        "otros": 1,
    }


def test_parse_cubicasa_svg_floor_profile_splits_multi_floor_samples() -> None:
    svg_text = _multi_floor_svg_text(
        [
            ["Bedroom", "Bedroom", "Bath", "Kitchen", "LivingRoom"],
            ["Bedroom", "Bath", "Kitchen", "LivingRoom"],
        ]
    )
    profile = parse_cubicasa_svg_floor_profile(svg_text)

    assert profile.floor_count == 2
    assert profile.counts_by_floor[0]["dormitorios"] == 2
    assert profile.counts_by_floor[1]["dormitorios"] == 1
    assert profile.counts_by_floor[0]["banos"] == 1
    assert profile.counts_by_floor[1]["banos"] == 1


def test_search_cubicasa_dataset_ranks_exact_samples_first(tmp_path: Path) -> None:
    _write_sample(
        tmp_path,
        "high_quality_architectural/sample-exact",
        ["Bedroom", "Bedroom", "Bath", "Kitchen", "LivingRoom"],
    )
    _write_sample(
        tmp_path,
        "high_quality_architectural/sample-near",
        ["Bedroom", "Bath", "Kitchen", "LivingRoom"],
    )
    (tmp_path / "train.txt").write_text(
        "high_quality_architectural/sample-near\nhigh_quality_architectural/sample-exact\n",
        encoding="utf-8",
    )

    results = search_cubicasa_dataset(
        tmp_path,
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
        split_file=Path("train.txt"),
        limit=2,
    )

    assert [result.plan.sample_id for result in results] == [
        "high_quality_architectural/sample-exact",
        "high_quality_architectural/sample-near",
    ]
    assert results[0].match_quality == "exact"
    assert results[1].distance > 0


def test_write_search_output_copies_previews(tmp_path: Path) -> None:
    _write_sample(tmp_path, "sample-001", ["Bedroom", "Bath", "Kitchen", "LivingRoom"])
    results = search_cubicasa_dataset(
        tmp_path,
        {
            "dormitorios": 1,
            "banos": 1,
            "cocina": 1,
            "living_comedor": 1,
            "lavadero": 0,
            "cochera": 0,
            "oficina_escritorio": 0,
            "otros": 0,
        },
    )

    output_path = write_search_output(
        results,
        requested_counts=results[0].plan.counts,
        output_dir=tmp_path / "poc-output",
        total_candidates_found=12,
        limit=5,
    )

    assert output_path.is_file()
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["total_candidates_found"] == 12
    assert payload["limit"] == 5
    assert payload["candidates"][0]["matched_count_fields"] == 8
    assert "exact_matches" not in payload["candidates"][0]
    assert (tmp_path / "poc-output" / "previews" / "sample-001.png").is_file()


def test_search_cubicasa_svg_cache_supports_remote_pandas_json_shape(tmp_path: Path) -> None:
    cache_path = tmp_path / "cubicasa-svgs.json.gzip"
    cache_doc = {
        "path": {
            "0": "cubicasa5k/high_quality_architectural/0001/model.svg",
            "1": "cubicasa5k/high_quality_architectural/0002/model.svg",
        },
        "id": {"0": "0001", "1": "0002"},
        "svg": {
            "0": _svg_text(["Bedroom", "Bedroom", "Bath", "Kitchen", "LivingRoom"]),
            "1": _svg_text(["Bedroom", "Bath", "Kitchen", "LivingRoom"]),
        },
    }
    cache_path.write_bytes(gzip.compress(json.dumps(cache_doc).encode("utf-8")))

    results = search_cubicasa_svg_cache(
        str(cache_path),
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
        limit=2,
    )

    assert results[0].plan.sample_id == "cubicasa5k/high_quality_architectural/0001/model.svg"
    assert results[0].plan.svg_path is None
    assert results[0].match_quality == "exact"


def _write_sample(data_root: Path, sample_id: str, space_types: list[str]) -> None:
    sample_dir = data_root / sample_id
    sample_dir.mkdir(parents=True)
    (sample_dir / "model.svg").write_text(_svg_text(space_types), encoding="utf-8")
    (sample_dir / "F1_scaled.png").write_bytes(b"fake png")


def _svg_text(space_types: list[str]) -> str:
    spaces = "\n".join(
        f'<g class="Space {space_type}"><polygon points="0,0 10,0 10,10 0,10 " /></g>'
        for space_type in space_types
    )
    return f"<svg>{spaces}</svg>"


def _multi_floor_svg_text(floor_groups: list[list[str]]) -> str:
    floors = []
    for index, space_types in enumerate(floor_groups, start=1):
        spaces = "\n".join(
            f'<g class="Space {space_type}"><polygon points="0,0 10,0 10,10 0,10 " /></g>'
            for space_type in space_types
        )
        floors.append(f'<g id="Floor-{index}" class="Floorplan Floor-{index}">{spaces}</g>')
    return f"<svg>{''.join(floors)}</svg>"
