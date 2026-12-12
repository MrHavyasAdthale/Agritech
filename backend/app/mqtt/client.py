import json
import logging

import paho.mqtt.client as mqtt

from app.core.config import settings
from app.core.database import SessionLocal
from app.schemas.phase1 import SensorPayload
from app.services.validation import ingest_sensor_reading

logger = logging.getLogger(__name__)


class MqttIngestionClient:
    """Subscribes to agrisense/+/+/soil and persists readings via ingest_sensor_reading."""

    def __init__(self) -> None:
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        logger.info("Connected to MQTT broker (%s)", reason_code)
        client.subscribe("agrisense/+/+/soil")

    def _on_message(self, client, userdata, msg) -> None:
        try:
            data = json.loads(msg.payload.decode("utf-8"))
            payload = SensorPayload(**data)
            with SessionLocal() as db:
                ingest_sensor_reading(db, payload)
        except Exception as exc:
            logger.warning("Failed to process MQTT message on %s: %s", msg.topic, exc)

    def start(self) -> None:
        if not settings.mqtt_enabled:
            return
        self._client.connect_async(settings.mqtt_broker_host, settings.mqtt_broker_port, keepalive=60)
        self._client.loop_start()

    def stop(self) -> None:
        if not settings.mqtt_enabled:
            return
        self._client.loop_stop()
        self._client.disconnect()
