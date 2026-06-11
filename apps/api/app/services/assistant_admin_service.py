from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.models.assistant import AssistantFaqEntry, AssistantPrompt
from app.schemas.assistant_admin import (
    AssistantConfigResponse,
    AssistantFaqEntryCreateRequest,
    AssistantFaqEntryResponse,
    AssistantFaqEntryUpdateRequest,
    AssistantPromptResponse,
    AssistantPromptUpdateRequest,
)
from app.services.assistant_seed import seed_assistant_config


class AssistantAdminNotFoundError(Exception):
    pass


class AssistantAdminConflictError(Exception):
    pass


class AssistantAdminService:
    def __init__(self, *, invalidate_cache) -> None:
        self._invalidate_cache = invalidate_cache

    def get_config(self, db: Session) -> AssistantConfigResponse:
        prompt = self._active_prompt(db)
        entries = (
            db.query(AssistantFaqEntry)
            .order_by(AssistantFaqEntry.sort_order.asc(), AssistantFaqEntry.entry_key.asc())
            .all()
        )
        return AssistantConfigResponse(
            prompt=self._prompt_response(prompt),
            entries=[self._entry_response(entry) for entry in entries],
        )

    def update_prompt(
        self,
        db: Session,
        body: AssistantPromptUpdateRequest,
        *,
        actor_identifier: str,
    ) -> AssistantPromptResponse:
        current = self._active_prompt(db)
        next_version = (
            db.query(AssistantPrompt.version).order_by(AssistantPrompt.version.desc()).limit(1).scalar() or 0
        ) + 1
        current.is_active = False
        prompt = AssistantPrompt(
            version=next_version,
            system_prompt=body.system_prompt.strip(),
            fallback_idk_es=body.fallback_idk_es.strip(),
            fallback_idk_en=body.fallback_idk_en.strip(),
            fallback_no_price_es=body.fallback_no_price_es.strip(),
            fallback_no_price_en=body.fallback_no_price_en.strip(),
            fallback_out_of_scope_es=body.fallback_out_of_scope_es.strip(),
            fallback_out_of_scope_en=body.fallback_out_of_scope_en.strip(),
            is_active=True,
            created_by=actor_identifier,
        )
        db.add(prompt)
        db.flush()
        self._invalidate_cache()
        return self._prompt_response(prompt)

    def create_entry(
        self,
        db: Session,
        body: AssistantFaqEntryCreateRequest,
        *,
        actor_identifier: str,
    ) -> AssistantFaqEntryResponse:
        existing = (
            db.query(AssistantFaqEntry)
            .filter(AssistantFaqEntry.entry_key == body.entry_key.strip())
            .one_or_none()
        )
        if existing is not None:
            raise AssistantAdminConflictError(f"FAQ entry key already exists: {body.entry_key}")

        entry = AssistantFaqEntry(
            entry_key=body.entry_key.strip(),
            step=body.step.strip(),
            scope=body.scope.strip(),
            needs_project=body.needs_project.strip() if body.needs_project else None,
            q_es=body.q_es.strip(),
            q_en=body.q_en.strip(),
            a_es=body.a_es.strip(),
            a_en=body.a_en.strip(),
            enabled=body.enabled,
            sort_order=body.sort_order,
            updated_by=actor_identifier,
        )
        db.add(entry)
        db.flush()
        self._invalidate_cache()
        return self._entry_response(entry)

    def update_entry(
        self,
        db: Session,
        entry_id: uuid.UUID,
        body: AssistantFaqEntryUpdateRequest,
        *,
        actor_identifier: str,
    ) -> AssistantFaqEntryResponse:
        entry = db.get(AssistantFaqEntry, entry_id)
        if entry is None:
            raise AssistantAdminNotFoundError("FAQ entry not found.")

        if body.step is not None:
            entry.step = body.step.strip()
        if body.scope is not None:
            entry.scope = body.scope.strip()
        if body.needs_project is not None:
            entry.needs_project = body.needs_project.strip() or None
        if body.q_es is not None:
            entry.q_es = body.q_es.strip()
        if body.q_en is not None:
            entry.q_en = body.q_en.strip()
        if body.a_es is not None:
            entry.a_es = body.a_es.strip()
        if body.a_en is not None:
            entry.a_en = body.a_en.strip()
        if body.enabled is not None:
            entry.enabled = body.enabled
        if body.sort_order is not None:
            entry.sort_order = body.sort_order
        entry.updated_by = actor_identifier
        db.flush()
        self._invalidate_cache()
        return self._entry_response(entry)

    def delete_entry(self, db: Session, entry_id: uuid.UUID) -> None:
        entry = db.get(AssistantFaqEntry, entry_id)
        if entry is None:
            raise AssistantAdminNotFoundError("FAQ entry not found.")
        db.delete(entry)
        db.flush()
        self._invalidate_cache()

    def _active_prompt(self, db: Session) -> AssistantPrompt:
        prompt = (
            db.query(AssistantPrompt)
            .filter(AssistantPrompt.is_active.is_(True))
            .order_by(AssistantPrompt.version.desc())
            .first()
        )
        if prompt is None:
            seed_assistant_config(db)
            db.flush()
            prompt = (
                db.query(AssistantPrompt)
                .filter(AssistantPrompt.is_active.is_(True))
                .order_by(AssistantPrompt.version.desc())
                .one()
            )
        return prompt

    @staticmethod
    def _prompt_response(prompt: AssistantPrompt) -> AssistantPromptResponse:
        return AssistantPromptResponse(
            prompt_id=prompt.id,
            version=prompt.version,
            system_prompt=prompt.system_prompt,
            fallback_idk_es=prompt.fallback_idk_es,
            fallback_idk_en=prompt.fallback_idk_en,
            fallback_no_price_es=prompt.fallback_no_price_es,
            fallback_no_price_en=prompt.fallback_no_price_en,
            fallback_out_of_scope_es=prompt.fallback_out_of_scope_es,
            fallback_out_of_scope_en=prompt.fallback_out_of_scope_en,
            is_active=prompt.is_active,
            created_by=prompt.created_by,
            created_at=prompt.created_at,
            updated_at=prompt.updated_at,
        )

    @staticmethod
    def _entry_response(entry: AssistantFaqEntry) -> AssistantFaqEntryResponse:
        return AssistantFaqEntryResponse(
            entry_id=entry.id,
            entry_key=entry.entry_key,
            step=entry.step,
            scope=entry.scope,
            needs_project=entry.needs_project,
            q_es=entry.q_es,
            q_en=entry.q_en,
            a_es=entry.a_es,
            a_en=entry.a_en,
            enabled=entry.enabled,
            sort_order=entry.sort_order,
            updated_by=entry.updated_by,
            created_at=entry.created_at,
            updated_at=entry.updated_at,
        )
