"""MQTT Bridge connecting Wokwi ESP32 (broker.hivemq.com) to the local AgriSense backend.

Listens on topic: agrisense/+/+/soil
Forwards every JSON payload to: POST http://127.0.0.1:8000/api/wokwi/ingest
"""

import json
import os
import time

import httpx
import paho.mqtt.client as mqtt

WOKWI_MQTT_HOST = os.getenv("WOKWI_MQTT_HOST", "broker.hivemq.com")
WOKWI_MQTT_PORT = int(os.getenv("WOKWI_MQTT_PORT", "1883"))
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")


def on_connect(client, userdata, flags, reason_code, properties) -> None:
    print(f"Connected to {WOKWI_MQTT_HOST}:{WOKWI_MQTT_PORT} ({reason_code})")
    client.subscribe("agrisense/+/+/soil")


def on_message(client, userdata, msg) -> None:
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        resp = httpx.post(f"{API_BASE_URL}/api/wokwi/ingest", json=payload, timeout=5.0)
        print(f"Forwarded Wokwi packet ({msg.topic}) -> HTTP {resp.status_code}")
    except Exception as exc:
        print(f"Failed to forward Wokwi packet: {exc}")


def main() -> None:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    while True:
        try:
            client.connect(WOKWI_MQTT_HOST, WOKWI_MQTT_PORT, keepalive=60)
            client.loop_forever()
        except Exception as exc:
            print(f"MQTT connection retry in 3s: {exc}")
            time.sleep(3)


if __name__ == "__main__":
    main()
