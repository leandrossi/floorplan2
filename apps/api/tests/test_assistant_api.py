from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.adapters.llm.base import LlmAdapter, LlmCompletion, LlmMessage
from app.deps import get_assistant_service, get_llm_adapter
from app.main import app
from app.services.assistant_service import AssistantService


class FakeLlmAdapter(LlmAdapter):
    def complete(
        self,
        *,
        system_prompt: str,
        messages: list[LlmMessage],
        model: str,
        temperature: float = 0.0,
    ) -> LlmCompletion:
        last = messages[-1].content.lower()
        if "pdf" in last:
            return LlmCompletion(
                can_answer=True,
                content="Aceptamos PNG, JPG y PDF.",
            )
        return LlmCompletion(can_answer=False, content="")


@pytest.fixture
def assistant_client(client: TestClient) -> TestClient:
    service = AssistantService(llm=FakeLlmAdapter())

    def override_llm():
        return FakeLlmAdapter()

    def override_service():
        return service

    app.dependency_overrides[get_llm_adapter] = override_llm
    app.dependency_overrides[get_assistant_service] = override_service
    yield client
    app.dependency_overrides.pop(get_llm_adapter, None)
    app.dependency_overrides.pop(get_assistant_service, None)


def test_assistant_answers_from_context(assistant_client: TestClient) -> None:
    project_id = assistant_client.post("/api/projects", json={"entry_context": "self_serve"}).json()["project_id"]
    response = assistant_client.post(
        f"/api/projects/{project_id}/assistant/messages",
        headers={"X-Entry-Context": "self_serve"},
        json={
            "step_id": "upload",
            "lang": "es",
            "messages": [{"role": "user", "content": "¿Puedo subir un PDF?"}],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["can_answer"] is True
    assert "PDF" in body["answer"]


def test_assistant_price_fallback_without_snapshot(assistant_client: TestClient) -> None:
    project_id = assistant_client.post("/api/projects", json={"entry_context": "self_serve"}).json()["project_id"]
    response = assistant_client.post(
        f"/api/projects/{project_id}/assistant/messages",
        headers={"X-Entry-Context": "self_serve"},
        json={
            "step_id": "upload",
            "lang": "es",
            "messages": [{"role": "user", "content": "¿Cuánto cuesta?"}],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["can_answer"] is False
    assert body["used_fallback"] is True
    assert "precio" in body["answer"].lower()


def test_assistant_answers_exact_faq_without_llm(client: TestClient) -> None:
    service = AssistantService(llm=None)

    def override_service():
        return service

    app.dependency_overrides[get_assistant_service] = override_service
    try:
        project_id = client.post("/api/projects", json={"entry_context": "self_serve"}).json()["project_id"]
        response = client.post(
            f"/api/projects/{project_id}/assistant/messages",
            headers={"X-Entry-Context": "self_serve"},
            json={
                "step_id": "plan-validation",
                "lang": "en",
                "messages": [{"role": "user", "content": "What am I validating?"}],
            },
        )
    finally:
        app.dependency_overrides.pop(get_assistant_service, None)

    assert response.status_code == 200
    body = response.json()
    assert body["can_answer"] is True
    assert body["used_fallback"] is False
    assert "walls" in body["answer"].lower()


def test_assistant_rejects_assisted_sales_project(assistant_client: TestClient) -> None:
    created = assistant_client.post(
        "/api/sales/projects",
        headers={"X-Actor-Role": "sales", "X-Actor-Email": "seller@example.test"},
        json={
            "customer": {"full_name": "Ada Lovelace", "email": "ada@example.test"},
            "property": {"address_line1": "Rua Teste 123", "city": "Lisbon", "country": "PT"},
        },
    )
    assert created.status_code == 201
    project_id = created.json()["project_id"]
    response = assistant_client.post(
        f"/api/projects/{project_id}/assistant/messages",
        headers={"X-Entry-Context": "assisted_sales", "X-Actor-Role": "sales", "X-Actor-Email": "seller@example.test"},
        json={
            "step_id": "upload",
            "lang": "es",
            "messages": [{"role": "user", "content": "Hola"}],
        },
    )
    assert response.status_code == 403


def test_screen_context_includes_live_validation() -> None:
    from types import SimpleNamespace

    service = AssistantService(llm=FakeLlmAdapter())
    review = SimpleNamespace(
        validation_json={
            "blocking_errors": ["Exterior cells detected inside a room."],
            "warnings": ["Opening looks too short."],
            "checklist": [
                {
                    "id": "room_names_required",
                    "label": "Room names",
                    "ok": False,
                    "detail": "Kitchen is missing a name.",
                },
                {"id": "marker_board", "label": "Panel location", "ok": False, "detail": "Panel is required."},
            ],
            "error_cells": [[3, 4], [3, 5]],
        },
        main_entry_json=None,
        alarm_panel_location_json=[10, 12],
        electric_board_json=None,
    )
    service._latest_review = lambda db, project_id: review  # type: ignore[assignment]
    project = SimpleNamespace(id="p1")

    context = service._screen_context(None, project=project, step_id="room-naming", lang="es")

    assert "Exterior cells detected inside a room." not in context
    assert "Kitchen is missing a name." in context
    assert "Zonas exteriores dentro de una habitación" in context


def test_plan_check_context_excludes_hidden_room_and_marker_validation() -> None:
    from types import SimpleNamespace

    service = AssistantService(llm=FakeLlmAdapter())
    review = SimpleNamespace(
        validation_json={
            "blocking_errors": [
                "Exterior cells detected inside a room.",
                "Room name is required for room_1.",
                "main_entry marker is required.",
                "electric_board marker is required.",
            ],
            "warnings": [],
            "checklist": [
                {"id": "room_names_required", "label": "Room names", "ok": False, "detail": "1 room name missing."},
                {"id": "marker_main", "label": "Main entry", "ok": False, "detail": "Main door required."},
                {"id": "marker_board", "label": "Panel", "ok": False, "detail": "Panel required."},
                {"id": "plan_topology", "label": "Detected plan topology", "ok": False, "detail": "Exterior in room."},
            ],
            "error_cells": [[3, 4]],
        },
        main_entry_json=None,
        alarm_panel_location_json=None,
        electric_board_json=None,
    )
    service._latest_review = lambda db, project_id: review  # type: ignore[assignment]
    project = SimpleNamespace(id="p1")

    context = service._screen_context(None, project=project, step_id="plan-validation", lang="en")

    assert "Exterior cells detected inside a room." in context
    assert "Exterior in room." in context
    assert "Room name is required" not in context
    assert "room name missing" not in context
    assert "main_entry marker is required" not in context
    assert "electric_board marker is required" not in context
    assert "Main door required" not in context
    assert "Panel required" not in context


def test_screen_context_empty_without_review() -> None:
    service = AssistantService(llm=FakeLlmAdapter())
    service._latest_review = lambda db, project_id: None  # type: ignore[assignment]
    from types import SimpleNamespace

    assert service._screen_context(None, project=SimpleNamespace(id="p1"), step_id="plan-validation", lang="en") == ""


def test_upload_rejects_file_over_20mb(client: TestClient) -> None:
    project_id = client.post("/api/projects", json={}).json()["project_id"]
    oversized = b"x" * (20 * 1024 * 1024 + 1)
    response = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.png", oversized, "image/png")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["validation_status"] == "invalid"
    assert "20 MB" in body["validation_error"]
