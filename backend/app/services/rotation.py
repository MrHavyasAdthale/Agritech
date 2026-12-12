from sqlalchemy.orm import Session

from app.core.config import load_crops_config, load_rotation_rules, load_scoring_weights
from app.models.entities import Plot, Season, SensorReading
from app.schemas.phase4 import CropScoreOut, PlotCropsOut, RotationSuggestionOut, SeasonOut


def get_plot_crops_and_advice(db: Session, plot: Plot) -> PlotCropsOut:
    """Compute crop history timeline, rotation suggestions (F9), and crop scores (F10)."""
    seasons_rows = (
        db.query(Season).filter(Season.plot_id == plot.id).order_by(Season.sowing_date.desc()).all()
    )
    seasons = [
        SeasonOut(
            id=s.id,
            crop=s.crop,
            variety=s.variety,
            sowing_date=s.sowing_date,
            harvest_date=s.harvest_date,
        )
        for s in seasons_rows
    ]

    crops_cfg = load_crops_config()
    rot_rules = load_rotation_rules()
    weights = load_scoring_weights()

    last_crop = seasons[0].crop if seasons else plot.current_crop
    last_cfg = crops_cfg.get(last_crop.strip().lower(), {})
    last_family = last_cfg.get("family", "")

    legumes = set(rot_rules.get("legume_families", ["Fabaceae"]))
    cereals = set(rot_rules.get("cereal_families", ["Poaceae"]))

    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.plot_id == plot.id, SensorReading.quality_flag == "valid")
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    moisture = latest_reading.soil_moisture if latest_reading and latest_reading.soil_moisture is not None else 35.0
    temp = latest_reading.air_temp if latest_reading and latest_reading.air_temp is not None else 29.0

    rotation_suggestions: list[RotationSuggestionOut] = []
    recommendations: list[CropScoreOut] = []

    for crop_key, cfg in crops_cfg.items():
        crop_name = crop_key.capitalize()
        family = cfg.get("family", "Unknown")
        reasons: list[str] = []

        # Rotation fit
        rot_score = 0.70
        if rot_rules.get("avoid_consecutive_same_family", True) and family == last_family:
            rot_score = 0.25
            reasons.append(f"Avoid consecutive {family} crop after {last_crop}.")
        elif rot_rules.get("prefer_legume_after_cereal", True) and last_family in cereals and family in legumes:
            rot_score = 0.95
            reasons.append(f"Legume ({family}) fixes nitrogen after cereal ({last_crop}).")
            rotation_suggestions.append(
                RotationSuggestionOut(crop=crop_name, family=family, reason=reasons[-1])
            )
        else:
            reasons.append(f"Good family break ({family}) after {last_crop}.")
            rotation_suggestions.append(
                RotationSuggestionOut(crop=crop_name, family=family, reason=reasons[-1])
            )

        # Soil/water/season/price fit
        m_min = float(cfg.get("moisture_min", 30.0))
        t_max = float(cfg.get("temp_max", 36.0))
        water_fit = 0.90 if moisture >= m_min else max(0.35, round(moisture / m_min, 2))
        soil_fit = 0.85 if temp <= t_max else 0.45
        season_fit = 0.85
        price_outlook = 0.75 if crop_key == "tomato" else 0.70

        breakdown = {
            "soil_fit": round(soil_fit, 2),
            "season_fit": round(season_fit, 2),
            "water_fit": round(water_fit, 2),
            "rotation_fit": round(rot_score, 2),
            "price_outlook": round(price_outlook, 2),
        }
        total = round(
            sum(breakdown[k] * float(weights.get(k, 0.2)) for k in breakdown) * 100.0,
            1,
        )
        recommendations.append(
            CropScoreOut(crop=crop_name, total_score=total, breakdown=breakdown, reasons=reasons)
        )

    recommendations.sort(key=lambda r: r.total_score, reverse=True)
    return PlotCropsOut(
        plot_id=plot.id,
        seasons=seasons,
        rotation_suggestions=rotation_suggestions,
        recommendations=recommendations[:5],
    )
