from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(ROOT_DIR))

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.entities import Device, Farm, LabSoilTest, User, WeatherCache  # noqa: E402
from app.services import weather as weather_service  # noqa: E402
from simulators.soil_simulator import build_payload  # noqa: E402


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


def test_f1_plot_crud_and_invalid_polygon(client: TestClient):
    # Create plot
    resp = client.post(
        "/api/plots",
        json={
            "farm_id": "FARM-001",
            "name": "Test Paddy",
            "coordinates": [[80.6470, 16.5060], [80.6485, 16.5060], [80.6485, 16.5072], [80.6470, 16.5072]],
            "current_crop": "Rice",
        },
    )
    assert resp.status_code == 201
    plot = resp.json()
    assert plot["area_hectares"] > 1.0
    assert plot["area_acres"] > plot["area_hectares"]
    plot_id = plot["id"]

    # Update plot
    upd = client.patch(f"/api/plots/{plot_id}", json={"current_crop": "Tomato"})
    assert upd.status_code == 200
    assert upd.json()["current_crop"] == "Tomato"

    # Reject self-intersecting bowtie polygon
    bad = client.post(
        "/api/plots",
        json={
            "farm_id": "FARM-001",
            "name": "Bad Bowtie",
            "coordinates": [[0.0, 0.0], [1.0, 1.0], [1.0, 0.0], [0.0, 1.0]],
        },
    )
    assert bad.status_code == 422

    # Delete plot
    dele = client.delete(f"/api/plots/{plot_id}")
    assert dele.status_code == 204


def test_f2_and_f3_live_validation_and_history(client: TestClient):
    plot = client.post(
        "/api/plots",
        json={
            "farm_id": "FARM-001",
            "name": "North Plot",
            "coordinates": [[80.647, 16.506], [80.648, 16.506], [80.648, 16.507], [80.647, 16.507]],
        },
    ).json()
    plot_id = plot["id"]

    with client._session_factory() as db:  # type: ignore[attr-defined]
        db.add(Device(id="DEV-T1", plot_id=plot_id, mode="simulated", unit_type="soil_sensor"))
        db.add(
            LabSoilTest(
                plot_id=plot_id,
                tested_at=datetime.now(timezone.utc) - timedelta(hours=2),
                nitrogen=200.0,
                ph=6.8,
                source="manual",
            )
        )
        db.commit()

    now = datetime.now(timezone.utc)
    # Valid reading
    r1 = client.post(
        "/api/devices/DEV-T1/readings",
        json={
            "device_id": "DEV-T1",
            "plot_id": plot_id,
            "timestamp": (now - timedelta(minutes=10)).isoformat(),
            "soil_moisture": 35.0,
            "soil_temp": 24.5,
            "ph": 6.8,
            "ec": 0.4,
            "air_temp": 29.0,
            "humidity": 60.0,
            "battery": 85,
            "signal": -70,
        },
    )
    assert r1.status_code == 201
    assert r1.json()["quality_flag"] == "valid"

    # Invalid reading (moisture > 100, ph > 10) -> check_sensor (G4)
    r2 = client.post(
        "/api/devices/DEV-T1/readings",
        json={
            "device_id": "DEV-T1",
            "plot_id": plot_id,
            "timestamp": now.isoformat(),
            "soil_moisture": 140.0,
            "soil_temp": 25.0,
            "ph": 12.5,
            "ec": 0.4,
            "humidity": 60.0,
        },
    )
    assert r2.status_code == 201
    body2 = r2.json()
    assert body2["quality_flag"] == "invalid"
    assert set(body2["invalid_fields"]) == {"soil_moisture", "ph"}

    live = client.get(f"/api/plots/{plot_id}/live").json()
    assert live["is_simulated"] is True
    assert live["devices"][0]["status"] == "check_sensor"
    assert live["devices"][0]["is_online"] is True

    # History excludes invalid readings and includes lab tests
    hist = client.get(f"/api/plots/{plot_id}/history?range=day").json()
    assert len(hist["series"]) == 1
    assert hist["series"][0]["soil_moisture"] == 35.0
    assert len(hist["lab_tests"]) == 1


def test_f4_weather_cache_and_fallback(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    plot = client.post(
        "/api/plots",
        json={
            "farm_id": "FARM-001",
            "name": "Weather Plot",
            "coordinates": [[80.647, 16.506], [80.648, 16.506], [80.648, 16.507], [80.647, 16.507]],
        },
    ).json()
    plot_id = plot["id"]

    # 1. Mock Open-Meteo success
    monkeypatch.setattr(
        weather_service,
        "_fetch_open_meteo",
        lambda lat, lon: (
            {"temperature_2m": 31.2, "relative_humidity_2m": 62.0, "precipitation": 0.0, "wind_speed_10m": 8.5},
            [{"date": "2026-12-11", "temp_max": 33.0, "temp_min": 22.0, "precipitation_mm": 0.0, "weather_code": 1}],
        ),
    )
    w1 = client.get(f"/api/plots/{plot_id}/weather")
    assert w1.status_code == 200
    assert w1.json()["temperature_c"] == 31.2
    assert w1.json()["is_cached_fallback"] is False

    # 2. Expire cache & simulate API failure -> graceful fallback (M10)
    with client._session_factory() as db:  # type: ignore[attr-defined]
        cache = db.query(WeatherCache).filter(WeatherCache.plot_id == plot_id).first()
        cache.fetched_at = datetime.now(timezone.utc) - timedelta(hours=3)
        db.commit()

    def _boom(lat, lon):
        raise RuntimeError("Open-Meteo unreachable")

    monkeypatch.setattr(weather_service, "_fetch_open_meteo", _boom)
    w2 = client.get(f"/api/plots/{plot_id}/weather")
    assert w2.status_code == 200
    assert w2.json()["temperature_c"] == 31.2
    assert w2.json()["is_cached_fallback"] is True


def test_soil_simulator_payload_shape():
    payload = build_payload({"device_id": "DEV-001", "plot_id": "PLOT-001", "base_moisture": 40.0}, step=3)
    assert payload["device_id"] == "DEV-001"
    assert payload["plot_id"] == "PLOT-001"
    assert 0.0 <= payload["soil_moisture"] <= 100.0
    assert 3.0 <= payload["ph"] <= 10.0
