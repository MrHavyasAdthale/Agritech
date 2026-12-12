"""Knowledge base ingestion script:
1. Reads data/knowledge_base/diseases.json
2. Generates synchronized data/offline_disease_info.json and mobile/assets/offline_disease_info.json
3. Chunks and upserts documents into ChromaDB 'agri_knowledge' when chromadb is available.
"""

from datetime import datetime, timezone
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
KB_PATH = ROOT_DIR / "data" / "knowledge_base" / "diseases.json"
OFFLINE_DATA_PATH = ROOT_DIR / "data" / "offline_disease_info.json"
MOBILE_ASSET_PATH = ROOT_DIR / "mobile" / "assets" / "offline_disease_info.json"


def build_offline_bundle(entries: list[dict]) -> dict[str, dict]:
    """Create label-keyed JSON bundle for offline mobile disease lookup (Section 3.6)."""
    bundle: dict[str, dict] = {}
    for entry in entries:
        bundle[entry["label"]] = {
            "crop": entry["crop"],
            "disease_name": entry["disease_name"],
            "symptoms": entry["symptoms"],
            "organic_management": entry["organic_management"],
            "chemical_management": entry["chemical_management"],
            "safety_notes": entry["safety_notes"],
            "source_name": entry["source_name"],
            "source_url": entry["source_url"],
        }
    return bundle


def write_offline_bundles(bundle: dict[str, dict]) -> None:
    payload = json.dumps(bundle, indent=2, ensure_ascii=False)
    OFFLINE_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    OFFLINE_DATA_PATH.write_text(payload, encoding="utf-8")
    MOBILE_ASSET_PATH.parent.mkdir(parents=True, exist_ok=True)
    MOBILE_ASSET_PATH.write_text(payload, encoding="utf-8")


def upsert_chromadb(entries: list[dict]) -> int:
    """Chunk and upsert agronomy entries into ChromaDB 'agri_knowledge'."""
    try:
        import chromadb
    except ImportError:
        print("chromadb package not installed locally; skipped ChromaDB upsert (offline JSON still generated).")
        return 0

    persist_dir = ROOT_DIR / "data" / "chroma"
    persist_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(persist_dir))
    collection = client.get_or_create_collection(name="agri_knowledge")

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[dict] = []

    for entry in entries:
        chunks = [
            ("symptoms", entry["symptoms"]),
            ("treatment", "Organic: " + " ".join(entry["organic_management"]) + " Chemical: " + " ".join(entry["chemical_management"])),
            ("prevention", entry["safety_notes"]),
        ]
        for topic, text in chunks:
            if not text.strip():
                continue
            ids.append(f"{entry['label']}::{topic}")
            documents.append(f"{entry['disease_name']['en']} ({entry['crop']}): {text}")
            metadatas.append(
                {
                    "crop": entry["crop"],
                    "disease": entry["disease_name"]["en"],
                    "label": entry["label"],
                    "topic": topic,
                    "language": "en",
                    "source": entry["source_name"],
                    "url": entry["source_url"],
                    "date_added": now_iso,
                }
            )

    if ids:
        collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    return len(ids)


def main() -> None:
    entries = json.loads(KB_PATH.read_text(encoding="utf-8"))
    bundle = build_offline_bundle(entries)
    write_offline_bundles(bundle)
    upserted = upsert_chromadb(entries)
    print(f"Generated offline_disease_info.json ({len(bundle)} labels). ChromaDB chunks upserted: {upserted}.")


if __name__ == "__main__":
    main()
