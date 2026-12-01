import pytest
from fastapi.testclient import TestClient

from app.main import app

VALID_LEAD = {
    "name": "Laura Mendez",
    "email": "laura@northwind.io",
    "company": "Northwind Logistics",
    "message": (
        "We need to automate our quote process. We have a budget approved for this "
        "quarter and need an API integration with our ERP. Can you send a proposal?"
    ),
    "source": "referral",
    "budget": 8500,
    "timeline_days": 21,
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "leads.db"))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["llm"] is False


def test_ingest_lead_returns_scored_payload(client):
    response = client.post("/webhooks/lead", json=VALID_LEAD)
    assert response.status_code == 201
    body = response.json()
    assert body["tier"] == "hot"
    assert body["score"] >= 70
    assert body["signals"]
    assert body["llm"]["mode"] == "heuristic"


def test_lead_is_persisted_and_listed(client):
    created = client.post("/webhooks/lead", json=VALID_LEAD).json()
    listed = client.get("/leads").json()
    assert [lead["id"] for lead in listed] == [created["id"]]

    fetched = client.get(f"/leads/{created['id']}").json()
    assert fetched["email"] == VALID_LEAD["email"]

    stats = client.get("/stats").json()
    assert stats["total"] == 1
    assert stats["hot"] == 1


def test_tier_filter(client):
    client.post("/webhooks/lead", json=VALID_LEAD)
    client.post(
        "/webhooks/lead",
        json={"name": "Cold", "email": "cold@gmail.com", "message": "just looking around"},
    )
    hot = client.get("/leads?tier=hot").json()
    cold = client.get("/leads?tier=cold").json()
    assert len(hot) == 1 and hot[0]["tier"] == "hot"
    assert len(cold) == 1 and cold[0]["tier"] == "cold"


def test_invalid_payload_is_rejected(client):
    bad = dict(VALID_LEAD, email="not-an-email")
    assert client.post("/webhooks/lead", json=bad).status_code == 422


def test_unknown_lead_returns_404(client):
    assert client.get("/leads/does-not-exist").status_code == 404


def test_dashboard_renders(client):
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert "Lead Qualifier" in response.text
