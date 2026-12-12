from datetime import datetime, timedelta, timezone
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
from app.models.entities import Farm, LabSoilTest, User  # noqa: E402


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
        test_client._session_factory = TestingSession  # type: ignore[attr-defined]
        yield test_client
    app.dependency_overrides.clear()


def _create_plot(client: TestClient) -> str:
    resp = client.post(
        "/api/plots",
        json={
            "farm_id": "FARM-001",
            "name": "East Tomato",
            "coordinates": [[80.649123, 16.506123], [80.650123, 16.506123], [80.650123, 16.507123], [80.649123, 16.507123]],
            "current_crop": "Tomato",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_f12_fertilizer_plan_with_stale_lab_warning(client: TestClient):
    plot_id = _create_plot(client)
    with client._session_factory() as db:  # type: ignore[attr-defined]
        db.add(
            LabSoilTest(
                plot_id=plot_id,
                tested_at=datetime.now(timezone.utc) - timedelta(days=400),
                nitrogen=180.0,
                phosphorus=22.0,
                potassium=140.0,
                source="manual",
            )
        )
        db.commit()

    plan = client.get(f"/api/plots/{plot_id}/advice/fertilizer").json()
    assert len(plan["schedule"]) == 3
    assert plan["stale_warning"] is not None
    assert "NPK" in plan["npk_accuracy_warning"]
    assert "Advisory." in plan["disclaimer"]


def test_f14_anonymized_outbreak_clusters(client: TestClient):
    plot_id = _create_plot(client)
    # Create 2 diseased observations and 1 healthy observation
    client.post(
        "/api/observations",
        json={
            "plot_id": plot_id,
            "predicted_label": "Tomato___Early_blight",
            "confidence": 0.90,
            "latitude": 16.506432,
            "longitude": 80.649543,
        },
    )
    client.post(
        "/api/observations",
        json={
            "plot_id": plot_id,
            "predicted_label": "Tomato___Early_blight",
            "confidence": 0.85,
            "latitude": 16.506999,
            "longitude": 80.649111,
        },
    )
    client.post(
        "/api/observations",
        json={"plot_id": plot_id, "predicted_label": "Tomato___healthy", "confidence": 0.95},
    )

    clusters = client.get("/api/outbreaks").json()
    assert len(clusters) == 1
    assert clusters[0]["pest_label"] == "Tomato___Early_blight"
    assert clusters[0]["report_count"] == 2
    # Coarsened to 2 decimal places (~1 km) and contains no farmer name or plot_id (G7, N8)
    assert clusters[0]["area_lat"] == 16.51
    assert clusters[0]["area_lon"] == 80.65
    assert "plot_id" not in clusters[0]
    assert "farmer" not in clusters[0]


def test_f19_farm_diary_and_profit_summary(client: TestClient):
    plot_id = _create_plot(client)
    client.post(
        f"/api/plots/{plot_id}/expenses",
        json={"category": "seed", "amount": 2500.0, "entry_date": "2026-12-01", "note": "Hybrid seeds"},
    )
    client.post(
        f"/api/plots/{plot_id}/expenses",
        json={"category": "labour", "amount": 1500.0, "entry_date": "2026-12-05", "note": "Transplanting"},
    )
    client.post(
        f"/api/plots/{plot_id}/expenses",
        json={"category": "sale", "amount": 9000.0, "entry_date": "2026-12-10", "note": "First harvest"},
    )

    diary = client.get(f"/api/plots/{plot_id}/expenses").json()
    assert diary["total_expenses"] == 4000.0
    assert diary["total_sales"] == 9000.0
    assert diary["net_profit"] == 5000.0
    assert len(diary["entries"]) == 3
