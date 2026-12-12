from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, status
import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.entities import Device, Farm, Plot, User
from app.schemas.auth import AdminLoginIn, AuthSessionOut, OtpRequestIn, OtpRequestOut, RobotConnectIn, UserLoginIn, UserSetupIn

router = APIRouter(tags=["auth"])

_SESSIONS_FILE = Path(__file__).resolve().parents[2] / ".sessions_cache.json"


def _load_sessions() -> dict[str, dict]:
    try:
        if _SESSIONS_FILE.exists():
            data = json.loads(_SESSIONS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def _save_sessions(sessions: dict[str, dict]) -> None:
    try:
        _SESSIONS_FILE.write_text(json.dumps(sessions), encoding="utf-8")
    except Exception:
        pass


# Persistent session store: token -> session dict
_SESSIONS: dict[str, dict] = _load_sessions()
# Active OTP challenges: normalized phone -> {otp_hash, expires_at}
_OTP_STORE: dict[str, dict] = {}


def _normalize_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    return digits[-10:] if len(digits) >= 10 else phone.strip()


def _find_user_by_phone(db: Session, phone: str) -> User | None:
    target_norm = _normalize_phone(phone)
    matches = [u for u in db.query(User).all() if _normalize_phone(u.phone) == target_norm]
    if not matches:
        return None
    # Prefer the record that already has a configured plot or rover assigned
    matches.sort(
        key=lambda u: (
            1 if u.configured_plot_id else 0,
            1 if u.rover_id else 0,
            u.plot_count or 0,
        ),
        reverse=True,
    )
    return matches[0]


def _hash_otp(phone_key: str, otp: str) -> str:
    secret = (settings.app_secret_key or os.getenv("APP_SECRET_KEY", "agrisense-dev-secret")).encode("utf-8")
    return hmac.new(secret, f"{phone_key}:{otp}".encode("utf-8"), hashlib.sha256).hexdigest()


def _sign_token(prefix: str) -> str:
    raw = secrets.token_hex(16)
    secret = (settings.app_secret_key or os.getenv("APP_SECRET_KEY", "agrisense-dev-secret")).encode("utf-8")
    sig = hmac.new(secret, raw.encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return f"{prefix}_{raw}.{sig}"


def _admin_passcode() -> str:
    return os.getenv("ADMIN_PASSCODE", "admin123")


def require_admin(authorization: str | None = Header(default=None)) -> dict:
    """Enforce that only Admin sessions can access Admin routes; Users are blocked (403)."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authentication token.")
    token = authorization.removeprefix("Bearer ").strip()
    session = _SESSIONS.get(token)
    if session is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session.")
    if session["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Farmer/User accounts cannot log in to the Admin site.",
        )
    return session


@router.post("/api/auth/user/request-otp", response_model=OtpRequestOut)
def request_user_otp(body: OtpRequestIn) -> OtpRequestOut:
    """Generate a live 6-digit OTP and send via Fast2SMS if FAST2SMS_API_KEY is configured."""
    phone_key = _normalize_phone(body.phone)
    otp = f"{secrets.randbelow(900000) + 100000}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)
    _OTP_STORE[phone_key] = {
        "otp_hash": _hash_otp(phone_key, otp),
        "expires_at": expires_at,
    }

    sms_key = (settings.fast2sms_api_key or os.getenv("FAST2SMS_API_KEY", "")).strip()
    sms_note = ""
    if sms_key:
        for payload in (
            {"route": "otp", "variables_values": otp, "numbers": phone_key},
            {"route": "q", "message": f"Your AgriSense login OTP is {otp}. Valid for 5 minutes.", "numbers": phone_key},
        ):
            try:
                resp = httpx.post(
                    "https://www.fast2sms.com/dev/bulkV2",
                    headers={"authorization": sms_key, "Content-Type": "application/json"},
                    json=payload,
                    timeout=8.0,
                )
                data = resp.json()
                if resp.status_code == 200 and data.get("return") is True:
                    return OtpRequestOut(
                        sent=True,
                        sms_provider="fast2sms",
                        expires_in_seconds=300,
                        message=f"OTP sent via Fast2SMS to {body.phone}.",
                        dev_otp=None,
                    )
                sms_note = str(data.get("message") or "")
            except Exception as exc:
                sms_note = str(exc)

    return OtpRequestOut(
        sent=True,
        sms_provider="app_generated",
        expires_in_seconds=300,
        message=(
            f"Fast2SMS fallback ({sms_note}) — use generated OTP for {body.phone}."
            if sms_note
            else f"OTP generated for {body.phone} (add FAST2SMS_API_KEY in .env for real SMS)."
        ),
        dev_otp=otp,
    )


def _rover_id_from_name(name: str) -> str:
    cleaned = "".join(ch for ch in name.upper() if ch.isalnum())[:16]
    return f"ROV-{cleaned}" if cleaned else "ROV-AGRI-001"


@router.post("/api/auth/user/login", response_model=AuthSessionOut)
def user_login(body: UserLoginIn, db: Session = Depends(get_db)) -> AuthSessionOut:
    """Farmer/User login verifying the live generated OTP. Persists user record, rover name & plot_count in DB."""
    phone_key = _normalize_phone(body.phone)
    challenge = _OTP_STORE.get(phone_key)
    now = datetime.now(timezone.utc)
    if challenge is None or challenge["expires_at"] < now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="OTP expired or not requested. Tap 'Get OTP' first.",
        )
    expected_hash = challenge["otp_hash"]
    actual_hash = _hash_otp(phone_key, body.otp.strip())
    if not hmac.compare_digest(expected_hash, actual_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid OTP. Please enter the correct OTP.")
    _OTP_STORE.pop(phone_key, None)

    given_name = body.name.strip()
    assigned_rover_id = _rover_id_from_name(given_name) if given_name else "ROV-AGRI-001"

    user = _find_user_by_phone(db, body.phone)
    if user is None:
        user = User(
            id=f"USER-{secrets.token_hex(4).upper()}",
            name=given_name or f"Farmer ({body.phone})",
            phone=body.phone,
            preferred_language=body.language,
            role="farmer",
            rover_id=assigned_rover_id,
            plot_count=0,
            last_login_at=now,
        )
        db.add(user)
        db.flush()
    else:
        if given_name:
            user.name = given_name
        if not user.rover_id:
            user.rover_id = assigned_rover_id
        user.preferred_language = body.language
        user.last_login_at = now
        farm_ids = [f.id for f in db.query(Farm).filter(Farm.user_id == user.id).all()]
        if farm_ids:
            user.plot_count = db.query(Plot).filter(Plot.farm_id.in_(farm_ids)).count()

    has_saved_plot = bool(
        user.configured_plot_id
        and db.query(Plot).filter(Plot.id == user.configured_plot_id).first() is not None
    )
    active_rover_id = user.rover_id or assigned_rover_id

    # Register/update the rover device named after the user
    rover_dev = db.query(Device).filter(Device.id == active_rover_id).first()
    if rover_dev is None:
        first_plot = db.query(Plot).filter(Plot.id == user.configured_plot_id).first() if has_saved_plot else db.query(Plot).first()
        if first_plot is not None:
            rover_dev = Device(
                id=active_rover_id,
                plot_id=first_plot.id,
                mode="simulated",
                unit_type="rover",
                status="online",
                battery=95,
                signal=-65,
                last_seen=now,
                owner_user_id=user.id,
            )
            db.add(rover_dev)
    else:
        rover_dev.status = "online"
        rover_dev.last_seen = now
        rover_dev.owner_user_id = user.id

    db.commit()

    token = _sign_token("usr")
    _SESSIONS[token] = {
        "role": "user",
        "user_id": user.id,
        "phone": body.phone,
        "language": body.language,
        "rover_id": active_rover_id,
    }
    _save_sessions(_SESSIONS)
    return AuthSessionOut(
        access_token=token,
        role="user",
        display_name=user.name,
        robot_id=active_rover_id,
        robot_connected=True,
        setup_done=has_saved_plot,
        configured_plot_id=user.configured_plot_id if has_saved_plot else None,
    )


@router.post("/api/auth/user/setup")
def save_user_setup(
    body: UserSetupIn,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Persist the user's selected plot and rover ID so returning logins skip Page 2."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authentication token.")
    token = authorization.removeprefix("Bearer ").strip()
    session = _SESSIONS.get(token)
    if session is None or "user_id" not in session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session.")

    user = db.query(User).filter(User.id == session["user_id"]).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    user.configured_plot_id = body.plot_id
    user.rover_id = body.robot_id
    user.plot_count = max(user.plot_count or 0, 1)
    db.commit()
    return {"saved": True, "plot_id": body.plot_id, "robot_id": body.robot_id}


@router.get("/api/auth/user/lookup")
def lookup_user_by_phone(phone: str, db: Session = Depends(get_db)) -> dict:
    """Analyze a phone number in the database and retrieve saved Page 2 plot & rover info."""
    user = _find_user_by_phone(db, phone)
    if user is None:
        return {"found": False, "setup_done": False}

    plot = None
    if user.configured_plot_id:
        plot = db.query(Plot).filter(Plot.id == user.configured_plot_id).first()
    if plot is None and user.rover_id:
        dev_for_plot = db.query(Device).filter(Device.id == user.rover_id).first()
        if dev_for_plot is not None:
            plot = db.query(Plot).filter(Plot.id == dev_for_plot.plot_id).first()

    rover = db.query(Device).filter(Device.id == user.rover_id).first() if user.rover_id else None
    return {
        "found": True,
        "setup_done": plot is not None,
        "user_id": user.id,
        "name": user.name,
        "phone": user.phone,
        "rover_id": user.rover_id,
        "plot_count": user.plot_count,
        "configured_plot_id": plot.id if plot else None,
        "plot": {
            "id": plot.id,
            "name": plot.name,
            "current_crop": plot.current_crop,
            "area_acres": plot.area_acres,
            "soil_type": plot.soil_type,
            "centroid_lat": plot.centroid_lat,
            "centroid_lon": plot.centroid_lon,
            "coordinates": plot.boundary_coordinates[0] if plot.boundary_coordinates else [],
        }
        if plot
        else None,
        "rover": {
            "id": rover.id,
            "status": rover.status,
            "battery": rover.battery,
            "latest_moisture": rover.latest_moisture,
            "latest_soil_temp": rover.latest_soil_temp,
            "latest_ph": rover.latest_ph,
            "total_samples_collected": rover.total_samples_collected,
        }
        if rover
        else None,
    }


@router.post("/api/auth/admin/login", response_model=AuthSessionOut)
def admin_login(body: AdminLoginIn, db: Session = Depends(get_db)) -> AuthSessionOut:
    """Admin login requiring passcode, Robot ID, and App ID to connect the rover."""
    if body.passcode != _admin_passcode():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Admin passcode.")

    # Connect / register the specified Robot ID to the first available plot if needed
    now = datetime.now(timezone.utc)
    device = db.query(Device).filter(Device.id == body.robot_id).first()
    if device is None:
        plot = db.query(Plot).first()
        if plot is not None:
            device = Device(
                id=body.robot_id,
                plot_id=plot.id,
                mode="simulated",
                unit_type="rover",
                status="online",
                battery=95,
                signal=-65,
                last_seen=now,
            )
            db.add(device)
            db.commit()
    else:
        device.status = "online"
        device.last_seen = now
        db.commit()

    token = f"adm_{secrets.token_hex(16)}"
    _SESSIONS[token] = {
        "role": "admin",
        "admin_id": body.admin_id,
        "robot_id": body.robot_id,
        "app_id": body.app_id,
    }
    _save_sessions(_SESSIONS)
    return AuthSessionOut(
        access_token=token,
        role="admin",
        display_name=f"Admin ({body.admin_id})",
        robot_id=body.robot_id,
        app_id=body.app_id,
        robot_connected=True,
    )


@router.get("/api/admin/robot-connection")
def get_robot_connection(session: dict = Depends(require_admin)) -> dict:
    """Protected Admin endpoint returning the connected Robot ID and App ID."""
    return {
        "admin_id": session["admin_id"],
        "robot_id": session["robot_id"],
        "app_id": session["app_id"],
        "status": "connected",
    }


@router.post("/api/admin/connect-robot")
def connect_robot(
    body: RobotConnectIn,
    session: dict = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Protected Admin endpoint to bind a Robot ID and App ID."""
    plot = db.query(Plot).filter(Plot.id == body.plot_id).first()
    if plot is None:
        raise HTTPException(status_code=404, detail=f"Plot '{body.plot_id}' not found.")

    now = datetime.now(timezone.utc)
    dev = db.query(Device).filter(Device.id == body.robot_id).first()
    if dev is None:
        dev = Device(
            id=body.robot_id,
            plot_id=body.plot_id,
            mode="simulated",
            unit_type="rover",
            status="online",
            battery=95,
            signal=-65,
            last_seen=now,
        )
        db.add(dev)
    else:
        dev.plot_id = body.plot_id
        dev.status = "online"
        dev.last_seen = now
    db.commit()

    session["robot_id"] = body.robot_id
    session["app_id"] = body.app_id
    return {
        "robot_id": body.robot_id,
        "app_id": body.app_id,
        "plot_id": body.plot_id,
        "status": "connected",
    }
