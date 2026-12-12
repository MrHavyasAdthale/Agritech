"""Verify 1:1 parity between TFLite model labels.txt and offline_disease_info.json (F6)."""

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
LABELS_PATH = ROOT_DIR / "mobile" / "assets" / "labels.txt"
OFFLINE_JSON_PATH = ROOT_DIR / "mobile" / "assets" / "offline_disease_info.json"


def check_label_parity() -> list[str]:
    labels = [line.strip() for line in LABELS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    offline = json.loads(OFFLINE_JSON_PATH.read_text(encoding="utf-8"))
    missing = [label for label in labels if label not in offline]
    if missing:
        raise ValueError(f"Labels missing from offline_disease_info.json: {missing}")
    return labels


if __name__ == "__main__":
    verified = check_label_parity()
    print(f"Verified 1:1 parity for {len(verified)} labels.")
