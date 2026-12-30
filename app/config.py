import os, re
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT / "projects"
DB_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/rag")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3.5:4b")
# Changing the embedding model needs a fresh table: DROP TABLE chunks;
EMBED_MODEL = os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-small")
RERANK_MODEL = os.getenv("RERANK_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")

DEFAULTS = {"overview": "A general document assistant.", "chunk_size": 900,
            "chunk_overlap": 150, "candidates": 20, "top_k": 4, "min_score": 0.2}

def load_project(name: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name) or not (PROJECTS / name).is_dir():
        raise ValueError(f"Unknown project: {name}")
    file = PROJECTS / name / "project.yaml"
    data = yaml.safe_load(file.read_text(encoding="utf-8")) if file.exists() else {}
    return {**DEFAULTS, **(data or {}), "name": name, "docs": PROJECTS / name / "docs"}
