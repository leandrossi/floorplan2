from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.adapters.llm.base import LlmAdapter, LlmMessage
from app.config import Settings, get_settings
from app.db.models.assistant import AssistantFaqEntry, AssistantPrompt
from app.db.models.pricing import KitPriceSnapshot
from app.db.models.projects import Project
from app.db.models.review import Review
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services.artifact_service import ArtifactService
from app.services.assistant_rate_limit import InMemoryRateLimiter
from app.services.assistant_seed import seed_assistant_config
from app.services.event_service import EventService
from app.services.proposal_service import PROPOSAL_LABELS, ProposalService


class AssistantUnavailableError(Exception):
    pass


class AssistantRateLimitError(Exception):
    pass


@dataclass(frozen=True)
class AssistantRuntimeConfig:
    prompt: AssistantPrompt
    entries: list[AssistantFaqEntry]


_PRICE_PATTERNS = (
    re.compile(r"\b(precio|cu[aá]nto cuesta|costo|coste|monto)\b", re.IGNORECASE),
    re.compile(r"\b(price|how much|cost)\b", re.IGNORECASE),
)


class AssistantService:
    _config_cache: AssistantRuntimeConfig | None = None
    _config_cached_at: float = 0.0
    _rate_limiter: InMemoryRateLimiter | None = None

    def __init__(
        self,
        llm: LlmAdapter | None,
        proposal_service: ProposalService | None = None,
        event_service: EventService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._llm = llm
        self._proposals = proposal_service or ProposalService()
        self._events = event_service
        self._settings = settings or get_settings()

    def chat(
        self,
        db: Session,
        *,
        project: Project,
        body: AssistantChatRequest,
        artifacts: ArtifactService,
        client_key: str,
    ) -> AssistantChatResponse:
        if project.entry_context != "self_serve":
            raise AssistantUnavailableError("Assistant is only available for self-serve projects.")
        if not self._settings.assistant_enabled:
            raise AssistantUnavailableError("Assistant is temporarily unavailable.")

        limiter = self._get_rate_limiter()
        if not limiter.allow(client_key):
            raise AssistantRateLimitError("Too many assistant messages. Try again later.")

        runtime = self._load_runtime_config(db)
        user_message = body.messages[-1].content.strip()
        snapshot = self._latest_price_snapshot(db, project.id)
        faq_answer = self._answer_from_exact_faq(
            runtime=runtime,
            step_id=body.step_id,
            lang=body.lang,
            user_message=user_message,
            has_price_snapshot=snapshot is not None,
        )
        if faq_answer is not None:
            self._record_event(db, "chat_answered", project.id, {"step_id": body.step_id, "source": "faq"})
            return AssistantChatResponse(answer=faq_answer, can_answer=True, used_fallback=False)

        if self._is_price_question(user_message) and snapshot is None:
            answer = self._fallback_text(runtime.prompt, "no_price", body.lang)
            self._record_event(db, "chat_fallback", project.id, {"reason": "no_price_snapshot"})
            return AssistantChatResponse(answer=answer, can_answer=False, used_fallback=True)
        if self._llm is None:
            raise AssistantUnavailableError("Assistant is not configured.")

        context = self._build_context(
            db,
            project=project,
            runtime=runtime,
            step_id=body.step_id,
            lang=body.lang,
            artifacts=artifacts,
        )
        system_prompt = (
            f"{runtime.prompt.system_prompt.strip()}\n\n"
            f"AUTHORIZED CONTEXT:\n{context}\n\n"
            "Return JSON with keys can_answer (boolean) and answer (string). "
            "If the answer is not fully supported by AUTHORIZED CONTEXT, set can_answer to false and answer to an empty string."
        )
        llm_messages = [
            LlmMessage(role=message.role, content=message.content)
            for message in body.messages[-8:]
        ]
        completion = self._llm.complete(
            system_prompt=system_prompt,
            messages=llm_messages,
            model=self._settings.assistant_model,
            temperature=0.0,
        )
        if completion.can_answer and completion.content:
            self._record_event(db, "chat_answered", project.id, {"step_id": body.step_id})
            return AssistantChatResponse(
                answer=completion.content,
                can_answer=True,
                used_fallback=False,
            )

        answer = self._fallback_text(runtime.prompt, "idk", body.lang)
        self._record_event(db, "chat_fallback", project.id, {"step_id": body.step_id})
        return AssistantChatResponse(answer=answer, can_answer=False, used_fallback=True)

    def _load_runtime_config(self, db: Session) -> AssistantRuntimeConfig:
        now = time.time()
        ttl = max(1, self._settings.assistant_config_cache_seconds)
        if self._config_cache is not None and (now - self._config_cached_at) < ttl:
            return self._config_cache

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

        entries = (
            db.query(AssistantFaqEntry)
            .filter(AssistantFaqEntry.enabled.is_(True))
            .order_by(AssistantFaqEntry.sort_order.asc(), AssistantFaqEntry.entry_key.asc())
            .all()
        )
        runtime = AssistantRuntimeConfig(prompt=prompt, entries=entries)
        self._config_cache = runtime
        self._config_cached_at = now
        return runtime

    def invalidate_config_cache(self) -> None:
        self._config_cache = None
        self._config_cached_at = 0.0

    def _answer_from_exact_faq(
        self,
        *,
        runtime: AssistantRuntimeConfig,
        step_id: str,
        lang: str,
        user_message: str,
        has_price_snapshot: bool,
    ) -> str | None:
        normalized_message = self._normalize_question(user_message)
        if not normalized_message:
            return None

        for entry in runtime.entries:
            if entry.step not in {step_id, "global"}:
                continue
            if entry.needs_project == "price_snapshot" and not has_price_snapshot:
                continue
            question = entry.q_es if lang == "es" else entry.q_en
            if self._questions_match(normalized_message, self._normalize_question(question)):
                return entry.a_es if lang == "es" else entry.a_en
        return None

    @staticmethod
    def _normalize_question(value: str) -> str:
        normalized = re.sub(r"[^\wáéíóúüñ]+", " ", value.lower(), flags=re.IGNORECASE)
        return " ".join(normalized.split())

    @staticmethod
    def _questions_match(user_question: str, faq_question: str) -> bool:
        if user_question == faq_question:
            return True
        user_tokens = set(user_question.split())
        faq_tokens = set(faq_question.split())
        return len(user_tokens) >= 3 and user_tokens.issubset(faq_tokens)

    def _build_context(
        self,
        db: Session,
        *,
        project: Project,
        runtime: AssistantRuntimeConfig,
        step_id: str,
        lang: str,
        artifacts: ArtifactService,
    ) -> str:
        sections: list[str] = [
            f"Current step: {step_id}",
            f"Project status: {project.status}",
            f"Selected security level: {project.selected_security_level or 'none'}",
        ]
        snapshot = self._latest_price_snapshot(db, project.id)
        if snapshot is not None:
            sections.append(
                "Price snapshot: "
                f"{snapshot.total_cents / 100:.2f} {snapshot.currency} "
                f"(taxes included in total_cents={snapshot.total_cents})"
            )
        else:
            sections.append("Price snapshot: not available yet")

        proposals = self._proposals.list_ready(db, project_id=project.id, artifacts=artifacts)
        if proposals.proposals:
            proposal_lines = []
            for card in proposals.proposals:
                counts = ", ".join(f"{key}={value}" for key, value in sorted(card.device_counts.items()))
                proposal_lines.append(
                    f"- {card.label} ({card.security_level}): {card.total_devices} devices; counts: {counts or 'n/a'}"
                )
            sections.append("Available proposals:\n" + "\n".join(proposal_lines))
            if project.selected_security_level:
                label = PROPOSAL_LABELS.get(project.selected_security_level, project.selected_security_level)
                sections.append(f"Selected kit label: {label}")

        screen = self._screen_context(db, project=project, step_id=step_id, lang=lang)
        if screen:
            sections.append(screen)

        faq_lines: list[str] = []
        for entry in runtime.entries:
            if entry.step not in {step_id, "global"}:
                continue
            if entry.needs_project == "price_snapshot" and snapshot is None:
                continue
            question = entry.q_es if lang == "es" else entry.q_en
            answer = entry.a_es if lang == "es" else entry.a_en
            faq_lines.append(f"[{entry.entry_key}] Q: {question}\nA: {answer}")
        if faq_lines:
            sections.append("FAQ entries:\n" + "\n\n".join(faq_lines))
        return "\n\n".join(sections)

    def _latest_review(self, db: Session, project_id: uuid.UUID) -> Review | None:
        return (
            db.query(Review)
            .filter(Review.project_id == project_id)
            .order_by(Review.updated_at.desc(), Review.created_at.desc())
            .first()
        )

    def _screen_context(self, db: Session, *, project: Project, step_id: str, lang: str) -> str:
        review = self._latest_review(db, project.id)
        if review is None:
            return ""

        validation = review.validation_json or {}
        blocking = [
            message
            for item in validation.get("blocking_errors", [])
            if (message := str(item).strip()) and self._validation_visible_on_step(message, step_id)
        ]
        warnings = [str(item) for item in validation.get("warnings", []) if str(item).strip()]
        failing = [
            item
            for item in validation.get("checklist", [])
            if isinstance(item, dict)
            and not item.get("ok", True)
            and self._validation_visible_on_step(str(item.get("id", "")), step_id)
        ]
        error_cells = validation.get("error_cells", []) or []

        lines: list[str] = []
        lines.append(
            "Main entry marker: "
            + ("placed" if review.main_entry_json else "not placed yet")
        )
        lines.append(
            "Alarm panel location: "
            + ("placed" if (review.alarm_panel_location_json or review.electric_board_json) else "not placed yet")
        )
        if blocking:
            lines.append("Blocking problems currently shown on screen:")
            lines.extend(f"  - {message}" for message in blocking)
        if failing:
            lines.append("Failing checks currently shown on screen:")
            for item in failing:
                label = str(item.get("label", "")).strip()
                detail = str(item.get("detail") or "").strip()
                lines.append(f"  - {label}{f' — {detail}' if detail else ''}")
        if warnings:
            lines.append("Warnings currently shown on screen:")
            lines.extend(f"  - {message}" for message in warnings)
        if error_cells:
            lines.append(f"Cells flagged in red (row,col) to fix: {error_cells[:20]}")

        if not blocking and not failing and not warnings:
            lines.append("No blocking problems or warnings are currently shown on screen.")

        lines.append("")
        lines.append(self._remediation_glossary(lang))

        header = (
            "CURRENT SCREEN STATE (live wizard validation for this project; "
            "use it to answer questions about errors or warnings the customer sees right now):"
        )
        return header + "\n" + "\n".join(lines)

    @classmethod
    def _validation_visible_on_step(cls, value: str, step_id: str) -> bool:
        if step_id == "plan-validation":
            return not cls._is_room_name_validation(value) and not cls._is_marker_validation(value)
        if step_id == "room-naming":
            return cls._is_room_name_validation(value)
        if step_id == "main-entry":
            return cls._is_main_entry_validation(value)
        if step_id in {"alarm-panel-location", "electric-board"}:
            return cls._is_alarm_panel_validation(value)
        return True

    @staticmethod
    def _is_room_name_validation(value: str) -> bool:
        return value.startswith("room_names") or value.startswith("Room name is required") or value.startswith(
            "Duplicate room name"
        )

    @staticmethod
    def _is_marker_validation(value: str) -> bool:
        return AssistantService._is_main_entry_validation(value) or AssistantService._is_alarm_panel_validation(value)

    @staticmethod
    def _is_main_entry_validation(value: str) -> bool:
        return value in {"marker_main", "main_door_cell", "main_entry_exterior"} or value.startswith("main_entry")

    @staticmethod
    def _is_alarm_panel_validation(value: str) -> bool:
        return value in {"marker_board", "board_interior"} or value.startswith("electric_board")

    @staticmethod
    def _remediation_glossary(lang: str) -> str:
        if lang == "es":
            return (
                "Guía para explicar y resolver problemas frecuentes del plano:\n"
                "- Zonas exteriores dentro de una habitación: hay celdas marcadas como 'exterior/afuera' "
                "rodeadas por una habitación. Indicá al cliente que pinte esas celdas como interior "
                "(o como pared si corresponde) usando las herramientas de edición del plano.\n"
                "- Aberturas (puertas/ventanas) muy cortas o mal cerradas: revisar que puertas y ventanas "
                "tengan el ancho correcto y estén sobre una pared; corregir pintando los tipos de celda.\n"
                "- Nombres de habitación faltantes o duplicados: cada habitación requerida necesita un nombre "
                "único; completá o cambiá el nombre en el paso de nombres de habitación.\n"
                "- Entrada principal sin marcar: marcá la puerta de acceso que se usa normalmente sobre el plano.\n"
                "- Ubicación del panel de alarma faltante o inválida: marcá un punto interior accesible "
                "(no sobre pared ni exterior) para el panel."
            )
        return (
            "Guidance to explain and fix common floorplan problems:\n"
            "- Exterior zones inside a room: some cells marked 'exterior/outside' are surrounded by a room. "
            "Tell the customer to paint those cells as interior (or wall if appropriate) using the plan editing tools.\n"
            "- Openings (doors/windows) too short or not closed: check that doors and windows have the right width "
            "and sit on a wall; fix by repainting the cell types.\n"
            "- Missing or duplicate room names: every required room needs a unique name; complete or change it "
            "in the room naming step.\n"
            "- Main entry not marked: mark the entrance door normally used on the plan.\n"
            "- Alarm panel location missing or invalid: mark an accessible interior point (not on a wall or outside) "
            "for the panel."
        )

    def _latest_price_snapshot(self, db: Session, project_id: uuid.UUID) -> KitPriceSnapshot | None:
        return (
            db.query(KitPriceSnapshot)
            .filter(KitPriceSnapshot.project_id == project_id)
            .order_by(KitPriceSnapshot.created_at.desc())
            .first()
        )

    @staticmethod
    def _is_price_question(message: str) -> bool:
        return any(pattern.search(message) for pattern in _PRICE_PATTERNS)

    @staticmethod
    def _fallback_text(prompt: AssistantPrompt, kind: str, lang: str) -> str:
        if kind == "no_price":
            return prompt.fallback_no_price_es if lang == "es" else prompt.fallback_no_price_en
        if kind == "out_of_scope":
            return prompt.fallback_out_of_scope_es if lang == "es" else prompt.fallback_out_of_scope_en
        return prompt.fallback_idk_es if lang == "es" else prompt.fallback_idk_en

    def _get_rate_limiter(self) -> InMemoryRateLimiter:
        if self._rate_limiter is None:
            self._rate_limiter = InMemoryRateLimiter(
                limit_per_hour=max(1, self._settings.assistant_rate_limit_per_hour),
            )
        return self._rate_limiter

    def _record_event(self, db: Session, event_name: str, project_id: uuid.UUID, properties: dict[str, str]) -> None:
        if self._events is None:
            return
        self._events.record(db, event_name=event_name, project_id=project_id, properties=properties)
