"""Simulated Field Robot (Part 3: Moving Field Rover) driving a plot mission (Section 3.7, F20)."""

import math
import os
import random
import time

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")


def hidden_field_reading(lat: float, lon: float, base_lat: float, base_lon: float) -> dict:
    """Generate realistic spatial variation across a plot for soil variability maps (F21)."""
    dx = (lon - base_lon) * 10_000.0
    dy = (lat - base_lat) * 10_000.0
    moisture = 36.0 + 6.0 * math.sin(dx) + 4.0 * math.cos(dy) + random.uniform(-0.8, 0.8)
    ph = 6.6 + 0.3 * math.cos(dx) + random.uniform(-0.05, 0.05)
    ec = 0.45 + 0.08 * math.sin(dy)
    return {
        "soil_moisture": round(max(10.0, min(90.0, moisture)), 1),
        "soil_temp": round(24.5 + random.uniform(-0.5, 0.5), 1),
        "ph": round(ph, 2),
        "ec": round(ec, 2),
    }


def run_simulated_mission(plot_id: str = "PLOT-001", base_url: str = API_BASE_URL, step_delay: float = 0.5) -> dict:
    """Plan, start, and execute a full simulated rover mission via the backend API."""
    with httpx.Client(timeout=10.0) as client:
        mission = client.post(
            f"{base_url}/api/plots/{plot_id}/missions",
            json={"sampling_pattern": "zigzag", "point_spacing_m": 40.0},
        ).json()
        mission_id = mission["id"]
        client.post(f"{base_url}/api/missions/{mission_id}/command", json={"command": "start"})

        points = mission["sample_points"]
        base_lat = points[0]["latitude"]
        base_lon = points[0]["longitude"]
        battery = 95

        for pt in points:
            reading = hidden_field_reading(pt["latitude"], pt["longitude"], base_lat, base_lon)
            resp = client.post(
                f"{base_url}/api/missions/{mission_id}/telemetry",
                json={
                    "device_id": mission["device_id"],
                    "latitude": pt["latitude"],
                    "longitude": pt["longitude"],
                    "battery": battery,
                    "sample_point_id": pt["id"],
                    **reading,
                },
            ).json()
            battery = max(15, battery - 2)
            if resp["status"] in ("aborted", "paused", "returning", "completed"):
                mission = resp
                break
            time.sleep(step_delay)

        return mission


if __name__ == "__main__":
    import argparse
    import subprocess
    import sys
    from pathlib import Path

    parser = argparse.ArgumentParser(description="AgriSense Field Rover Simulator")
    parser.add_argument("--demo", action="store_true", help="Boot temporary local API, run rover mission, and print step-by-step telemetry.")
    args = parser.parse_args()

    if not args.demo:
        result = run_simulated_mission()
        print(f"Mission {result['id']} finished with status: {result['status']}")
    else:
        root = Path(__file__).resolve().parents[1]
        db_path = root / "rover_demo.db"
        if db_path.exists():
            db_path.unlink()
        env = os.environ.copy()
        env["PYTHONPATH"] = str(root / "backend")
        env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
        py = sys.executable
        subprocess.run([py, str(root / "backend" / "scripts" / "seed_demo.py")], env=env, check=True, stdout=subprocess.DEVNULL)
        srv = subprocess.Popen(
            [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=str(root / "backend"),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(30):
                try:
                    if httpx.get("http://127.0.0.1:8000/health", timeout=1.0).status_code == 200:
                        break
                except Exception:
                    time.sleep(0.3)
            with httpx.Client(base_url="http://127.0.0.1:8000", timeout=10.0) as client:
                m = client.post("/api/plots/PLOT-001/missions", json={"sampling_pattern": "zigzag", "point_spacing_m": 40.0}).json()
                print(f"PLANNED MISSION: {m['id']} | Device: {m['device_id']} | Pattern: {m['sampling_pattern']} | Points: {len(m['sample_points'])} | Simulated: {m['is_simulated']}")
                client.post(f"/api/missions/{m['id']}/command", json={"command": "start"})
                pts = m["sample_points"]
                b_lat, b_lon, bat = pts[0]["latitude"], pts[0]["longitude"], 95
                for pt in pts:
                    r = hidden_field_reading(pt["latitude"], pt["longitude"], b_lat, b_lon)
                    res = client.post(
                        f"/api/missions/{m['id']}/telemetry",
                        json={"device_id": m["device_id"], "latitude": pt["latitude"], "longitude": pt["longitude"], "battery": bat, "sample_point_id": pt["id"], **r},
                    ).json()
                    print(f"  Point {pt['point_number']:2d} ({pt['latitude']:.6f}, {pt['longitude']:.6f}) -> moisture={r['soil_moisture']}%, pH={r['ph']}, EC={r['ec']} dS/m | bat={bat}% | status={res['status']}")
                    bat -= 2
                sm = client.get("/api/plots/PLOT-001/soil-map?parameter=soil_moisture").json()
                zones = {z: sum(1 for cell in sm["cells"] if cell["zone"] == z) for z in ("low", "medium", "high")}
                print(f"SOIL MAP ({sm['parameter']}): {len(sm['cells'])} cells | Zones: {zones} | Label: \"{sm['label']}\"")
        finally:
            srv.terminate()
            srv.wait(timeout=5)
            time.sleep(0.4)
            if db_path.exists():
                try:
                    db_path.unlink()
                except OSError:
                    pass
