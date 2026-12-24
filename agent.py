"""RAG-enabled AI Coding Agent adapted for Group 2 — Smart Parking Management.

Author: Sagdulayev Ogabek (Task 2 & Task 3 — RAG Knowledge Base & AI Agent)

Supports:
- Building and querying a local RAG knowledge base from `rag_docs/*.md` (and
  optional official web docs via `--with-web`) using Ollama `nomic-embed-text`
  embeddings (with automatic local TF-IDF fallback if Ollama is offline).
- Generating and iteratively repairing application code via Aider + Ollama LLM.
- Running automated dependency, syntax (`py_compile`), `pytest`, and Flask
  endpoint verification checks.
- Human-approved Git commit and push to trigger Jenkins CI/CD.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import requests

PROJECT_ROOT = Path(__file__).resolve().parent
os.chdir(PROJECT_ROOT)


# =============================================================================
# Configuration (Task 2 & Task 3 — Group 2 Smart Parking Management)
# =============================================================================

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")
CODING_MODEL = os.environ.get("CODING_MODEL", "ollama_chat/qwen2.5-coder:1.5b")

# Configurable MQTT broker parameters & Group 2 prefix (NO hardcoded credentials)
MQTT_BROKER = os.environ.get("MQTT_BROKER", "127.0.0.1")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
MQTT_TOPIC_PREFIX = os.environ.get("MQTT_TOPIC_PREFIX", "group02")
MQTT_TOPICS = [
    f"{MQTT_TOPIC_PREFIX}/parking/zone01",
    f"{MQTT_TOPIC_PREFIX}/parking/zone02",
    f"{MQTT_TOPIC_PREFIX}/parking/zone03",
]

# Application source, test, and dependency files
APP_SOURCE_FILES = [
    "app/schema.py",
    "app/config.py",
    "app/models.py",
    "app/analytics.py",
    "app/database.py",
    "app/mqtt_client.py",
    "app/plots.py",
    "app/web.py",
    "run.py",
]
TEST_FILES = [
    "tests/conftest.py",
    "tests/test_mqtt.py",
    "tests/test_analytics.py",
    "tests/test_web.py",
]
DEPENDENCY_FILE = "requirements.txt"
REQUIRED_DEPENDENCIES = [
    "Flask",
    "paho-mqtt",
    "mysql-connector-python",
    "matplotlib",
    "pytest",
]

RAG_DOCS_DIR = PROJECT_ROOT / "rag_docs"
DATABASE = PROJECT_ROOT / "knowledge.json"
CONTEXT = PROJECT_ROOT / "rag_context.md"

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
TOP_K = 4
MAX_ATTEMPTS = 3

# Optional official documentation URLs (Task 2 domains)
WEB_DOCUMENTATION = [
    "https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html",
    "https://flask.palletsprojects.com/en/stable/quickstart/",
    "https://docs.python.org/3.12/library/json.html",
    "https://docs.python.org/3.12/library/threading.html",
    "https://docs.pytest.org/en/stable/how-to/assert.html",
]

os.environ["OLLAMA_API_BASE"] = OLLAMA_URL


# =============================================================================
# Helper utilities
# =============================================================================

def find_aider_binary() -> str:
    """Locate aider executable across PATH or project/parent virtualenvs."""
    candidates = [
        shutil.which("aider"),
        str(PROJECT_ROOT / ".venv" / "bin" / "aider"),
        str(PROJECT_ROOT.parent / "local_ai" / ".venv" / "bin" / "aider"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    return "aider"


def verify_dependencies() -> tuple[bool, str]:
    req_path = Path(DEPENDENCY_FILE)
    if not req_path.is_file():
        return False, f"Missing {DEPENDENCY_FILE}"

    content = req_path.read_text(encoding="utf-8").lower()
    missing = [dep for dep in REQUIRED_DEPENDENCIES if dep.lower() not in content]
    if missing:
        return False, f"Missing dependencies in {DEPENDENCY_FILE}: {', '.join(missing)}"
    return True, "All required dependencies are present."


# =============================================================================
# RAG: Chunking, Ollama Embeddings (with TF-IDF fallback), Indexing & Retrieval
# =============================================================================

def _chunk_text(text: str) -> list[str]:
    step = max(1, CHUNK_SIZE - CHUNK_OVERLAP)
    return [
        text[i : i + CHUNK_SIZE].strip()
        for i in range(0, len(text), step)
        if text[i : i + CHUNK_SIZE].strip()
    ]


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def embed_ollama(texts: list[str]) -> list[list[float]] | None:
    """Request dense embeddings from local Ollama; return None if unreachable."""
    try:
        session = requests.Session()
        session.trust_env = False
        response = session.post(
            f"{OLLAMA_URL}/api/embed",
            json={"model": EMBED_MODEL, "input": texts, "truncate": True},
            timeout=60,
        )
        if response.ok:
            return response.json()["embeddings"]
    except Exception:
        return None
    return None


def build_knowledge(include_web: bool = False) -> dict:
    """Build local RAG knowledge base from rag_docs/*.md (and optional web URLs)."""
    raw_chunks: list[tuple[str, str]] = []

    # 1. Local technical documentation in rag_docs/*.md
    for md_file in sorted(RAG_DOCS_DIR.glob("*.md")):
        text = md_file.read_text(encoding="utf-8").strip()
        for chunk in _chunk_text(text):
            raw_chunks.append((f"rag_docs/{md_file.name}", chunk))

    # 2. Optional web documentation
    if include_web:
        from bs4 import BeautifulSoup
        headers = {"User-Agent": "Group02-SmartParking-RAG/1.0"}
        for url in WEB_DOCUMENTATION:
            try:
                print("Downloading:", url)
                resp = requests.get(url, headers=headers, timeout=30)
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, "html.parser")
                for tag in soup.select("script, style, nav, header, footer"):
                    tag.decompose()
                main = soup.find("main") or soup.body
                text = main.get_text(" ", strip=True) if main else ""
                for chunk in _chunk_text(text):
                    raw_chunks.append((url, chunk))
            except Exception as exc:
                print(f"Skipping {url}: {exc}")

    # 3. Try Ollama nomic-embed-text embeddings; fall back to lexical TF-IDF index
    records = []
    mode = "ollama"
    for start in range(0, len(raw_chunks), 16):
        batch = raw_chunks[start : start + 16]
        vectors = embed_ollama(["search_document: " + c for _, c in batch]) if mode == "ollama" else None
        if vectors is None:
            mode = "tfidf"
            break
        for (source, chunk), vec in zip(batch, vectors):
            records.append({"source": source, "text": chunk, "embedding": vec})

    if mode == "tfidf":
        print("Ollama embed server unavailable; building offline TF-IDF RAG index.")
        records = [
            {"source": source, "text": chunk, "tokens": dict(Counter(_tokenize(chunk)))}
            for source, chunk in raw_chunks
        ]

    payload = {"mode": mode, "embed_model": EMBED_MODEL, "records": records}
    DATABASE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Indexed {len(records)} chunks (mode={mode}) into {DATABASE.name}.")
    return payload


def retrieve(task: str, top_k: int = TOP_K) -> list[dict]:
    """Retrieve top-K relevant documentation chunks and write rag_context.md."""
    if not DATABASE.exists():
        build_knowledge(include_web=False)

    db_data = json.loads(DATABASE.read_text(encoding="utf-8"))
    mode = db_data.get("mode", "ollama")
    records = db_data.get("records", db_data if isinstance(db_data, list) else [])

    scores: list[float] = []
    if mode == "ollama" and records and "embedding" in records[0]:
        q_vecs = embed_ollama(["search_query: " + task])
        if q_vecs is not None:
            query = np.array(q_vecs[0])
            vectors = np.array([r["embedding"] for r in records])
            arr = (vectors @ query) / (
                np.linalg.norm(vectors, axis=1) * np.linalg.norm(query) + 1e-12
            )
            scores = [float(s) for s in arr]

    # Fallback cosine TF-IDF retrieval if indexed in tfidf mode or Ollama offline
    if not scores:
        q_tokens = Counter(_tokenize(task))
        n_docs = max(1, len(records))
        doc_freq: Counter[str] = Counter()
        doc_tfs = []
        for r in records:
            tf = Counter(r.get("tokens") or _tokenize(r["text"]))
            doc_tfs.append(tf)
            for term in tf:
                doc_freq[term] += 1

        for tf in doc_tfs:
            dot = 0.0
            norm_q = 0.0
            norm_d = 0.0
            for term, qf in q_tokens.items():
                idf = math.log((n_docs + 1) / (doc_freq[term] + 1)) + 1.0
                wq = qf * idf
                norm_q += wq * wq
                if term in tf:
                    dot += wq * (tf[term] * idf)
            for term, df in tf.items():
                idf = math.log((n_docs + 1) / (doc_freq[term] + 1)) + 1.0
                wd = df * idf
                norm_d += wd * wd
            scores.append(dot / (math.sqrt(norm_q) * math.sqrt(norm_d) + 1e-12))

    ranked = sorted(range(len(records)), key=lambda i: scores[i], reverse=True)[:top_k]

    sections = ["# Retrieved Technical Documentation (Group 2 Smart Parking)"]
    retrieved_items = []
    for idx in ranked:
        rec = records[idx]
        score = float(scores[idx])
        print(f"Retrieved (score={score:.3f}): {rec['source']}")
        retrieved_items.append({"source": rec["source"], "score": score, "text": rec["text"]})
        sections.append(f"Source: {rec['source']}\n\n{rec['text']}")

    CONTEXT.write_text("\n\n---\n\n".join(sections), encoding="utf-8")
    return retrieved_items


# =============================================================================
# Automated Validation, Prompt Engineering & Code Generation (Task 3)
# =============================================================================

def run(command: list[str]) -> tuple[int, str]:
    result = subprocess.run(command, capture_output=True, text=True, errors="replace")
    output = result.stdout + result.stderr
    if output.strip():
        print(output)
    return result.returncode, output


def test_project(target_files: list[str] | None = None) -> tuple[int, str]:
    ok, dep_msg = verify_dependencies()
    if not ok:
        print(dep_msg)
        return 1, dep_msg

    source_list = target_files if target_files else APP_SOURCE_FILES
    files_to_compile = [f for f in [*source_list, *TEST_FILES] if Path(f).is_file()]
    if files_to_compile:
        code, output = run([sys.executable, "-m", "py_compile", *files_to_compile])
        if code != 0:
            return code, output

    existing_tests = [f for f in TEST_FILES if Path(f).is_file()]
    if existing_tests:
        code, output = run([sys.executable, "-m", "pytest", "-q"])
        if code != 0:
            return code, output

    if Path("app/web.py").is_file() and Path("app/config.py").is_file():
        return run(
            [
                sys.executable,
                "-c",
                (
                    "from app.config import AppConfig; "
                    "from app.web import create_app; "
                    "cfg = AppConfig(db_backend='sqlite', sqlite_path=':memory:'); "
                    "c = create_app(config=cfg, start_mqtt=False).test_client(); "
                    "assert c.get('/').status_code == 200; "
                    "assert c.get('/health').status_code == 200; "
                    "assert c.get('/api/zones').status_code == 200"
                ),
            ]
        )

    return 0, "Syntax and available checks passed."


def build_development_prompt(task: str, target_files: list[str] | None = None) -> str:
    topics_str = ", ".join(MQTT_TOPICS)
    files_str = ", ".join(target_files or APP_SOURCE_FILES)
    return (
        f"{task}\n\n"
        "Group 2 Smart Parking Management context & constraints:\n"
        f"- Configurable MQTT Broker: {MQTT_BROKER}:{MQTT_PORT} (prefix: {MQTT_TOPIC_PREFIX}/#)\n"
        f"- Simulated devices (3): {topics_str}\n"
        f"- Target files: {files_str}\n"
        "- Preserve 5 shared metadata fields (device_id, timestamp, run_id, sequence_number, synthetic) "
        "and all 12 telemetry fields defined in app/schema.py.\n"
        "- Enforce MySQL/SQLite deduplication on (topic, run_id, sequence_number).\n"
        "- Keep MQTT callbacks thread-safe (threading.Lock) and resilient to malformed JSON or disconnects.\n"
        "- Do not hardcode MQTT or MySQL credentials; use environment variables.\n"
        "- Use retrieved documentation in rag_context.md as reference.\n"
        "- Keep all Pytest tests passing without requiring a live MQTT broker."
    )


def generate_code(prompt: str, target_files: list[str] | None = None) -> int:
    aider_bin = find_aider_binary()
    files = [f for f in (target_files or APP_SOURCE_FILES) if Path(f).is_file()]
    cmd = [
        aider_bin,
        "--model",
        CODING_MODEL,
        "--edit-format",
        "whole",
        "--map-tokens",
        "0",
        "--no-analytics",
        "--no-auto-commits",
        "--no-dirty-commits",
        "--yes-always",
        "--read",
        str(CONTEXT),
    ]
    for test_file in TEST_FILES:
        if Path(test_file).is_file():
            cmd.extend(["--read", test_file])
    cmd.extend(["--message", prompt, *files])
    return subprocess.run(cmd).returncode


def _parse_target_files() -> list[str]:
    if "--files" not in sys.argv:
        return [f for f in APP_SOURCE_FILES if Path(f).is_file()]
    idx = sys.argv.index("--files") + 1
    selected = []
    while idx < len(sys.argv) and not sys.argv[idx].startswith("--"):
        selected.append(sys.argv[idx])
        idx += 1
    return selected or [f for f in APP_SOURCE_FILES if Path(f).is_file()]


def main() -> None:
    if "--index" in sys.argv:
        build_knowledge(include_web="--with-web" in sys.argv)
        return

    if "--query" in sys.argv:
        idx = sys.argv.index("--query")
        query_text = " ".join(sys.argv[idx + 1 :]).strip()
        if not query_text:
            print("Usage: python agent.py --query <search text>")
            return
        retrieve(query_text)
        print(f"Saved retrieved context to {CONTEXT.name}")
        return

    target_files = _parse_target_files()

    if "--test" in sys.argv:
        code, _ = test_project(target_files)
        sys.exit(code)

    if "--allow-dirty" not in sys.argv:
        code, status = run(
            [
                "git",
                "status",
                "--porcelain",
                "--",
                ".",
                ":(exclude)agent.py",
                ":(exclude)rag_docs",
            ]
        )
        if code != 0 or status.strip():
            print("Start with a clean Git working tree (or pass --allow-dirty).")
            return

    if not DATABASE.exists():
        build_knowledge(include_web=False)

    print(f"\nTarget files: {', '.join(target_files)}")
    print("Checking existing project...")
    code, _ = test_project(target_files)
    if code != 0:
        print("Fix existing errors before starting.")
        return

    task = input("\nEnter development task: ")
    if not task.strip():
        return

    print("\nRetrieving RAG documentation...")
    retrieve(task)
    prompt = build_development_prompt(task, target_files)

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"\nAttempt {attempt}/{MAX_ATTEMPTS}")
        if generate_code(prompt, target_files) != 0:
            print("Aider execution failed.")
            return

        code, output = test_project(target_files)
        if code == 0:
            print("\nAll automated checks passed.")
            break

        prompt = (
            build_development_prompt(task, target_files)
            + "\n\nCorrect the following errors:\n"
            + output[-4000:]
        )
    else:
        print("Maximum correction attempts reached. Changes were not pushed.")
        return

    code, target_changes = run(["git", "status", "--porcelain", "--", *target_files])
    if code != 0:
        print("Could not inspect target file changes.")
        return
    if not target_changes.strip():
        print("No changes detected in target files; nothing to commit or push.")
        return

    run(["git", "diff", "--", *target_files])
    answer = input("\nHuman approval — commit and push changes to GitHub? (y/n): ")
    if answer.lower() != "y":
        print("Changes remain local.")
        return

    for command in (
        ["git", "add", *target_files],
        ["git", "commit", "-m", "RAG agent: " + task],
        ["git", "push", "origin", "main"],
    ):
        code, _ = run(command)
        if code != 0:
            print("Git operation failed.")
            return

    print("Code pushed successfully. Jenkins CI/CD will detect the update.")


if __name__ == "__main__":
    main()
