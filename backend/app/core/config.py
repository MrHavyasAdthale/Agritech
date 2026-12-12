from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    database_url: str = "sqlite:///./agrisense.db"
    mqtt_broker_host: str = "localhost"
    mqtt_broker_port: int = 1883
    mqtt_enabled: bool = False
    chroma_host: str = "localhost"
    chroma_port: int = 8001
    chroma_persist_dir: str = str(Path(__file__).resolve().parents[3] / "data" / "chroma")
    weather_cache_ttl_minutes: int = 60
    device_online_minutes: int = 30
    agmarknet_api_key: str = ""
    app_secret_key: str = "agrisense-dev-secret"
    fast2sms_api_key: str = ""
    config_dir: str = str(Path(__file__).resolve().parents[3] / "config")

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[3] / ".env"),
        extra="ignore",
    )


settings = Settings()


def _load_yaml_config(filename: str) -> dict[str, Any]:
    path = Path(settings.config_dir) / filename
    if not path.exists():
        path = Path("/app/config") / filename
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_sensor_ranges() -> dict[str, dict[str, Any]]:
    """Load valid physical sensor bounds from editable YAML config."""
    return _load_yaml_config("sensor_ranges.yaml").get("ranges", {})


def load_crops_config() -> dict[str, dict[str, Any]]:
    """Load editable crop parameters (Kc, moisture_min, temp_max) from crops.yaml."""
    return _load_yaml_config("crops.yaml").get("crops", {})


def load_alert_rules() -> dict[str, Any]:
    """Load editable alert thresholds and dedup rules from alert_rules.yaml."""
    return _load_yaml_config("alert_rules.yaml").get("alerts", {})


def load_rotation_rules() -> dict[str, Any]:
    """Load editable crop rotation rules from rotation_rules.yaml."""
    return _load_yaml_config("rotation_rules.yaml").get("rotation_rules", {})


def load_scoring_weights() -> dict[str, float]:
    """Load editable crop recommendation weights from scoring_weights.yaml."""
    return _load_yaml_config("scoring_weights.yaml").get("weights", {})
