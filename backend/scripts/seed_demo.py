"""Seed script creating a demo farmer with 3 plots, crop history, lab tests, and simulated devices (M11)."""

from datetime import datetime, timedelta, timezone
import math
import random

from app.core.database import Base, SessionLocal, engine, ensure_schema_columns
from app.models.entities import Device, Farm, LabSoilTest, Plot, Season, SensorReading, User
from app.services.spatial import validate_and_measure_polygon

DEMO_PLOTS = [
    {
        "id": "PLOT-001",
        "device_id": "DEV-001",
        "name": "North Paddy Field",
        "crop": "Rice",
        "soil_type": "Clay Loam",
        "irrigation": "Canal",
        "color": "#2E7D32",
        "coords": [[80.6470, 16.5060], [80.6485, 16.5060], [80.6485, 16.5072], [80.6470, 16.5072]],
    },
    {
        "id": "PLOT-002",
        "device_id": "DEV-002",
        "name": "East Tomato Patch",
        "crop": "Tomato",
        "soil_type": "Red Sandy Loam",
        "irrigation": "Drip",
        "color": "#D84315",
        "coords": [[80.6490, 16.5060], [80.6502, 16.5060], [80.6502, 16.5070], [80.6490, 16.5070]],
    },
    {
        "id": "PLOT-003",
        "device_id": "DEV-003",
        "name": "South Groundnut Block",
        "crop": "Groundnut",
        "soil_type": "Sandy Loam",
        "irrigation": "Borewell",
        "color": "#F9A825",
        "coords": [[80.6472, 16.5045], [80.6488, 16.5045], [80.6488, 16.5056], [80.6472, 16.5056]],
    },
]


def seed_demo() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns()
    rng = random.Random(42)
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    with SessionLocal() as db:
        if db.query(User).filter(User.id == "USER-001").first() is None:
            db.add(User(id="USER-001", name="Ramesh Kumar", phone="+919876543210", preferred_language="en"))

        if db.query(Farm).filter(Farm.id == "FARM-001").first() is None:
            db.add(Farm(id="FARM-001", user_id="USER-001", name="Green Valley Farm", location_name="Vijayawada"))

        for spec in DEMO_PLOTS:
            if db.query(Plot).filter(Plot.id == spec["id"]).first() is None:
                metrics = validate_and_measure_polygon(spec["coords"])
                db.add(
                    Plot(
                        id=spec["id"],
                        farm_id="FARM-001",
                        name=spec["name"],
                        boundary_coordinates=[metrics.coordinates],
                        centroid_lat=metrics.centroid_lat,
                        centroid_lon=metrics.centroid_lon,
                        area_hectares=metrics.area_hectares,
                        area_acres=metrics.area_acres,
                        soil_type=spec["soil_type"],
                        irrigation_source=spec["irrigation"],
                        current_crop=spec["crop"],
                        color_hex=spec["color"],
                    )
                )

            if db.query(Device).filter(Device.id == spec["device_id"]).first() is None:
                db.add(
                    Device(
                        id=spec["device_id"],
                        plot_id=spec["id"],
                        mode="simulated",
                        unit_type="soil_sensor",
                        status="online",
                        battery=88,
                        signal=-70,
                        last_seen=now,
                    )
                )

            if db.query(Season).filter(Season.plot_id == spec["id"]).count() == 0:
                db.add(
                    Season(
                        plot_id=spec["id"],
                        crop=spec["crop"],
                        variety="Local Improved",
                        sowing_date=(now - timedelta(days=45)).strftime("%Y-%m-%d"),
                    )
                )

            if db.query(LabSoilTest).filter(LabSoilTest.plot_id == spec["id"]).count() == 0:
                db.add(
                    LabSoilTest(
                        plot_id=spec["id"],
                        tested_at=now - timedelta(days=5),
                        nitrogen=210.0,
                        phosphorus=28.0,
                        potassium=165.0,
                        organic_carbon=0.62,
                        ph=6.7,
                        ec=0.45,
                        source="soil_health_card",
                    )
                )

            if db.query(SensorReading).filter(SensorReading.plot_id == spec["id"]).count() == 0:
                for hours_ago in range(7 * 24, -1, -6):
                    ts = now - timedelta(hours=hours_ago)
                    diurnal = math.sin((ts.hour / 24.0) * 2 * math.pi)
                    db.add(
                        SensorReading(
                            device_id=spec["device_id"],
                            plot_id=spec["id"],
                            timestamp=ts,
                            soil_moisture=round(36.0 - (hours_ago % 48) * 0.15 + rng.uniform(-1.0, 1.0), 1),
                            soil_temp=round(24.0 + 3.0 * diurnal + rng.uniform(-0.4, 0.4), 1),
                            ph=round(6.7 + rng.uniform(-0.1, 0.1), 2),
                            ec=round(0.45 + rng.uniform(-0.04, 0.04), 2),
                            air_temp=round(29.0 + 5.0 * diurnal + rng.uniform(-0.6, 0.6), 1),
                            humidity=round(65.0 - 10.0 * diurnal + rng.uniform(-2.0, 2.0), 1),
                            battery=88,
                            signal=-70,
                            mode="simulated",
                            quality_flag="valid",
                            invalid_fields=[],
                        )
                    )

        db.commit()
    print("Seeded demo farmer, 3 plots, simulated devices, lab tests, and 7-day history.")


if __name__ == "__main__":
    seed_demo()
