"""Simulated Field Robot (Part 2: Pest Camera Unit) uploading leaf/pest images via HTTP POST (Section 3.7)."""

from datetime import datetime, timezone
import os
from pathlib import Path
import random
import time

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
SAMPLE_IMAGES_DIR = Path(os.getenv("SAMPLE_IMAGES_DIR", str(Path(__file__).resolve().parents[1] / "data" / "sample_images")))
INTERVAL_SEC = int(os.getenv("CAMERA_INTERVAL_SECONDS", "120"))

IMAGE_EXTS = {".jpg", ".jpeg", ".png"}


def list_sample_images(directory: Path = SAMPLE_IMAGES_DIR) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)


def upload_sample_image(device_id: str, plot_id: str, image_path: Path, base_url: str = API_BASE_URL) -> httpx.Response:
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with image_path.open("rb") as handle:
        files = {"image": (image_path.name, handle, "image/jpeg")}
        data = {"plot_id": plot_id, "timestamp": timestamp, "mode": "simulated"}
        return httpx.post(f"{base_url}/api/devices/{device_id}/images", data=data, files=files, timeout=15.0)


def run_loop(device_id: str = "CAM-001", plot_id: str = "PLOT-001") -> None:
    while True:
        images = list_sample_images()
        if images:
            chosen = random.choice(images)
            try:
                resp = upload_sample_image(device_id, plot_id, chosen)
                print(f"Uploaded {chosen.name} -> HTTP {resp.status_code}")
            except Exception as exc:
                print(f"Camera simulator upload failed: {exc}")
        else:
            print(f"No sample images found in {SAMPLE_IMAGES_DIR}; waiting...")
        time.sleep(INTERVAL_SEC)


if __name__ == "__main__":
    run_loop()
