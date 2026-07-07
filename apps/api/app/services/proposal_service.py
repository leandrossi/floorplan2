from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from sqlalchemy.orm import Session

from app.db.models.artifact import Artifact
from app.db.models.proposal import Proposal
from app.schemas.proposals import ProposalCard, ProposalListResponse, ProposalSelectionResponse
from app.services.artifact_service import ArtifactService
from app.services.event_service import EventService
from app.services.planner_orchestrator import PlannerOrchestrator
from app.services.project_service import ProjectService
from app.services.multifloor_proposal_service import MultifloorProposalError, aggregate_floor_devices
from app.services.review_service import ReviewNotReadyError, ReviewService
from app.services.floor_service import FloorService


SECURITY_LEVELS = ("basic", "recommended", "maximum")
PLANNER_SECURITY_CODES = {
    "basic": "min",
    "recommended": "optimal",
    "maximum": "max",
}
PROPOSAL_LABELS = {
    "basic": "Basic",
    "recommended": "Recommended",
    "maximum": "Maximum",
}
POSITIONING_TEXT = {
    "basic": "Essential coverage for the most important access points.",
    "recommended": "Balanced coverage for everyday residential protection.",
    "maximum": "Expanded coverage for higher confidence across the property.",
}


class ProposalGenerationError(Exception):
    pass


class ProposalSelectionError(Exception):
    pass


class ProposalService:
    def __init__(
        self,
        orchestrator: PlannerOrchestrator | None = None,
        project_service: ProjectService | None = None,
        review_service: ReviewService | None = None,
        event_service: EventService | None = None,
    ) -> None:
        self._orchestrator = orchestrator or PlannerOrchestrator()
        self._projects = project_service or ProjectService()
        self._reviews = review_service or ReviewService(orchestrator=self._orchestrator)
        self._events = event_service
        self._floors = FloorService()

    def generate(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
        security_levels: list[str] | None = None,
    ) -> ProposalListResponse:
        if self._reviews.is_multifloor_project(db, project_id):
            return self._generate_multifloor(
                db,
                project_id=project_id,
                artifacts=artifacts,
                security_levels=security_levels,
            )

        project = self._projects.get(db, project_id)
        review = self._reviews.latest_approved(db, project_id)
        bundle = self._reviews.review_bundle_for(db, review)
        room_name_errors = self._reviews.room_name_blocking_errors(review, bundle)
        if room_name_errors:
            raise ReviewNotReadyError("; ".join(room_name_errors))
        approved = db.get(Artifact, review.approved_artifact_id) if review.approved_artifact_id else None
        if approved is None:
            raise ProposalGenerationError("Approved review artifact not found.")

        levels = self._requested_levels(security_levels)
        if self._events is not None:
            self._events.record(
                db,
                event_name="proposal_generation_started",
                project_id=project_id,
                properties={"review_id": str(review.id), "security_levels": list(levels)},
            )

        workspace = self._orchestrator.workspace_for_project(project_id, review.planner_run_id)
        ready_count = 0
        for level in levels:
            existing = self._existing_ready_proposal(db, project_id, review.id, level)
            if existing is not None:
                ready_count += 1
                continue

            proposal = Proposal(
                project_id=project_id,
                planner_run_id=review.planner_run_id,
                review_id=review.id,
                security_level=level,
                planner_security_code=PLANNER_SECURITY_CODES[level],
                status="generating",
                device_counts_json={},
                devices_json=[],
            )
            db.add(proposal)
            db.flush()

            try:
                result = self._orchestrator.build_proposal(
                    workspace=workspace,
                    review_bundle_path=bundle.storage_uri,
                    review_approved_path=approved.storage_uri,
                    security_level=PLANNER_SECURITY_CODES[level],
                )
            except Exception as exc:
                proposal.status = "failed"
                proposal.error_message = str(exc)
                self._record_event(
                    db,
                    "proposal_generation_failed",
                    project_id=project_id,
                    proposal_id=proposal.id,
                    security_level=level,
                    error_message=str(exc),
                )
                db.flush()
                continue

            proposal.summary_text = result.proposal_summary
            proposal.devices_json = self._enrich_devices_with_room_labels(list(result.devices), review, bundle)
            proposal.device_counts_json = dict(result.counts_by_type)
            proposal.total_devices = sum(result.counts_by_type.values()) or len(result.devices)
            proposal.grid_h = result.grid_h
            proposal.grid_w = result.grid_w
            proposal.status = "ready"

            if result.overlay_path:
                overlay = artifacts.register(
                    db,
                    project_id=project_id,
                    planner_run_id=review.planner_run_id,
                    kind="proposal_overlay",
                    storage_uri=result.overlay_path,
                    mime_type="image/png",
                    metadata_json={"proposal_id": str(proposal.id), "security_level": level},
                )
                proposal.overlay_artifact_id = overlay.id
            if result.proposal_path:
                proposal_artifact = artifacts.register(
                    db,
                    project_id=project_id,
                    planner_run_id=review.planner_run_id,
                    kind="proposal_json",
                    storage_uri=result.proposal_path,
                    mime_type="application/json",
                    metadata_json={"proposal_id": str(proposal.id), "security_level": level},
                )
                proposal.proposal_artifact_id = proposal_artifact.id
            if result.report_path:
                report = artifacts.register(
                    db,
                    project_id=project_id,
                    planner_run_id=review.planner_run_id,
                    kind="proposal_report",
                    storage_uri=result.report_path,
                    mime_type="application/json",
                    metadata_json={"proposal_id": str(proposal.id), "security_level": level},
                )
                proposal.report_artifact_id = report.id

            ready_count += 1
            self._record_event(
                db,
                "proposal_generated",
                project_id=project_id,
                proposal_id=proposal.id,
                security_level=level,
            )
            db.flush()

        if ready_count:
            self._projects.set_status(db, project, "proposal_ready", current_step="proposals")
        db.flush()
        return self.list_ready(db, project_id=project_id, artifacts=artifacts)

    def _generate_multifloor(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
        security_levels: list[str] | None = None,
    ) -> ProposalListResponse:
        project = self._projects.get(db, project_id)
        approved_rows = self._reviews.approved_reviews_for_project_floors(db, project_id)
        anchor_review = self._reviews.anchor_approved_review(db, project_id)
        main_floor = self._floors.main_floor(db, project_id)
        if main_floor is None:
            raise ProposalGenerationError("Main floor not configured.")

        for floor, review in approved_rows:
            bundle = self._reviews.review_bundle_for(db, review)
            room_name_errors = self._reviews.room_name_blocking_errors(review, bundle)
            if room_name_errors:
                raise ReviewNotReadyError(f"{floor.label}: {'; '.join(room_name_errors)}")

        levels = self._requested_levels(security_levels)
        if self._events is not None:
            self._events.record(
                db,
                event_name="proposal_generation_started",
                project_id=project_id,
                properties={"review_id": str(anchor_review.id), "security_levels": list(levels), "multifloor": True},
            )

        main_bundle = self._reviews.review_bundle_for(db, anchor_review)
        main_struct = self._load_bundle_payload(main_bundle.storage_uri)
        main_struct_matrix = main_struct.get("struct") if isinstance(main_struct, dict) else []
        if not isinstance(main_struct_matrix, list):
            main_struct_matrix = []

        ready_count = 0
        for level in levels:
            existing = self._existing_ready_proposal(db, project_id, anchor_review.id, level)
            if existing is not None:
                ready_count += 1
                continue

            proposal = Proposal(
                project_id=project_id,
                planner_run_id=anchor_review.planner_run_id,
                review_id=anchor_review.id,
                security_level=level,
                planner_security_code=PLANNER_SECURITY_CODES[level],
                status="generating",
                device_counts_json={},
                devices_json=[],
            )
            db.add(proposal)
            db.flush()

            try:
                floor_outputs: list[dict[str, Any]] = []
                main_overlay_path: str | None = None
                grid_h = 0
                grid_w = 0
                summaries: list[str] = []

                for floor, review in approved_rows:
                    bundle = self._reviews.review_bundle_for(db, review)
                    approved = db.get(Artifact, review.approved_artifact_id) if review.approved_artifact_id else None
                    if approved is None:
                        raise ProposalGenerationError(f"Approved review artifact missing for {floor.label}.")

                    workspace = self._orchestrator.workspace_for_project(project_id, review.planner_run_id)
                    result = self._orchestrator.build_proposal(
                        workspace=workspace,
                        review_bundle_path=bundle.storage_uri,
                        review_approved_path=approved.storage_uri,
                        security_level=PLANNER_SECURITY_CODES[level],
                    )
                    devices = [
                        {
                            **device,
                            "floor_id": str(floor.id),
                            "floor_index": floor.floor_index,
                        }
                        for device in list(result.devices)
                        if isinstance(device, dict)
                    ]
                    floor_outputs.append(
                        {
                            "floor_id": str(floor.id),
                            "floor_index": floor.floor_index,
                            "devices": devices,
                        }
                    )
                    summaries.append(result.proposal_summary)
                    if floor.id == main_floor.id:
                        main_overlay_path = result.overlay_path
                        grid_h = result.grid_h
                        grid_w = result.grid_w

                merged_devices, counts, technical_metadata = aggregate_floor_devices(
                    floor_outputs,
                    main_floor=main_floor,
                    main_struct=main_struct_matrix,
                )

                enriched_devices: list[dict[str, Any]] = []
                for floor, review in approved_rows:
                    bundle = self._reviews.review_bundle_for(db, review)
                    floor_devices = [
                        device for device in merged_devices if device.get("floor_id") == str(floor.id)
                    ]
                    enriched_devices.extend(
                        self._enrich_devices_with_room_labels(floor_devices, review, bundle),
                    )

            except Exception as exc:
                proposal.status = "failed"
                proposal.error_message = str(exc)
                self._record_event(
                    db,
                    "proposal_generation_failed",
                    project_id=project_id,
                    proposal_id=proposal.id,
                    security_level=level,
                    error_message=str(exc),
                )
                db.flush()
                continue

            proposal.summary_text = summaries[0] if summaries else None
            proposal.devices_json = enriched_devices
            proposal.device_counts_json = counts
            proposal.total_devices = sum(counts.values()) or len(enriched_devices)
            proposal.grid_h = grid_h
            proposal.grid_w = grid_w
            proposal.technical_metadata_json = technical_metadata
            proposal.status = "ready"

            if main_overlay_path:
                overlay = artifacts.register(
                    db,
                    project_id=project_id,
                    planner_run_id=anchor_review.planner_run_id,
                    kind="proposal_overlay",
                    storage_uri=main_overlay_path,
                    mime_type="image/png",
                    metadata_json={"proposal_id": str(proposal.id), "security_level": level, "floor_id": str(main_floor.id)},
                )
                overlay.project_floor_id = main_floor.id
                proposal.overlay_artifact_id = overlay.id

            ready_count += 1
            self._record_event(
                db,
                "proposal_generated",
                project_id=project_id,
                proposal_id=proposal.id,
                security_level=level,
            )
            db.flush()

        if ready_count:
            self._projects.set_status(db, project, "proposal_ready", current_step="proposals")
        db.flush()
        return self.list_ready(db, project_id=project_id, artifacts=artifacts)

    def list_ready(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        artifacts: ArtifactService,
    ) -> ProposalListResponse:
        project = self._projects.get(db, project_id)
        try:
            review = self._reviews.latest_approved(db, project_id)
        except ReviewNotReadyError:
            return ProposalListResponse(project_id=project_id, proposals=[])

        proposals = (
            db.query(Proposal)
            .filter(
                Proposal.project_id == project_id,
                Proposal.review_id == review.id,
                Proposal.status == "ready",
            )
            .order_by(Proposal.created_at.desc())
            .all()
        )
        proposals_by_level = self._one_proposal_per_level(proposals, project.selected_proposal_id)
        ordered_proposals = [
            proposals_by_level[level]
            for level in SECURITY_LEVELS
            if level in proposals_by_level
        ]
        return ProposalListResponse(
            project_id=project_id,
            proposals=[
                self._card(db, proposal, artifacts, project.selected_proposal_id)
                for proposal in ordered_proposals
            ],
        )

    def select(
        self,
        db: Session,
        *,
        project_id: uuid.UUID,
        proposal_id: uuid.UUID,
    ) -> ProposalSelectionResponse:
        project = self._projects.get(db, project_id)
        proposal = db.get(Proposal, proposal_id)
        if proposal is None or proposal.project_id != project_id:
            raise ProposalSelectionError("Proposal not found for project.")
        if proposal.status != "ready":
            raise ProposalSelectionError("Only ready proposals can be selected.")

        project.selected_proposal_id = proposal.id
        project.selected_security_level = proposal.security_level
        project.status = "proposal_ready"
        project.current_step = "proposals"
        self._record_event(
            db,
            "proposal_level_selected",
            project_id=project_id,
            proposal_id=proposal.id,
            security_level=proposal.security_level,
        )
        db.flush()
        return ProposalSelectionResponse(
            project_id=project_id,
            selected_proposal_id=proposal.id,
            selected_security_level=proposal.security_level,
        )

    def _requested_levels(self, security_levels: list[str] | None) -> tuple[str, ...]:
        levels = tuple(security_levels or SECURITY_LEVELS)
        invalid = [level for level in levels if level not in SECURITY_LEVELS]
        if invalid:
            raise ProposalGenerationError(f"Unsupported security level: {', '.join(invalid)}")
        return levels

    def _existing_ready_proposal(
        self,
        db: Session,
        project_id: uuid.UUID,
        review_id: uuid.UUID,
        security_level: str,
    ) -> Proposal | None:
        return (
            db.query(Proposal)
            .filter(
                Proposal.project_id == project_id,
                Proposal.review_id == review_id,
                Proposal.security_level == security_level,
                Proposal.status == "ready",
            )
            .order_by(Proposal.created_at.desc())
            .first()
        )

    def _one_proposal_per_level(
        self,
        proposals: list[Proposal],
        selected_proposal_id: uuid.UUID | None,
    ) -> dict[str, Proposal]:
        proposals_by_level: dict[str, Proposal] = {}
        for proposal in proposals:
            if proposal.security_level not in SECURITY_LEVELS:
                continue
            if proposal.security_level not in proposals_by_level or proposal.id == selected_proposal_id:
                proposals_by_level[proposal.security_level] = proposal
        return proposals_by_level

    def _card(
        self,
        db: Session,
        proposal: Proposal,
        artifacts: ArtifactService,
        selected_proposal_id: uuid.UUID | None,
    ) -> ProposalCard:
        overlay = db.get(Artifact, proposal.overlay_artifact_id) if proposal.overlay_artifact_id else None
        return ProposalCard(
            proposal_id=proposal.id,
            security_level=proposal.security_level,
            label=PROPOSAL_LABELS[proposal.security_level],
            status=proposal.status,
            summary_text=proposal.summary_text,
            positioning_text=POSITIONING_TEXT[proposal.security_level],
            simple_explanation=self._simple_explanation(proposal),
            device_counts=proposal.device_counts_json or {},
            devices=proposal.devices_json or [],
            total_devices=proposal.total_devices,
            grid_h=proposal.grid_h,
            grid_w=proposal.grid_w,
            overlay_url=artifacts.public_url(overlay) if overlay else None,
            is_recommended=proposal.security_level == "recommended",
            is_selected=selected_proposal_id == proposal.id,
        )

    def _simple_explanation(self, proposal: Proposal) -> str:
        if proposal.security_level == "recommended":
            return "Recommended balances device count and coverage."
        if proposal.security_level == "maximum":
            return "Maximum adds more devices for broader coverage."
        return "Basic keeps the plan focused on essential devices."

    def _enrich_devices_with_room_labels(
        self,
        devices: list[dict[str, Any]],
        review,
        bundle: Artifact,
    ) -> list[dict[str, Any]]:
        room_names = self._room_names_by_key(review.room_names_json)
        if not room_names:
            return devices

        payload = self._load_bundle_payload(bundle.storage_uri)
        enriched: list[dict[str, Any]] = []
        groups: dict[tuple[str, str], int] = {}
        for device in devices:
            next_device = dict(device)
            device_type = str(next_device.get("device_type") or next_device.get("type") or "device")
            type_label = self._device_type_label(device_type)
            room_key = self._device_room_key(next_device, payload)
            room_name = room_names.get(room_key) if room_key else None
            if not room_name:
                room_name = "Outdoor"
            next_device["_display_type_label"] = type_label
            next_device["_display_room_name"] = room_name
            groups[(type_label, room_name)] = groups.get((type_label, room_name), 0) + 1
            enriched.append(next_device)

        seen: dict[tuple[str, str], int] = {}
        for device in enriched:
            type_label = str(device.pop("_display_type_label"))
            room_name = str(device.pop("_display_room_name"))
            key = (type_label, room_name)
            seen[key] = seen.get(key, 0) + 1
            suffix = f" {seen[key]}" if groups[key] > 1 else ""
            display_label = f"{type_label} {room_name}{suffix}"
            device["display_label"] = display_label
            device["label"] = display_label
        return enriched

    def _device_room_key(self, device: dict[str, Any], payload: dict[str, Any] | None) -> str | None:
        raw_room_id = device.get("room_id")
        if isinstance(raw_room_id, str) and raw_room_id:
            return raw_room_id
        if payload is None:
            return None

        cell = device.get("cell")
        if not isinstance(cell, (list, tuple)) or len(cell) < 2:
            return None
        row = self._int_value(cell[0])
        col = self._int_value(cell[1])
        if row is None or col is None:
            return None

        direct = self._room_key_at(payload, row, col)
        if direct:
            return direct

        adjacent = [
            self._room_key_at(payload, row + dr, col + dc)
            for dr, dc in ((-1, 0), (0, -1), (0, 1), (1, 0))
        ]
        candidates = sorted({room_key for room_key in adjacent if room_key})
        return candidates[0] if candidates else None

    def _room_key_at(self, payload: dict[str, Any], row: int, col: int) -> str | None:
        struct = payload.get("struct")
        if self._matrix_value(struct, row, col) != 4:
            return None

        detected = self._matrix_value(payload.get("rooms"), row, col)
        if detected is not None and detected > 0:
            return f"room_{detected}"

        inferred = self._matrix_value(payload.get("rooms_inferred"), row, col)
        if inferred is not None and inferred != 0:
            return f"room_inferred_{abs(inferred)}"
        return None

    def _room_names_by_key(self, room_names_json: list[dict[str, Any]] | None) -> dict[str, str]:
        if not isinstance(room_names_json, list):
            return {}
        names: dict[str, str] = {}
        for row in room_names_json:
            if not isinstance(row, dict):
                continue
            room_key = row.get("room_key")
            name = row.get("name")
            if not isinstance(room_key, str) or not isinstance(name, str):
                continue
            normalized = " ".join(name.strip().split())
            if normalized:
                names[room_key] = normalized
        return names

    def _load_bundle_payload(self, storage_uri: str) -> dict[str, Any] | None:
        path = self._artifact_path(storage_uri)
        if not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return payload if isinstance(payload, dict) else None

    def _artifact_path(self, storage_uri: str) -> Path:
        if storage_uri.startswith("file://"):
            parsed = urlparse(storage_uri)
            return Path(unquote(parsed.path))
        return Path(storage_uri)

    def _matrix_value(self, matrix: Any, row: int, col: int) -> int | None:
        if not isinstance(matrix, list) or row < 0 or row >= len(matrix):
            return None
        values = matrix[row]
        if not isinstance(values, list) or col < 0 or col >= len(values):
            return None
        return self._int_value(values[col])

    def _int_value(self, value: Any) -> int | None:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _device_type_label(self, device_type: str) -> str:
        labels = {
            "pir": "PIR",
            "magnetic": "Magnetic",
        }
        normalized = device_type.strip().lower()
        return labels.get(normalized, normalized.replace("_", " ").title() or "Device")

    def _record_event(self, db: Session, event_name: str, *, project_id: uuid.UUID, **properties) -> None:
        if self._events is None:
            return
        self._events.record(
            db,
            event_name=event_name,
            project_id=project_id,
            properties={key: str(value) for key, value in properties.items()},
        )
