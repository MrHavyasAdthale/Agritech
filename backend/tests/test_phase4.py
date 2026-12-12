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
from app.models.entities import Farm, Season, User  # noqa: E402
from app.services.spatial import is_point_inside_plot  # noqa: E402
from simulators.rover_simulator import hidden_field_reading  # noqa: E402

PLOT_COORDS = [[80.6470, 16.5060], [80.6485, 16.5060], [80.6485, 16.5072], [80.6470, 16.5072]]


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


def _create_rice_plot(client: TestClient) -> str:
    resp = client.post(
        "/api/plots",
        json={
            "farm_id": "FARM-001",
            "name": "North Paddy",
            "coordinates": PLOT_COORDS,
            "current_crop": "Rice",
        },
    )
    assert resp.status_code == 201
    plot_id = resp.json()["id"]
    with client._session_factory() as db:  # type: ignore[attr-defined]
        db.add(Season(plot_id=plot_id, crop="Rice", variety="BPT", sowing_date="2026-06-15"))
        db.commit()
    return plot_id


def test_f9_f10_crops_and_f11_market_prices(client: TestClient):
    plot_id = _create_rice_plot(client)
    crops = client.get(f"/api/plots/{plot_id}/crops").json()
    assert len(crops["seasons"]) == 1
    assert any(s["crop"] == "Groundnut" for s in crops["rotation_suggestions"])
    assert crops["recommendations"][0]["total_score"] >= crops["recommendations"][-1]["total_score"]
    assert "Advisory." in crops["disclaimer"]

    market = client.get("/api/market/prices?commodity=Tomato").json()
    assert market["estimate_label"] == "Estimate"
    assert market["estimate_low"] < market["estimate_likely"] < market["estimate_high"]
    assert len(market["prices"]) >= 5


def test_f20_rover_mission_geofence_battery_and_f21_soil_map(client: TestClient):
    plot_id = _create_rice_plot(client)

    # Plan zigzag mission and verify all sample points fall inside plot polygon
    mission = client.post(
        f"/api/plots/{plot_id}/missions",
        json={"sampling_pattern": "zigzag", "point_spacing_m": 45.0},
    ).json()
    assert mission["is_simulated"] is True
    assert len(mission["sample_points"]) >= 4
    for pt in mission["sample_points"]:
        assert is_point_inside_plot(PLOT_COORDS, pt["latitude"], pt["longitude"])

    mission_id = mission["id"]
    client.post(f"/api/missions/{mission_id}/command", json={"command": "start"})

    # Sample all points
    base_lat = mission["sample_points"][0]["latitude"]
    base_lon = mission["sample_points"][0]["longitude"]
    for pt in mission["sample_points"]:
        reading = hidden_field_reading(pt["latitude"], pt["longitude"], base_lat, base_lon)
        res = client.post(
            f"/api/missions/{mission_id}/telemetry",
            json={
                "device_id": mission["device_id"],
                "latitude": pt["latitude"],
                "longitude": pt["longitude"],
                "battery": 80,
                "sample_point_id": pt["id"],
                **reading,
            },
        ).json()
    assert res["status"] == "completed"

    # F21: IDW soil variability map
    soil_map = client.get(f"/api/plots/{plot_id}/soil-map?parameter=soil_moisture").json()
    assert soil_map["label"] == "Estimated between sample points"
    assert soil_map["sample_count"] == len(mission["sample_points"])
    assert len(soil_map["cells"]) > 0
    for cell in soil_map["cells"]:
        assert is_point_inside_plot(PLOT_COORDS, cell["latitude"], cell["longitude"])


def test_g10_rover_safety_geofence_low_battery_and_estop(client: TestClient):
    plot_id = _create_rice_plot(client)
    m1 = client.post(f"/api/plots/{plot_id}/missions", json={"sampling_pattern": "grid", "point_spacing_m": 50.0}).json()
    client.post(f"/api/missions/{m1['id']}/command", json={"command": "start"})

    # Geofence breach pauses mission
    breach = client.post(
        f"/api/missions/{m1['id']}/telemetry",
        json={"device_id": m1["device_id"], "latitude": 16.6000, "longitude": 80.7000, "battery": 80},
    ).json()
    assert breach["status"] == "paused"

    # Low battery (< 20%) triggers return_to_dock & skips pending points
    client.post(f"/api/missions/{m1['id']}/command", json={"command": "resume"})
    pt0 = m1["sample_points"][0]
    low_bat = client.post(
        f"/api/missions/{m1['id']}/telemetry",
        json={"device_id": m1["device_id"], "latitude": pt0["latitude"], "longitude": pt0["longitude"], "battery": 15},
    ).json()
    assert low_bat["status"] == "returning"
    assert all(p["skip_reason"] == "low_battery" for p in low_bat["sample_points"])

    # Emergency stop aborts mission immediately
    estop = client.post(f"/api/missions/{m1['id']}/command", json={"command": "emergency_stop"}).json()
    assert estop["status"] == "aborted"


def test_virtual_rover_arena_page(client: TestClient):
    root = client.get("/", follow_redirects=False)
    assert root.status_code == 307
    assert root.headers["location"] == "/demo/rover"

    fav = client.get("/favicon.ico")
    assert fav.status_code == 204

    resp = client.get("/demo/rover")
    assert resp.status_code == 200
    assert "AgriSense Virtual Rover Arena" in resp.text

    for ui_path in ("/ui", "/ui/home", "/ui/demo_control", "/ui/admin_console", "/ui/agronomist"):
        ui_resp = client.get(ui_path)
        assert ui_resp.status_code == 200

    # Wokwi bridge ingest & latest
    ing = client.post(
        "/api/wokwi/ingest",
        json={
            "device_id": "ROV-AGRI-001",
            "plot_id": "PLOT-001",
            "soil_moisture": 44.5,
            "soil_temp": 24.8,
            "ph": 6.7,
            "air_temp": 29.0,
            "humidity": 63.0,
            "light_pct": 25,
            "battery": 88,
            "status": "running",
        },
    )
    assert ing.status_code == 200
    latest = client.get("/api/wokwi/latest").json()
    assert latest["connected"] is True
    assert latest["data"]["soil_moisture"] == 44.5

    # Run simulated robot with custom Robot ID across the plot using Wokwi baseline
    plot_id = _create_rice_plot(client)
    run_res = client.post(
        f"/api/plots/{plot_id}/missions/run-simulated",
        json={"robot_id": "MY-ROVER-77", "sampling_pattern": "zigzag", "point_spacing_m": 45.0},
    )
    assert run_res.status_code == 200
    data = run_res.json()
    assert data["mission"]["device_id"] == "MY-ROVER-77"
    assert data["mission"]["status"] == "completed"
    assert data["wokwi_connected"] is True
    assert len(data["point_outputs"]) >= 4
    assert data["soil_map_cells"] > 0
