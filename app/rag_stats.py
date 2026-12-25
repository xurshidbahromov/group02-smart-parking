"""RAG Knowledge Base inspection utility for Group 2 Smart Parking.

Author: Sagdulayev Ogabek (RAG Knowledge Base & AI Coding Agent)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from threading import Lock

from app.config import AppConfig
from app.database import ParkingDatabase
from app.schema import validate_parking_payload

# Shared lock for all RAG operations
RAG_LOCK = Lock()

def count_rag_documents(docs_dir: Path = Path("rag_docs")) -> int:
    with RAG_LOCK:
        if not docs_dir.exists():
            return 0
        return len(list(docs_dir.glob("*.md")))


def summarize_knowledge_base(db_path: Path = Path("knowledge.json")) -> dict[str, Any]:
    with RAG_LOCK:
        if not db_path.exists():
            return {"exists": False, "chunks": 0, "mode": None}
        with open(db_path, "r") as f:
            data = json.load(f)
        return {"exists": True, "chunks": len(data.get("records", [])), "mode": data.get("mode", "unknown")}
