from uuid import UUID

from app.db.models.catalog import PriceCatalogItem, Product
from app.db.models.proposal import Proposal
from app.db.seeds.catalog import PRODUCT_SEED_DATA, seed_catalog

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
    b"\r\n-\xdb\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _processed_project(client) -> str:
    project = client.post("/api/projects", json={"entry_context": "self_serve"}).json()
    project_id = project["project_id"]
    upload = client.post(
        f"/api/projects/{project_id}/floorplan-uploads",
        files={"file": ("plan.png", PNG_BYTES, "image/png")},
    ).json()
    run = client.post(
        f"/api/projects/{project_id}/planner-runs",
        json={"floorplan_upload_id": upload["floorplan_upload_id"]},
    ).json()
    assert run["status"] == "succeeded"
    return project_id


def _ready_proposals(client, project_id: str) -> list[dict]:
    saved = client.patch(
        f"/api/projects/{project_id}/review",
        json={
            "main_entry_json": [1, 2],
            "electric_board_json": [3, 4],
            "struct_patch_json": [],
        },
    )
    assert saved.status_code == 200
    assert client.post(f"/api/projects/{project_id}/review/approve").status_code == 200
    assert client.post(f"/api/projects/{project_id}/risk").status_code == 200
    generated = client.post(f"/api/projects/{project_id}/proposals", json={})
    assert generated.status_code == 200
    return generated.json()["proposals"]


def _selected_recommended_proposal(client) -> tuple[str, dict]:
    project_id = _processed_project(client)
    proposals = _ready_proposals(client, project_id)
    recommended = next(card for card in proposals if card["security_level"] == "recommended")
    selected = client.post(
        f"/api/projects/{project_id}/proposal-selection",
        json={"proposal_id": recommended["proposal_id"]},
    )
    assert selected.status_code == 200
    return project_id, recommended


def test_seed_catalog_creates_active_products_and_prices(db_session) -> None:
    seed_catalog(db_session)

    products = db_session.query(Product).filter(Product.active.is_(True)).all()
    prices = db_session.query(PriceCatalogItem).filter(PriceCatalogItem.active.is_(True)).all()

    assert {product.device_type for product in products} == {
        row["device_type"] for row in PRODUCT_SEED_DATA
    }
    assert len(prices) == len(products)


def test_price_snapshot_create_and_fetch(client, db_session) -> None:
    seed_catalog(db_session)
    db_session.commit()
    project_id, recommended = _selected_recommended_proposal(client)

    response = client.post(
        f"/api/projects/{project_id}/kit-price-snapshots",
        json={"proposal_id": recommended["proposal_id"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["selected_security_level"] == "recommended"
    assert body["package_label"] == "Recommended"
    assert body["currency"] == "EUR"
    assert body["subtotal_cents"] == 34600
    assert body["tax_cents"] == 0
    assert body["discount_cents"] == 0
    assert body["total_cents"] == 34600
    assert body["checkout_available"] is True
    assert {item["device_type"]: item["quantity"] for item in body["line_items"]} == {
        "keyboard": 1,
        "magnetic": 2,
        "panel": 1,
    }

    fetched = client.get(f"/api/kit-price-snapshots/{body['kit_price_snapshot_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["total_cents"] == 34600
    assert fetched.json()["line_items"] == body["line_items"]

    project = client.get(f"/api/projects/{project_id}").json()
    assert project["status"] == "priced"


def test_pricing_blocks_missing_product_mapping(client) -> None:
    project_id, recommended = _selected_recommended_proposal(client)

    response = client.post(
        f"/api/projects/{project_id}/kit-price-snapshots",
        json={"proposal_id": recommended["proposal_id"]},
    )

    assert response.status_code == 409
    assert "No active product maps planner device type" in response.json()["detail"]


def test_pricing_blocks_missing_active_price(client, db_session) -> None:
    seed_catalog(db_session)
    product = db_session.query(Product).filter(Product.device_type == "panel").one()
    db_session.query(PriceCatalogItem).filter(PriceCatalogItem.product_id == product.id).update(
        {"active": False}
    )
    db_session.commit()
    project_id, recommended = _selected_recommended_proposal(client)

    response = client.post(
        f"/api/projects/{project_id}/kit-price-snapshots",
        json={"proposal_id": recommended["proposal_id"]},
    )

    assert response.status_code == 409
    assert "No active EUR price exists" in response.json()["detail"]


def test_pricing_blocks_failed_proposal(client, db_session) -> None:
    seed_catalog(db_session)
    db_session.commit()
    project_id, recommended = _selected_recommended_proposal(client)
    proposal = db_session.get(Proposal, UUID(recommended["proposal_id"]))
    proposal.status = "failed"
    db_session.commit()

    response = client.post(
        f"/api/projects/{project_id}/kit-price-snapshots",
        json={"proposal_id": recommended["proposal_id"]},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Only ready proposals can be priced."


def test_pricing_blocks_foreign_proposal(client, db_session) -> None:
    seed_catalog(db_session)
    db_session.commit()
    _, recommended = _selected_recommended_proposal(client)
    other_project_id = _processed_project(client)

    response = client.post(
        f"/api/projects/{other_project_id}/kit-price-snapshots",
        json={"proposal_id": recommended["proposal_id"]},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Proposal not found for project."
