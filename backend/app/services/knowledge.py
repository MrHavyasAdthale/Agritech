import json
from pathlib import Path

from app.core.config import settings
from app.schemas.phase3 import KnowledgeDetailOut

CONFIDENCE_THRESHOLD = 0.60
UNCERTAIN_MESSAGE = "Uncertain result. Please consult an agriculture expert."

ROOT_DIR = Path(__file__).resolve().parents[3]
KB_PATH = ROOT_DIR / "data" / "knowledge_base" / "diseases.json"


def _load_kb_entries() -> dict[str, dict]:
    if not KB_PATH.exists():
        return {}
    entries = json.loads(KB_PATH.read_text(encoding="utf-8"))
    return {entry["label"]: entry for entry in entries}


def _query_chromadb_chunks(label: str, crop: str, disease_name: str) -> list[str]:
    """Query ChromaDB 'agri_knowledge' collection if chromadb is available."""
    try:
        import chromadb

        client = chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port)
        collection = client.get_or_create_collection("agri_knowledge")
        res = collection.query(
            query_texts=[f"{crop} {disease_name} symptoms treatment prevention"],
            n_results=3,
            where={"label": label},
        )
        docs = res.get("documents") or []
        return list(docs[0]) if docs else []
    except Exception:
        return []


def get_disease_details(label: str) -> KnowledgeDetailOut | None:
    """Return sourced agronomy details for a disease label (ChromaDB + KB fallback, N11)."""
    kb = _load_kb_entries()
    entry = kb.get(label)
    if entry is None:
        return None

    disease_en = entry["disease_name"]["en"]
    chunks = _query_chromadb_chunks(label, entry["crop"], disease_en)
    if not chunks:
        chunks = [
            f"Symptoms: {entry['symptoms']}",
            "Organic management: " + " ".join(entry["organic_management"]),
        ]

    return KnowledgeDetailOut(
        label=label,
        crop=entry["crop"],
        disease_name=disease_en,
        symptoms=entry["symptoms"],
        organic_management=entry["organic_management"],
        chemical_management=entry["chemical_management"],
        safety_notes=entry["safety_notes"],
        source_name=entry["source_name"],
        source_url=entry["source_url"],
        retrieved_chunks=chunks,
    )


def classify_uploaded_filename(filename: str) -> tuple[str, float]:
    """Deterministic lightweight classifier for simulated camera uploads when TFLite isn't on server."""
    lower = filename.lower()
    if "late" in lower:
        return "Tomato___Late_blight", 0.87
    if "blast" in lower or "rice" in lower:
        return "Rice___Leaf_Blast", 0.84
    if "spot" in lower or "groundnut" in lower or "tikka" in lower:
        return "Groundnut___Early_Leaf_Spot", 0.82
    if "healthy" in lower:
        return "Tomato___healthy", 0.92
    if "early" in lower or "blight" in lower or "tomato" in lower:
        return "Tomato___Early_blight", 0.86
    return "Tomato___Early_blight", 0.52
