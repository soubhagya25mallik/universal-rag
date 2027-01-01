from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from .config import PROJECTS, create_project, load_project, save_project, valid_filename, valid_name
from .graph import rag, stream_rag
from .loaders import LOADERS
from .store import delete_document, ingest, init, list_documents

app = FastAPI(title="RAG starter", on_startup=[init])

class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    history: list[str] = []

class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    overview: str = Field(default="A helpful assistant that answers questions about the uploaded documents.", min_length=1, max_length=4000)

class ProjectUpdate(BaseModel):
    overview: str = Field(min_length=1, max_length=4000)

def project(name: str):
    try:
        return load_project(name)
    except ValueError as e:
        raise HTTPException(404, str(e))

@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/projects")
def projects():
    return sorted(p.name for p in PROJECTS.iterdir() if p.is_dir())

@app.post("/projects", status_code=201)
def create_project_endpoint(body: ProjectCreate):
    try:
        name = valid_name(body.name)
    except ValueError as e:
        raise HTTPException(400, str(e))
    overview = body.overview.strip()
    if not overview:
        raise HTTPException(400, "Overview is required.")
    try:
        cfg = create_project(name, overview)
    except FileExistsError as e:
        raise HTTPException(409, str(e))
    return {"name": cfg["name"], "overview": cfg["overview"]}

@app.get("/projects/{name}")
def get_project(name: str):
    cfg = project(name)
    return {"name": cfg["name"], "overview": cfg["overview"]}

@app.put("/projects/{name}")
def update_project(name: str, body: ProjectUpdate):
    overview = body.overview.strip()
    if not overview:
        raise HTTPException(400, "Overview is required.")
    try:
        cfg = save_project(name, overview)
    except ValueError as e:
        raise HTTPException(404, str(e))
    return {"name": cfg["name"], "overview": cfg["overview"]}

@app.get("/projects/{name}/documents")
def documents(name: str):
    return list_documents(project(name))

@app.delete("/projects/{name}/documents/{filename}")
def delete_document_endpoint(name: str, filename: str):
    cfg = project(name)
    try:
        safe = valid_filename(filename)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not (cfg["docs"] / safe).exists():
        # still remove stale chunks if any
        result = delete_document(cfg, safe)
        if result["removed_chunks"] == 0:
            raise HTTPException(404, "Document not found")
        return result
    return delete_document(cfg, safe)

@app.post("/projects/{name}/ask")
def ask(name: str, body: Ask):
    out = rag.invoke({"cfg": project(name), "question": body.question,
                      "history": body.history})
    return {"answer": out["answer"], "sources": out["sources"]}


@app.post("/projects/{name}/ask/stream")
def ask_stream(name: str, body: Ask):
    return StreamingResponse(
        stream_rag(project(name), body.question, body.history),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

@app.post("/projects/{name}/documents")
def upload(name: str, file: UploadFile):
    cfg = project(name)
    try:
        safe = valid_filename(file.filename or "")
    except ValueError:
        raise HTTPException(400, "Invalid file name.")
    if Path(safe).suffix.lower() not in LOADERS:
        raise HTTPException(400, f"Use one of: {', '.join(LOADERS)}")
    data = file.file.read(20_000_001)
    if len(data) > 20_000_000:
        raise HTTPException(413, "File is larger than 20 MB")
    cfg["docs"].mkdir(exist_ok=True)
    (cfg["docs"] / safe).write_bytes(data)
    return ingest(cfg)