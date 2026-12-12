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
from app.models.entities import Device, Farm, User  # noqa: E402
from ml.export_labels import check_label_parity  # noqa: E402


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
            "name": "Tomato Plot",
            "coordinates": [[80.649, 16.506], [80.650, 16.506], [80.650, 16.507], [80.649, 16.507]],
            "current_crop": "Tomato",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_label_parity_with_offline_json():
    labels = check_label_parity()
    assert len(labels) == 5


def test_f6_observation_sync_and_low_confidence_guardrail(client: TestClient):
    plot_id = _create_plot(client)

    # High confidence -> returns sourced More details (N11)
    high = client.post(
        "/api/observations",
        json={
            "plot_id": plot_id,
            "predicted_label": "Tomato___Early_blight",
            "confidence": 0.89,
            "source": "mobile_camera",
            "mode": "real",
        },
    )
    assert high.status_code == 201
    body = high.json()
    assert body["is_uncertain"] is False
    assert body["more_details"]["source_name"]
    assert len(body["more_details"]["organic_management"]) >= 1

    # Low confidence (< 60%) -> Guardrail G1 uncertain message, no confident details
    low = client.post(
        "/api/observations",
        json={
            "plot_id": plot_id,
            "predicted_label": "Tomato___Early_blight",
            "confidence": 0.48,
        },
    )
    assert low.status_code == 201
    low_body = low.json()
    assert low_body["is_uncertain"] is True
    assert "Uncertain result" in low_body["uncertainty_message"]
    assert low_body["more_details"] is None


def test_f6_camera_simulator_image_upload_and_pest_spotted_demo(client: TestClient):
    plot_id = _create_plot(client)
    with client._session_factory() as db:  # type: ignore[attr-defined]
        db.add(Device(id="CAM-001", plot_id=plot_id, mode="simulated", unit_type="pest_camera"))
        db.commit()

    upload = client.post(
        "/api/devices/CAM-001/images",
        data={"plot_id": plot_id, "mode": "simulated"},
        files={"image": ("tomato_early_blight.jpg", b"fake-image-bytes", "image/jpeg")},
    )
    assert upload.status_code == 201
    obs = upload.json()
    assert obs["mode"] == "simulated"
    assert obs["source"] == "Robot camera (simulated)"
    assert obs["predicted_label"] == "Tomato___Early_blight"

    # Demo Control Panel "pest_spotted" also creates simulated observation + alert
    demo = client.post("/api/demo/scenario", json={"scenario": "pest_spotted", "plot_id": plot_id})
    assert demo.status_code == 200

    alerts = client.get(f"/api/alerts?plot_id={plot_id}").json()
    assert any(a["alert_type"] == "pest_detected" for a in alerts)
