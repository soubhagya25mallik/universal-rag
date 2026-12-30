from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from .config import PROJECTS, load_project
from .graph import rag
from .loaders import LOADERS
from .store import ingest, init

app = FastAPI(title="RAG starter", on_startup=[init])

class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    history: list[str] = []

def project(name: str):
    try:
        return load_project(name)
    except ValueError as e:
        raise HTTPException(404, str(e))

@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

@app.get("/projects")
def projects():
    return sorted(p.name for p in PROJECTS.iterdir() if p.is_dir())

@app.post("/projects/{name}/ask")
def ask(name: str, body: Ask):
    out = rag.invoke({"cfg": project(name), "question": body.question,
                      "history": body.history})
    return {"answer": out["answer"], "sources": out["sources"]}

@app.post("/projects/{name}/documents")
def upload(name: str, file: UploadFile):
    cfg = project(name)
    safe = Path(file.filename or "").name
    if Path(safe).suffix.lower() not in LOADERS:
        raise HTTPException(400, f"Use one of: {', '.join(LOADERS)}")
    data = file.file.read(20_000_001)
    if len(data) > 20_000_000:
        raise HTTPException(413, "File is larger than 20 MB")
    cfg["docs"].mkdir(exist_ok=True)
    (cfg["docs"] / safe).write_bytes(data)
    return ingest(cfg)
