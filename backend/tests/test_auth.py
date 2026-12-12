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
from app.models.entities import Device, Farm, Plot, User  # noqa: E402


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
        db.add(
            Plot(
                id="PLOT-001",
                farm_id="FARM-001",
                name="North Paddy",
                boundary_coordinates=[[[80.647, 16.506], [80.648, 16.506], [80.648, 16.507], [80.647, 16.507], [80.647, 16.506]]],
                centroid_lat=16.5065,
                centroid_lon=80.6475,
                area_hectares=1.0,
                area_acres=2.47,
            )
        )
        db.commit()

    def override_get_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        test_client._session_factory = TestingSession  # type: ignore[attr-defined]
        yield test_client
    app.dependency_overrides.clear()


def test_user_cannot_access_admin_site(client: TestClient):
    # Hardcoded '1234' without requesting live OTP must be rejected
    bad_resp = client.post(
        "/api/auth/user/login",
        json={"phone": "+919876543210", "otp": "1234", "language": "en"},
    )
    assert bad_resp.status_code == 401

    otp_resp = client.post("/api/auth/user/request-otp", json={"phone": "+919876543210"})
    assert otp_resp.status_code == 200
    live_otp = otp_resp.json()["dev_otp"]
    assert live_otp is not None and len(live_otp) == 6

    user_resp = client.post(
        "/api/auth/user/login",
        json={"name": "Nishanth", "phone": "+919876543210", "otp": live_otp, "language": "en"},
    )
    assert user_resp.status_code == 200
    user_data = user_resp.json()
    assert user_data["role"] == "user"
    assert user_data["display_name"] == "Nishanth"
    assert user_data["robot_id"] == "ROV-NISHANTH"
    assert user_data["setup_done"] is False
    user_token = user_data["access_token"]

    # Save user's plot & rover setup
    setup_resp = client.post(
        "/api/auth/user/setup",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"plot_id": "PLOT-001", "robot_id": "ROV-NISHANTH"},
    )
    assert setup_resp.status_code == 200

    # Same user logs in again -> retrieves plot & rover and skips Page 2 (setup_done=True)
    otp2 = client.post("/api/auth/user/request-otp", json={"phone": "+919876543210"}).json()["dev_otp"]
    relogin = client.post(
        "/api/auth/user/login",
        json={"name": "Nishanth", "phone": "+919876543210", "otp": otp2, "language": "en"},
    )
    assert relogin.status_code == 200
    re_data = relogin.json()
    assert re_data["setup_done"] is True
    assert re_data["configured_plot_id"] == "PLOT-001"
    assert re_data["robot_id"] == "ROV-NISHANTH"

    # Lookup by 10-digit phone (without +91) retrieves Page 2 plot & rover info
    lookup = client.get("/api/auth/user/lookup", params={"phone": "9876543210"})
    assert lookup.status_code == 200
    lk = lookup.json()
    assert lk["found"] is True
    assert lk["setup_done"] is True
    assert lk["configured_plot_id"] == "PLOT-001"
    assert lk["rover_id"] == "ROV-NISHANTH"
    assert lk["plot"]["name"] == "North Paddy"

    # User token is blocked (403 Forbidden) from Admin endpoints
    blocked_get = client.get(
        "/api/admin/robot-connection",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert blocked_get.status_code == 403

    blocked_post = client.post(
        "/api/admin/connect-robot",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"robot_id": "ROV-001", "app_id": "APP-001", "plot_id": "PLOT-001"},
    )
    assert blocked_post.status_code == 403


def test_admin_login_connects_robot_id_and_app_id(client: TestClient):
    # Wrong passcode rejected
    bad = client.post(
        "/api/auth/admin/login",
        json={"admin_id": "ADMIN-01", "passcode": "wrong", "robot_id": "ROV-99", "app_id": "AGRI-APP-01"},
    )
    assert bad.status_code == 401

    # Valid admin login connects robot_id + app_id
    ok = client.post(
        "/api/auth/admin/login",
        json={"admin_id": "ADMIN-01", "passcode": "admin123", "robot_id": "ROV-99", "app_id": "AGRI-APP-01"},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["role"] == "admin"
    assert data["robot_id"] == "ROV-99"
    assert data["app_id"] == "AGRI-APP-01"
    assert data["robot_connected"] is True

    # Admin token can read and update connected robot
    conn = client.get(
        "/api/admin/robot-connection",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert conn.status_code == 200
    assert conn.json()["robot_id"] == "ROV-99"
    assert conn.json()["app_id"] == "AGRI-APP-01"

    with client._session_factory() as db:  # type: ignore[attr-defined]
        dev = db.query(Device).filter(Device.id == "ROV-99").first()
        assert dev is not None
        assert dev.status == "online"
