from datetime import datetime, timezone
from typing import Any
import uuid

from sqlalchemy.orm import Session

from app.models.entities import Observation, Plot, RoverMission, SensorReading
from app.services.irrigation import compute_irrigation_advice
from app.services.knowledge import get_disease_details
from app.services.market import get_market_prices

# Crop-specific harvest window (days) & early-stage disease-control fertilizer plans
_HARVEST_DAYS = {
    "rice": 45,
    "paddy": 45,
    "tomato": 30,
    "groundnut": 40,
}

_DISEASE_FERTILIZER_CONTROL = {
    "Rice___Leaf_Blast": {
        "fertilizer": "Stop excess Urea (Nitrogen) immediately. Apply Muriate of Potash (MOP 25 kg/acre) + Zinc Sulfate (10 kg/acre) + Neem-coated basal care.",
        "why": "Excess nitrogen makes rice leaves soft and vulnerable to blast fungus; potash and zinc toughen leaf cell walls in the starting stage.",
    },
    "Tomato___Early_blight": {
        "fertilizer": "Apply Potassium Sulfate (0-0-50 foliar 5 g/L) + Calcium Nitrate (3 g/L) and top-dress Vermicompost.",
        "why": "Potassium and calcium strengthen lower leaves and slow early blight lesion spread.",
    },
    "Tomato___Late_blight": {
        "fertilizer": "Pause high-nitrogen feeds. Apply Potassium Phosphite + Calcium-Boron foliar nutrition to boost plant immunity.",
        "why": "Balanced potash and calcium help stems resist water-soaked blight spread.",
    },
    "Groundnut___Early_Leaf_Spot": {
        "fertilizer": "Apply Gypsum (200 kg/acre at pegging) + Potash (MOP 20 kg/acre) + Boron micronutrient spray.",
        "why": "Calcium from gypsum and potash reduce early leaf spot severity.",
    },
}


def _plain_rover_summary(
    plot: Plot,
    moisture: float | None,
    temp: float | None,
    ph: float | None,
    robot_id: str,
    advice_action: str,
) -> str:
    if moisture is None and temp is None and ph is None:
        return (
            f"Your rover ({robot_id}) has not sent soil readings for {plot.name} yet. "
            f"Run a quick patrol so I can check your {plot.current_crop} field."
        )

    parts = [f"Your rover ({robot_id}) checked {plot.name} ({plot.current_crop})."]
    if moisture is not None:
        if moisture < 28.0:
            parts.append(f"The soil is dry ({moisture:.1f}% moisture), so your crop needs water soon.")
        elif moisture > 72.0:
            parts.append(f"The soil is very wet ({moisture:.1f}% moisture); avoid watering for now.")
        else:
            parts.append(f"The soil moisture is {moisture:.1f}%, which is comfortable.")

    if temp is not None:
        if temp > 34.0:
            parts.append(f"Soil temperature is warm ({temp:.1f}°C) — light mulching will keep roots cool.")
        else:
            parts.append(f"Soil temperature is {temp:.1f}°C, which is good for root growth.")

    if ph is not None:
        if ph < 5.5:
            parts.append(f"Soil pH is {ph:.2f} (slightly acidic); adding agricultural lime will help.")
        elif ph > 7.8:
            parts.append(f"Soil pH is {ph:.2f} (slightly alkaline); gypsum or compost will balance it.")
        else:
            parts.append(f"Soil pH is {ph:.2f}, which is well balanced.")

    if advice_action == "Irrigate today":
        parts.append("Recommendation: irrigate today.")
    return " ".join(parts)


def _predict_yield_market(db: Session, crop: str) -> dict[str, Any]:
    norm_crop = "Rice" if crop.strip().lower() in ("rice", "paddy") else crop.strip().capitalize()
    mkt = get_market_prices(db, commodity=norm_crop)
    prices = mkt.prices
    current_rate = float(mkt.estimate_likely)
    days = _HARVEST_DAYS.get(crop.strip().lower(), 40)

    # Compute momentum from recent price series
    if len(prices) >= 2:
        daily_slope = (prices[-1].modal_price - prices[0].modal_price) / max(1, len(prices) - 1)
    else:
        daily_slope = 0.0

    # Damped projection to harvest time (prevents runaway extrapolation)
    projected_delta = max(-0.18 * current_rate, min(0.22 * current_rate, daily_slope * min(days, 18) * 0.45))
    predicted_yield_price = round(max(500.0, current_rate + projected_delta), 0)
    predicted_low = round(predicted_yield_price * 0.92, 0)
    predicted_high = round(predicted_yield_price * 1.09, 0)

    if predicted_yield_price > current_rate * 1.03:
        advice = (
            f"{norm_crop} mandi prices are trending upward. Holding harvest stock or selling in "
            f"phased lots around {days} days could earn about ₹{int(predicted_yield_price - current_rate)}/qtl more."
        )
    elif predicted_yield_price < current_rate * 0.97:
        advice = (
            f"{norm_crop} prices may soften slightly near harvest. Consider pre-booking buyers "
            f"or selling early if your crop is ready."
        )
    else:
        advice = f"{norm_crop} prices look steady through harvest (~{days} days). Plan normal mandi sale."

    market_name = prices[-1].market if prices else "Agmarknet Mandi"
    source = prices[-1].source if prices else "mock"
    return {
        "commodity": norm_crop,
        "market": market_name,
        "source": source,
        "current_rate": round(current_rate, 0),
        "unit": "₹/quintal",
        "trend": mkt.trend,
        "harvest_window_days": days,
        "predicted_yield_price": predicted_yield_price,
        "predicted_low": predicted_low,
        "predicted_high": predicted_high,
        "plain_advice": advice,
    }


def _early_disease_plan(label: str, crop: str, confidence: float) -> dict[str, Any]:
    kb = get_disease_details(label)
    is_healthy = label.lower().endswith("healthy")
    fert_info = _DISEASE_FERTILIZER_CONTROL.get(
        label,
        {
            "fertilizer": (
                f"Apply balanced NPK + Potash & Zinc foliar boost for {crop} (avoid excess Nitrogen)."
                if not is_healthy
                else f"Continue balanced NPK schedule for {crop}; no extra curative fertilizer needed."
            ),
            "why": "Potash and micronutrients strengthen plant cell walls against early infection."
            if not is_healthy
            else "Healthy leaves respond best to standard nutrition.",
        },
    )

    if kb is not None:
        meds = list(kb.organic_management) + list(kb.chemical_management)
        plain_msg = (
            f"Rover leaf scan detected {kb.disease_name} ({int(confidence * 100)}% confidence). "
            + (
                "No disease found — keep regular scouting."
                if is_healthy
                else f"Catching this early! Start treatment now: {meds[0] if meds else 'Apply recommended bio-fungicide.'}"
            )
        )
        return {
            "has_scan": True,
            "label": label,
            "disease_name": kb.disease_name,
            "is_healthy": is_healthy,
            "confidence": round(confidence, 2),
            "stage": "Healthy" if is_healthy else "Early Stage Detected",
            "symptoms": kb.symptoms,
            "medications": meds,
            "recommended_fertilizer": fert_info["fertilizer"],
            "fertilizer_reason": fert_info["why"],
            "safety_notes": kb.safety_notes,
            "plain_summary": plain_msg,
        }

    return {
        "has_scan": True,
        "label": label,
        "disease_name": label.replace("___", " ").replace("_", " "),
        "is_healthy": is_healthy,
        "confidence": round(confidence, 2),
        "stage": "Healthy" if is_healthy else "Early Stage Detected",
        "symptoms": "Visible leaf spots/discoloration captured by rover camera.",
        "medications": [
            "Remove affected leaves immediately.",
            "Spray Neem oil (3 ml/L) or Trichoderma bio-fungicide at first sign.",
        ]
        if not is_healthy
        else ["Continue regular scouting."],
        "recommended_fertilizer": fert_info["fertilizer"],
        "fertilizer_reason": fert_info["why"],
        "safety_notes": "Wear protective gloves/mask when spraying. Advisory. Confirm with your local agriculture officer.",
        "plain_summary": f"Rover leaf scan checked {crop}: {label.replace('___', ' ')}.",
    }


def _default_label_for_crop(crop: str, moisture: float | None) -> tuple[str, float]:
    c = crop.strip().lower()
    if "rice" in c or "paddy" in c:
        return ("Rice___Leaf_Blast", 0.87)
    if "groundnut" in c:
        return ("Groundnut___Early_Leaf_Spot", 0.85)
    if moisture is not None and moisture > 65.0:
        return ("Tomato___Late_blight", 0.86)
    return ("Tomato___Early_blight", 0.89)


def build_agent_brief(db: Session, plot: Plot) -> dict[str, Any]:
    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.plot_id == plot.id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    latest_mission = (
        db.query(RoverMission)
        .filter(RoverMission.plot_id == plot.id)
        .order_by(RoverMission.started_at.desc())
        .first()
    )
    latest_obs = (
        db.query(Observation)
        .filter(Observation.plot_id == plot.id)
        .order_by(Observation.created_at.desc())
        .first()
    )

    robot_id = (
        latest_mission.device_id
        if latest_mission is not None
        else (latest_reading.device_id if latest_reading is not None else "ROV-AGRI-001")
    )
    moisture = latest_reading.soil_moisture if latest_reading else None
    temp = latest_reading.soil_temp if latest_reading else None
    ph = latest_reading.ph if latest_reading else None

    advice = compute_irrigation_advice(db, plot)
    plain_summary = _plain_rover_summary(plot, moisture, temp, ph, robot_id, advice.action)
    market_forecast = _predict_yield_market(db, plot.current_crop)

    if latest_obs is not None:
        leaf_report = _early_disease_plan(latest_obs.predicted_label, plot.current_crop, latest_obs.confidence)
        leaf_report["captured_at"] = latest_obs.created_at.isoformat() if latest_obs.created_at else None
        leaf_report["source"] = latest_obs.source
    else:
        leaf_report = {
            "has_scan": False,
            "plain_summary": "No rover leaf photo captured yet. Tap 'Rover Capture Leaf Photo' to inspect leaves and get early medication & fertilizer advice.",
            "medications": [],
            "recommended_fertilizer": "",
        }

    return {
        "plot_id": plot.id,
        "plot_name": plot.name,
        "crop": plot.current_crop,
        "robot_id": robot_id,
        "plain_language_summary": plain_summary,
        "rover_readings": {
            "soil_moisture": moisture,
            "soil_temp": temp,
            "ph": ph,
            "last_updated": latest_reading.timestamp.isoformat() if latest_reading and latest_reading.timestamp else None,
        },
        "market_forecast": market_forecast,
        "leaf_health_report": leaf_report,
    }


def capture_rover_leaf_and_diagnose(
    db: Session,
    plot: Plot,
    robot_id: str = "ROV-AGRI-001",
    observed_label: str | None = None,
) -> dict[str, Any]:
    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.plot_id == plot.id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    moisture = latest_reading.soil_moisture if latest_reading else None

    if observed_label and observed_label.strip():
        label = observed_label.strip()
        conf = 0.91
    else:
        label, conf = _default_label_for_crop(plot.current_crop, moisture)

    obs = Observation(
        id=f"OBS-{uuid.uuid4().hex[:8].upper()}",
        plot_id=plot.id,
        predicted_label=label,
        confidence=conf,
        source="rover_camera",
        mode="simulated",
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)

    report = _early_disease_plan(label, plot.current_crop, conf)
    report["captured_at"] = obs.created_at.isoformat() if obs.created_at else datetime.now(timezone.utc).isoformat()
    report["source"] = "rover_camera"
    report["robot_id"] = robot_id
    return report


def answer_agent_question(db: Session, plot: Plot, question: str) -> dict[str, Any]:
    brief = build_agent_brief(db, plot)
    q = question.strip().lower()
    mkt = brief["market_forecast"]
    leaf = brief["leaf_health_report"]

    parts: list[str] = []
    if any(k in q for k in ("price", "market", "rate", "sell", "yield", "harvest", "mandi")):
        parts.append(
            f"Today's {mkt['commodity']} rate at {mkt['market']} is ₹{int(mkt['current_rate'])}/quintal ({mkt['trend']}). "
            f"At harvest (~{mkt['harvest_window_days']} days), the predicted price is ₹{int(mkt['predicted_yield_price'])}/quintal "
            f"(range ₹{int(mkt['predicted_low'])}–₹{int(mkt['predicted_high'])}). {mkt['plain_advice']}"
        )
    if any(k in q for k in ("disease", "leaf", "photo", "medicat", "spray", "fertil", "cure", "blight", "blast")):
        if leaf.get("has_scan"):
            meds = "; ".join(leaf.get("medications") or [])
            parts.append(
                f"{leaf['plain_summary']} Medication: {meds}. "
                f"Recommended fertilizer to control early: {leaf['recommended_fertilizer']}"
            )
        else:
            parts.append(leaf["plain_summary"])
    if any(k in q for k in ("soil", "moisture", "water", "rover", "temp", "ph")) or not parts:
        parts.insert(0, brief["plain_language_summary"])

    return {
        "question": question,
        "answer": " ".join(parts),
        "brief": brief,
    }
