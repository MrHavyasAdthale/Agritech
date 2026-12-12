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
from app.models.entities import Alert, Device, Farm, SensorReading, User  # noqa: E402
from app.services import weather as weather_service  # noqa: E402


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch):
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

    monkeypatch.setattr(
        weather_service,
        "_fetch_open_meteo",
        lambda lat, lon: (
            {"temperature_2m": 30.0, "relative_humidity_2m": 55.0, "precipitation": 0.0, "wind_speed_10m": 8.0},
            [
                {"date": "2026-12-11", "temp_max": 32.0, "temp_min": 22.0, "precipitation_mm": 0.0, "weather_code": 1},
                {"date": "2026-12-12", "temp_max": 32.0, "temp_min": 22.0, "precipitation_mm": 0.0, "weather_code": 1},
            ],
        ),
    )

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        test_client._session_factory = TestingSession  # type: ignore[attr-defined]
        yield test_client
    app.dependency_overrides.clear()


def _create_tomato_plot(client: TestClient) -> str:
    resp = client.post(
        "/api/plots",
        json={
            "farm_id": "FARM-001",
            "name": "East Tomato",
            "coordinates": [[80.649, 16.506], [80.650, 16.506], [80.650, 16.507], [80.649, 16.507]],
            "current_crop": "Tomato",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_f5_irrigation_advice_and_stale_warning(client: TestClient):
    plot_id = _create_tomato_plot(client)

    # Dry spell -> Irrigate today with Why? and G2 disclaimer
    res = client.post("/api/demo/scenario", json={"scenario": "dry_spell", "plot_id": plot_id})
    assert res.status_code == 200
    advice = client.get(f"/api/plots/{plot_id}/advice/irrigation").json()
    assert advice["action"] == "Irrigate today"
    assert advice["amount_mm"] > 0
    assert advice["amount_litres"] > 0
    assert "soil_moisture_pct" in advice["why"]
    assert "Advisory." in advice["disclaimer"]
    assert advice["stale_warning"] is None

    # Heavy rain -> Skip irrigation
    client.post("/api/demo/scenario", json={"scenario": "heavy_rain", "plot_id": plot_id})
    advice_rain = client.get(f"/api/plots/{plot_id}/advice/irrigation").json()
    assert advice_rain["action"] == "Skip"
    assert advice_rain["amount_mm"] == 0.0

    # Stale reading (> 6h) triggers Guardrail G3 warning
    with client._session_factory() as db:  # type: ignore[attr-defined]
        for r in db.query(SensorReading).filter(SensorReading.plot_id == plot_id).all():
            r.timestamp = datetime.now(timezone.utc) - timedelta(hours=8)
        db.commit()

    stale_advice = client.get(f"/api/plots/{plot_id}/advice/irrigation").json()
    assert stale_advice["stale_warning"] is not None


def test_f7_alerts_and_12h_deduplication(client: TestClient):
    plot_id = _create_tomato_plot(client)

    with client._session_factory() as db:  # type: ignore[attr-defined]
        db.add(Device(id="DEV-A1", plot_id=plot_id, mode="simulated", last_seen=datetime.now(timezone.utc)))
        db.commit()

    now = datetime.now(timezone.utc)
    # 1. Moisture 25% (< 30% threshold for Tomato) -> medium alert
    client.post(
        "/api/devices/DEV-A1/readings",
        json={
            "device_id": "DEV-A1",
            "plot_id": plot_id,
            "timestamp": (now - timedelta(minutes=5)).isoformat(),
            "soil_moisture": 25.0,
            "air_temp": 30.0,
            "humidity": 55.0,
        },
    )
    first_eval = client.post("/api/alerts/evaluate").json()
    assert len(first_eval) == 1
    assert first_eval[0]["alert_type"] == "irrigation_needed"
    assert first_eval[0]["severity"] == "medium"

    # 2. Second evaluation at same severity within 12h is suppressed (G8)
    second_eval = client.post("/api/alerts/evaluate").json()
    assert len(second_eval) == 0

    # 3. Moisture drops to 15% (< 20%) -> severity escalates to high -> new alert allowed
    client.post(
        "/api/devices/DEV-A1/readings",
        json={
            "device_id": "DEV-A1",
            "plot_id": plot_id,
            "timestamp": now.isoformat(),
            "soil_moisture": 15.0,
            "air_temp": 30.0,
            "humidity": 55.0,
        },
    )
    third_eval = client.post("/api/alerts/evaluate").json()
    assert len(third_eval) == 1
    assert third_eval[0]["severity"] == "high"

    # Acknowledge alert
    ack = client.post(f"/api/alerts/{third_eval[0]['id']}/acknowledge")
    assert ack.status_code == 200
    assert ack.json()["acknowledged"] is True


def test_f8_demo_scenarios_and_home_actions(client: TestClient):
    plot_id = _create_tomato_plot(client)

    for scenario in ("high_humidity", "heat_wave", "sensor_fault", "robot_offline", "reset"):
        res = client.post("/api/demo/scenario", json={"scenario": scenario, "plot_id": plot_id})
        assert res.status_code == 200

    alerts = client.get(f"/api/alerts?plot_id={plot_id}").json()
    alert_types = {a["alert_type"] for a in alerts}
    assert {"disease_risk", "heat_stress", "sensor_offline"}.issubset(alert_types)

    home = client.get("/api/home/actions").json()
    assert len(home) == 1
    assert home[0]["plot_id"] == plot_id
    assert home[0]["irrigation_action"] == "Skip"
