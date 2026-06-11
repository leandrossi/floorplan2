from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from sqlalchemy.orm import Session

from app.db.models.assistant import AssistantFaqEntry, AssistantPrompt

SEED_PATH = Path(__file__).resolve().parents[1] / "data" / "assistant_faq_seed.yaml"


def load_seed_payload() -> dict[str, Any]:
    with SEED_PATH.open(encoding="utf-8") as handle:
        payload = yaml.safe_load(handle)
    if not isinstance(payload, dict):
        raise ValueError("Assistant seed file must contain a mapping.")
    return payload


def seed_assistant_config(db: Session, *, actor_identifier: str = "system") -> None:
    if db.query(AssistantPrompt).count():
        return

    payload = load_seed_payload()
    fallbacks = payload.get("fallbacks", {})
    prompt = AssistantPrompt(
        version=1,
        system_prompt=str(payload.get("system_prompt", "")).strip(),
        fallback_idk_es=str(fallbacks.get("idk_es", "")).strip(),
        fallback_idk_en=str(fallbacks.get("idk_en", "")).strip(),
        fallback_no_price_es=str(fallbacks.get("no_price_es", "")).strip(),
        fallback_no_price_en=str(fallbacks.get("no_price_en", "")).strip(),
        fallback_out_of_scope_es=str(fallbacks.get("out_of_scope_es", "")).strip(),
        fallback_out_of_scope_en=str(fallbacks.get("out_of_scope_en", "")).strip(),
        is_active=True,
        created_by=actor_identifier,
    )
    db.add(prompt)

    entries = payload.get("entries", [])
    if not isinstance(entries, list):
        raise ValueError("Assistant seed entries must be a list.")
    for row in entries:
        if not isinstance(row, dict):
            continue
        db.add(
            AssistantFaqEntry(
                entry_key=str(row["entry_key"]),
                step=str(row["step"]),
                scope=str(row["scope"]),
                needs_project=row.get("needs_project"),
                q_es=str(row["q_es"]),
                q_en=str(row["q_en"]),
                a_es=str(row["a_es"]),
                a_en=str(row["a_en"]),
                enabled=True,
                sort_order=int(row.get("sort_order", 0)),
                updated_by=actor_identifier,
            )
        )
    db.flush()
