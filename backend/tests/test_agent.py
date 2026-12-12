from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.entities import Farm, User  # noqa: E402


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        db.add(User(id="USER-001", name="Ramesh", phone="+919876543210"))
        db.add(Farm(id="FARM-001", user_id="USER-001", name="Demo Farm", location_name="Vijayawada"))
        db.commit()

    def override_get_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_agri_agent_brief_leaf_scan_and_ask(client: TestClient):
    created = client.post(
        "/api/plots",
        json={
            "farm_id": "FARM-001",
            "name": "North Paddy Field",
            "coordinates": [[80.6470, 16.5060], [80.6485, 16.5060], [80.6485, 16.5072], [80.6470, 16.5072]],
            "soil_type": "clay_loam",
            "irrigation_source": "canal",
            "current_crop": "Rice",
        },
    )
    assert created.status_code == 201
    plot_id = created.json()["id"]

    # 1. Agent brief (plain rover summary + market & yield prediction)
    brief_resp = client.get(f"/api/plots/{plot_id}/agent/brief")
    assert brief_resp.status_code == 200
    brief = brief_resp.json()
    assert "plain_language_summary" in brief and len(brief["plain_language_summary"]) > 10
    assert brief["market_forecast"]["current_rate"] > 0
    assert brief["market_forecast"]["predicted_yield_price"] > 0

    # 2. Rover leaf photo capture + early-stage medication & fertilizer
    scan_resp = client.post(
        f"/api/plots/{plot_id}/agent/rover-leaf-scan",
        json={"robot_id": "ROV-AGRI-001"},
    )
    assert scan_resp.status_code == 200
    scan = scan_resp.json()
    assert scan["has_scan"] is True
    assert len(scan["medications"]) >= 1
    assert len(scan["recommended_fertilizer"]) > 10

    # 3. Ask the agent in plain language
    ask_resp = client.post(
        f"/api/plots/{plot_id}/agent/ask",
        json={"question": "What is the predicted yield price and leaf medication?"},
    )
    assert ask_resp.status_code == 200
    ans = ask_resp.json()["answer"]
    assert "quintal" in ans
    assert "Medication:" in ans
