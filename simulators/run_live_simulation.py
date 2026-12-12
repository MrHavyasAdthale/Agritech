"""End-to-end live simulation runner:
1. Seeds the demo farm (3 plots, simulated devices, history).
2. Starts the live FastAPI backend on localhost:8000 (or uses an already-running one).
3. Runs all 3 simulated field robots:
   - Soil Sensor Unit (soil_simulator.build_payload -> HTTP POST)
   - Pest Camera Unit (camera_simulator.upload_sample_image -> HTTP POST)
   - Moving Field Rover (rover_simulator.run_simulated_mission -> Plan, Start, Sample, Complete)
4. Exercises Demo Control Panel scenarios (dry_spell, sensor_fault, reset) and prints live outputs.
"""

import os
from pathlib import Path
import subprocess
import sys
import time

import httpx

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(ROOT_DIR))

from simulators.camera_simulator import upload_sample_image  # noqa: E402
from simulators.rover_simulator import run_simulated_mission  # noqa: E402
from simulators.soil_simulator import SIM_DEVICES, build_payload  # noqa: E402


def wait_for_server(base_url: str, timeout_s: float = 15.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=2.0)
            if r.status_code == 200:
                return
        except Exception:
            pass
        time.sleep(0.4)
    raise RuntimeError("FastAPI server did not become ready in time.")


def main() -> None:
    base_url = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
    db_path = ROOT_DIR / "sim_live.db"
    if db_path.exists():
        db_path.unlink()

    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"

    python_exe = str(BACKEND_DIR / ".venv" / "Scripts" / "python.exe")
    if not Path(python_exe).exists():
        python_exe = sys.executable

    print("1. Seeding demo farm (USER-001, FARM-001, 3 plots, simulated devices)...")
    subprocess.run([python_exe, str(BACKEND_DIR / "scripts" / "seed_demo.py")], env=env, check=True)

    print("2. Starting FastAPI server on http://127.0.0.1:8000 ...")
    server = subprocess.Popen(
        [python_exe, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        wait_for_server(base_url)

        print("\n3. Running Soil Sensor Simulator (3 plots)...")
        with httpx.Client(timeout=10.0) as client:
            for dev in SIM_DEVICES:
                payload = build_payload(dev, step=1)
                r = client.post(f"{base_url}/api/devices/{dev['device_id']}/readings", json=payload)
                print(f"   - {dev['device_id']} -> {dev['plot_id']}: moisture={payload['soil_moisture']}% (HTTP {r.status_code})")

        print("\n4. Running Pest Camera Simulator (Robot camera simulated)...")
        sample_img = ROOT_DIR / "data" / "sample_images" / "tomato_early_blight.jpg"
        if not sample_img.exists():
            sample_img.parent.mkdir(parents=True, exist_ok=True)
            sample_img.write_bytes(b"simulated-plantvillage-leaf-image")
        cam_resp = upload_sample_image("CAM-001", "PLOT-002", sample_img, base_url=base_url)
        obs = cam_resp.json()
        print(f"   - Uploaded {sample_img.name}: predicted={obs['predicted_label']} ({obs['confidence']*100:.0f}%), mode={obs['mode']}")

        print("\n5. Running Moving Field Rover Simulator on PLOT-001...")
        mission = run_simulated_mission(plot_id="PLOT-001", base_url=base_url, step_delay=0.05)
        sampled = sum(1 for p in mission["sample_points"] if p["status"] == "sampled")
        print(f"   - Mission {mission['id']}: status={mission['status']}, sampled={sampled}/{len(mission['sample_points'])} points")

        soil_map = httpx.get(f"{base_url}/api/plots/PLOT-001/soil-map?parameter=soil_moisture", timeout=10.0).json()
        print(f"   - Soil Variability Map: {len(soil_map['cells'])} interpolated cells ({soil_map['label']})")

        print("\n6. Exercising Demo Control Panel scenarios on PLOT-002...")
        with httpx.Client(timeout=10.0) as client:
            for sc in ("dry_spell", "sensor_fault", "reset"):
                res = client.post(f"{base_url}/api/demo/scenario", json={"scenario": sc, "plot_id": "PLOT-002"}).json()
                print(f"   - Scenario '{sc}': {res['detail']} (alerts triggered: {res['alerts_triggered']})")

            home = client.get(f"{base_url}/api/home/actions").json()
            outbreaks = client.get(f"{base_url}/api/outbreaks").json()
            print(f"\n7. Final Live State: {len(home)} plot action cards, {len(outbreaks)} anonymized outbreak cluster(s).")
            for card in home:
                print(f"   - {card['plot_name']} ({card['crop']}): {card['irrigation_action']} ({card['amount_mm']} mm)")
    finally:
        server.terminate()
        server.wait(timeout=5)
        time.sleep(0.5)
        if db_path.exists():
            try:
                db_path.unlink()
            except OSError:
                pass
        print("\nSimulation complete and temporary server stopped.")


if __name__ == "__main__":
    main()
