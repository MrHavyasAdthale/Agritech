"""Simulated Field Robot (Part 1: Soil Sensor Unit) publishing via MQTT with HTTP fallback (Section 3.7)."""

from datetime import datetime, timezone
import json
import math
import os
import random
import time

import httpx
import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_BROKER_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
INTERVAL_SEC = int(os.getenv("SIMULATOR_INTERVAL_SECONDS", "60"))

SIM_DEVICES = [
    {"device_id": "DEV-001", "plot_id": "PLOT-001", "base_moisture": 42.0},
    {"device_id": "DEV-002", "plot_id": "PLOT-002", "base_moisture": 31.0},
    {"device_id": "DEV-003", "plot_id": "PLOT-003", "base_moisture": 26.0},
]


def build_payload(device: dict, step: int) -> dict:
    now = datetime.now(timezone.utc)
    diurnal = math.sin((now.hour / 24.0) * 2 * math.pi)
    moisture = max(12.0, device["base_moisture"] - (step % 20) * 0.35 + random.uniform(-0.8, 0.8))
    return {
        "device_id": device["device_id"],
        "plot_id": device["plot_id"],
        "timestamp": now.isoformat().replace("+00:00", "Z"),
        "soil_moisture": round(moisture, 1),
        "soil_temp": round(24.0 + 3.0 * diurnal + random.uniform(-0.3, 0.3), 1),
        "ph": round(6.7 + random.uniform(-0.08, 0.08), 2),
        "ec": round(0.45 + random.uniform(-0.03, 0.03), 2),
        "air_temp": round(29.0 + 5.0 * diurnal + random.uniform(-0.5, 0.5), 1),
        "humidity": round(64.0 - 10.0 * diurnal + random.uniform(-2.0, 2.0), 1),
        "battery": max(25, 90 - (step // 10)),
        "signal": random.randint(-76, -65),
    }


def publish_loop() -> None:
    mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    mqtt_connected = False
    try:
        mqtt_client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
        mqtt_client.loop_start()
        mqtt_connected = True
    except Exception:
        mqtt_connected = False

    step = 0
    while True:
        for dev in SIM_DEVICES:
            payload = build_payload(dev, step)
            topic = f"agrisense/{dev['plot_id']}/{dev['device_id']}/soil"
            if mqtt_connected:
                mqtt_client.publish(topic, json.dumps(payload), qos=1)
            else:
                try:
                    httpx.post(
                        f"{API_BASE_URL}/api/devices/{dev['device_id']}/readings",
                        json=payload,
                        timeout=5.0,
                    )
                except Exception as exc:
                    print(f"HTTP fallback failed for {dev['device_id']}: {exc}")
        step += 1
        time.sleep(INTERVAL_SEC)


if __name__ == "__main__":
    publish_loop()
