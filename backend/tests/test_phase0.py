import json
from pathlib import Path
import sys

import yaml

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(ROOT_DIR))

from app.core.database import Base  # noqa: E402
import app.models  # noqa: F401, E402
from scripts.ingest_knowledge import build_offline_bundle, write_offline_bundles  # noqa: E402
from simulators.camera_simulator import list_sample_images  # noqa: E402


def test_all_config_yaml_files_load():
    expected = [
        "sensor_ranges.yaml",
        "crops.yaml",
        "rotation_rules.yaml",
        "scoring_weights.yaml",
        "alert_rules.yaml",
    ]
    for name in expected:
        path = ROOT_DIR / "config" / name
        assert path.exists(), f"Missing config file: {name}"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(data, dict) and len(data) > 0


def test_all_16_entities_registered():
    expected_tables = {
        "users",
        "farms",
        "plots",
        "devices",
        "sensor_readings",
        "rover_missions",
        "sample_points",
        "rover_positions",
        "lab_soil_tests",
        "seasons",
        "observations",
        "alerts",
        "recommendations",
        "weather_cache",
        "market_prices",
        "expense_entries",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))


def test_knowledge_offline_bundle_parity():
    kb_path = ROOT_DIR / "data" / "knowledge_base" / "diseases.json"
    entries = json.loads(kb_path.read_text(encoding="utf-8"))
    bundle = build_offline_bundle(entries)
    write_offline_bundles(bundle)

    data_json = ROOT_DIR / "data" / "offline_disease_info.json"
    mobile_json = ROOT_DIR / "mobile" / "assets" / "offline_disease_info.json"
    assert data_json.exists() and mobile_json.exists()
    assert data_json.read_text(encoding="utf-8") == mobile_json.read_text(encoding="utf-8")
    for label, info in bundle.items():
        assert info["source_name"], f"{label} missing source_name (N11)"


def test_camera_simulator_lists_directory(tmp_path: Path):
    assert list_sample_images(tmp_path) == []
    sample = tmp_path / "leaf.jpg"
    sample.write_bytes(b"fake-jpg")
    assert list_sample_images(tmp_path) == [sample]
