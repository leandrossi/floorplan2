from __future__ import annotations

import json
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.db.models.floorplan_template import ENVIRONMENT_COUNT_KEYS, FloorplanTemplate
from app.services.floorplan_template_matcher import EXACT_SEARCH_LIMIT, filter_exact_templates

_SEARCH_LIMIT = EXACT_SEARCH_LIMIT


class FloorplanTemplateImportService:
    _EXPECTED_GRID_SHAPE = [40, 40]
    _SUPPORTED_STRUCT_VALUES = {0, 1, 2, 3, 4}
    _REQUIRED_TEMPLATE_KEYS = (
        "environment_counts",
        "cell_size_m",
        "grid_shape",
        "struct",
        "rooms",
        "rooms_inferred",
        "preview_image",
        "source_name",
    )

    _SUPPORTED_SOURCE_NAMES = frozenset({"ResPlan", "procedural"})

    def _is_valid_template_payload(self, payload: dict) -> bool:
        if not all(key in payload for key in self._REQUIRED_TEMPLATE_KEYS):
            return False
        if payload.get("source_name") not in self._SUPPORTED_SOURCE_NAMES:
            return False
        if not payload.get("preview_image"):
            return False
        if list(payload.get("grid_shape") or []) != self._EXPECTED_GRID_SHAPE:
            return False

        counts = payload.get("environment_counts")
        if not isinstance(counts, dict) or set(counts) != set(ENVIRONMENT_COUNT_KEYS):
            return False
        try:
            normalized_counts = {key: int(counts[key]) for key in ENVIRONMENT_COUNT_KEYS}
        except (TypeError, ValueError):
            return False
        if any(value < 0 for value in normalized_counts.values()):
            return False

        matrices = (payload.get("struct"), payload.get("rooms"), payload.get("rooms_inferred"))
        if not all(self._has_expected_matrix_shape(matrix) for matrix in matrices):
            return False
        return self._struct_values_are_supported(payload["struct"])

    def _has_expected_matrix_shape(self, matrix: object) -> bool:
        return (
            isinstance(matrix, list)
            and len(matrix) == self._EXPECTED_GRID_SHAPE[0]
            and all(isinstance(row, list) and len(row) == self._EXPECTED_GRID_SHAPE[1] for row in matrix)
        )

    def _struct_values_are_supported(self, struct: list[list[object]]) -> bool:
        try:
            values = {int(value) for row in struct for value in row}
        except (TypeError, ValueError):
            return False
        return values.issubset(self._SUPPORTED_STRUCT_VALUES)

    def _apply_environment_columns(self, row: FloorplanTemplate, payload: dict) -> None:
        counts = payload["environment_counts"]
        row.dormitorios = int(counts["dormitorios"])
        row.banos = int(counts["banos"])
        row.cocina = int(counts["cocina"])
        row.living_comedor = int(counts["living_comedor"])
        row.lavadero = int(counts["lavadero"])
        row.cochera = int(counts["cochera"])
        row.oficina_escritorio = int(counts["oficina_escritorio"])
        row.otros = int(counts["otros"])
        row.variant_index = int(payload.get("variant_index") or 1)
        row.generator_version = payload.get("generator_version")
        row.generation_seed = payload.get("generation_seed")
        row.matrix_checksum = payload.get("matrix_checksum")
        row.validation_status = str(payload.get("validation_status") or "unknown")
        row.rooms_metadata_json = payload.get("rooms_metadata")

    def catalog_is_current(self, db: Session, catalog_dir: Path) -> bool:
        catalog_keys = self._catalog_template_keys(catalog_dir)
        if not catalog_keys:
            return False
        active_rows = {
            (row.template_id, row.version): row
            for row in db.query(FloorplanTemplate).filter(FloorplanTemplate.is_active.is_(True)).all()
        }
        if set(active_rows) != catalog_keys:
            return False

        catalog_path = catalog_dir / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        for entry in catalog.get("templates", []):
            template_id = str(entry["template_id"])
            version = int(entry.get("version", 1))
            row = active_rows.get((template_id, version))
            template_path = catalog_dir / "templates" / f"{template_id}.json"
            if row is None or not template_path.is_file():
                return False
            payload = json.loads(template_path.read_text(encoding="utf-8"))
            if not self._is_valid_template_payload(payload):
                return False
            if not self._row_matches_payload(row, payload):
                return False
        return True

    def _row_matches_payload(self, row: FloorplanTemplate, payload: dict) -> bool:
        return (
            row.label == str(payload.get("label") or row.template_id)
            and row.environment_counts_json == payload["environment_counts"]
            and float(row.cell_size_m or 0) == float(payload["cell_size_m"])
            and row.grid_shape_json == list(payload["grid_shape"])
            and row.struct_json == payload["struct"]
            and row.rooms_json == payload["rooms"]
            and row.rooms_inferred_json == payload["rooms_inferred"]
            and row.preview_asset_path == str(payload.get("preview_image") or "")
            and row.source_name == payload.get("source_name")
            and row.source_url == payload.get("source_url")
            and row.license_notes == payload.get("license_notes")
            and row.dormitorios == int(payload["environment_counts"]["dormitorios"])
            and row.banos == int(payload["environment_counts"]["banos"])
            and row.cocina == int(payload["environment_counts"]["cocina"])
            and row.living_comedor == int(payload["environment_counts"]["living_comedor"])
            and row.lavadero == int(payload["environment_counts"]["lavadero"])
            and row.cochera == int(payload["environment_counts"]["cochera"])
            and row.oficina_escritorio == int(payload["environment_counts"]["oficina_escritorio"])
            and row.otros == int(payload["environment_counts"]["otros"])
            and row.variant_index == int(payload.get("variant_index") or 1)
            and row.generator_version == payload.get("generator_version")
            and row.generation_seed == payload.get("generation_seed")
            and row.matrix_checksum == payload.get("matrix_checksum")
            and row.validation_status == str(payload.get("validation_status") or "unknown")
            and row.rooms_metadata_json == payload.get("rooms_metadata")
        )

    def import_from_catalog_dir(self, db: Session, catalog_dir: Path) -> int:
        catalog_path = catalog_dir / "catalog.json"
        if not catalog_path.is_file():
            raise FileNotFoundError(str(catalog_path))

        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog_keys: set[tuple[str, int]] = set()
        imported = 0
        for entry in catalog.get("templates", []):
            template_id = str(entry["template_id"])
            version = int(entry.get("version", 1))
            catalog_keys.add((template_id, version))
            template_path = catalog_dir / "templates" / f"{template_id}.json"
            if not template_path.is_file():
                continue
            payload = json.loads(template_path.read_text(encoding="utf-8"))
            if not self._is_valid_template_payload(payload):
                continue

            existing = (
                db.query(FloorplanTemplate)
                .filter(FloorplanTemplate.template_id == template_id, FloorplanTemplate.version == version)
                .first()
            )
            if existing is not None:
                row = existing
            else:
                row = FloorplanTemplate(template_id=template_id, version=version)
                db.add(row)

            row.label = str(payload.get("label") or entry.get("label") or template_id)
            row.environment_counts_json = payload["environment_counts"]
            row.cell_size_m = float(payload["cell_size_m"])
            row.grid_shape_json = list(payload["grid_shape"])
            row.struct_json = payload["struct"]
            row.rooms_json = payload["rooms"]
            row.rooms_inferred_json = payload["rooms_inferred"]
            row.preview_asset_path = str(payload.get("preview_image") or entry.get("preview_image") or "")
            row.source_name = payload.get("source_name")
            row.source_url = payload.get("source_url")
            row.license_notes = payload.get("license_notes")
            self._apply_environment_columns(row, payload)
            row.is_active = True
            imported += 1

        for row in db.query(FloorplanTemplate).filter(FloorplanTemplate.is_active.is_(True)).all():
            if (row.template_id, row.version) not in catalog_keys:
                row.is_active = False

        db.flush()
        return imported

    def _catalog_template_keys(self, catalog_dir: Path) -> set[tuple[str, int]]:
        catalog_path = catalog_dir / "catalog.json"
        if not catalog_path.is_file():
            return set()
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        return {
            (str(entry["template_id"]), int(entry.get("version", 1)))
            for entry in catalog.get("templates", [])
            if entry.get("template_id")
        }

    def search(
        self,
        db: Session,
        *,
        counts: dict[str, int],
        limit: int = _SEARCH_LIMIT,
    ) -> list[tuple[FloorplanTemplate, int, int, str, str]]:
        normalized = {key: max(0, int(counts.get(key, 0) or 0)) for key in ENVIRONMENT_COUNT_KEYS}
        rows = (
            db.query(FloorplanTemplate)
            .filter(
                FloorplanTemplate.is_active.is_(True),
                FloorplanTemplate.validation_status == "valid",
                FloorplanTemplate.dormitorios == normalized["dormitorios"],
                FloorplanTemplate.banos == normalized["banos"],
                FloorplanTemplate.cocina == normalized["cocina"],
                FloorplanTemplate.living_comedor == normalized["living_comedor"],
                FloorplanTemplate.lavadero == normalized["lavadero"],
                FloorplanTemplate.cochera == normalized["cochera"],
                FloorplanTemplate.oficina_escritorio == normalized["oficina_escritorio"],
                FloorplanTemplate.otros == normalized["otros"],
            )
            .order_by(FloorplanTemplate.variant_index.asc(), FloorplanTemplate.template_id.asc())
            .limit(limit)
            .all()
        )
        if rows:
            return [
                (
                    template,
                    0,
                    len(ENVIRONMENT_COUNT_KEYS),
                    "exact",
                    "Coincidencia exacta con los ambientes solicitados.",
                )
                for template in rows
            ]

        active_templates = db.query(FloorplanTemplate).filter(FloorplanTemplate.is_active.is_(True)).all()
        return filter_exact_templates(active_templates, counts, limit=limit)
