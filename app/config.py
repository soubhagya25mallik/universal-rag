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
            "chunk_overlap": 150, "candidates": 20, "top_k": 4, "min_score": 0.05}
NAME_RE = re.compile(r"[A-Za-z0-9_-]+")

def valid_name(name: str) -> str:
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        raise ValueError("Project name may contain only letters, digits, '-' and '_'.")
    return name

def valid_filename(name: str) -> str:
    safe = Path(name or "").name
    if not name or name != safe or safe in {".", ".."}:
        raise ValueError("Invalid file name.")
    return safe

def project_dir(name: str) -> Path:
    valid_name(name)
    return PROJECTS / name

def load_project(name: str) -> dict:
    path = project_dir(name)
    if not path.is_dir():
        raise ValueError(f"Unknown project: {name}")
    file = path / "project.yaml"
    data = yaml.safe_load(file.read_text(encoding="utf-8")) if file.exists() else {}
    return {**DEFAULTS, **(data or {}), "name": name, "docs": path / "docs"}

def save_project(name: str, overview: str) -> dict:
    path = project_dir(name)
    if not path.is_dir():
        raise ValueError(f"Unknown project: {name}")
    file = path / "project.yaml"
    data = yaml.safe_load(file.read_text(encoding="utf-8")) if file.exists() else {}
    data = {**(data or {}), "overview": overview}
    file.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return load_project(name)

def create_project(name: str, overview: str) -> dict:
    path = project_dir(name)
    if path.exists():
        raise FileExistsError(f"Project already exists: {name}")
    (path / "docs").mkdir(parents=True, exist_ok=False)
    (path / "docs" / ".gitkeep").write_text("", encoding="utf-8")
    (path / "project.yaml").write_text(
        yaml.safe_dump({"overview": overview}, sort_keys=False, allow_unicode=True),
        encoding="utf-8")
    return load_project(name)
