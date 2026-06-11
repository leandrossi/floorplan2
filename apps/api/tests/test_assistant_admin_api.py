from __future__ import annotations

ADMIN_HEADERS = {"X-Admin-Token": "dev-admin-token"}


def test_admin_can_load_assistant_config(client) -> None:
    response = client.get("/api/admin/assistant", headers=ADMIN_HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["prompt"]["system_prompt"]
    assert len(body["entries"]) >= 10


def test_admin_assistant_requires_auth(client) -> None:
    assert client.get("/api/admin/assistant").status_code == 401


def test_admin_can_create_faq_entry(client) -> None:
    response = client.post(
        "/api/admin/assistant/faq-entries",
        headers=ADMIN_HEADERS,
        json={
            "entry_key": "ZZ-99",
            "step": "upload",
            "scope": "proceso",
            "q_es": "Pregunta de prueba",
            "q_en": "Test question",
            "a_es": "Respuesta de prueba",
            "a_en": "Test answer",
            "enabled": True,
            "sort_order": 999,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["entry_key"] == "ZZ-99"

    config = client.get("/api/admin/assistant", headers=ADMIN_HEADERS).json()
    assert any(entry["entry_key"] == "ZZ-99" for entry in config["entries"])
