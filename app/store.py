import hashlib
from functools import lru_cache
import psycopg, torch
from pgvector.psycopg import register_vector
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import CrossEncoder
from .config import DB_URL, EMBED_MODEL, RERANK_MODEL
from .loaders import LOADERS

@lru_cache
def embedder():
    # "query: " / "passage: " prefixes are required by E5 models.
    e5 = "e5" in EMBED_MODEL
    return HuggingFaceEmbeddings(
        model_name=EMBED_MODEL, model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True, "prompt": "passage: " if e5 else ""},
        query_encode_kwargs={"normalize_embeddings": True, "prompt": "query: " if e5 else ""})

@lru_cache
def reranker():
    return CrossEncoder(RERANK_MODEL, device="cpu")

def connect():
    con = psycopg.connect(DB_URL)
    con.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(con)
    return con

def init():
    dim = len(embedder().embed_query("size"))
    with connect() as con:
        con.execute(f"""CREATE TABLE IF NOT EXISTS chunks (
            id bigserial PRIMARY KEY, project text NOT NULL, source text NOT NULL,
            page int, hash text NOT NULL, content text NOT NULL,
            embedding vector({dim}) NOT NULL,
            tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED)""")
        con.execute("CREATE INDEX IF NOT EXISTS chunks_tsv ON chunks USING gin (tsv)")
        con.execute("CREATE INDEX IF NOT EXISTS chunks_project ON chunks (project)")

def ingest(cfg: dict) -> dict:
    """Add new or changed files and drop deleted ones."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=cfg["chunk_size"], chunk_overlap=cfg["chunk_overlap"])
    init()
    files = {p.relative_to(cfg["docs"]).as_posix(): p for p in cfg["docs"].rglob("*")
             if p.suffix.lower() in LOADERS}
    report = {"added": [], "skipped": [], "removed": [], "failed": []}
    with connect() as con:
        old = dict(con.execute("SELECT DISTINCT source, hash FROM chunks WHERE project=%s",
                               (cfg["name"],)).fetchall())
        delete = "DELETE FROM chunks WHERE project=%s AND source=%s"
        for name in old.keys() - files.keys():
            con.execute(delete, (cfg["name"], name))
            report["removed"].append(name)
        for name, path in files.items():
            settings = f"{cfg['chunk_size']}:{cfg['chunk_overlap']}".encode()
            digest = hashlib.sha256(path.read_bytes() + settings).hexdigest()
            if old.get(name) == digest:
                report["skipped"].append(name)
                continue
            try:
                parts = [(page, c) for page, t in LOADERS[path.suffix.lower()](path)
                         for c in splitter.split_text(t.replace("\x00", ""))]
                if not parts:
                    raise ValueError("no text found (scanned file?)")
                vectors = embedder().embed_documents([c for _, c in parts])
                with con.transaction():
                    con.execute(delete, (cfg["name"], name))
                    con.cursor().executemany(
                        "INSERT INTO chunks (project,source,page,hash,content,embedding) "
                        "VALUES (%s,%s,%s,%s,%s,%s::vector)",
                        [(cfg["name"], name, page, digest, c, v)
                         for (page, c), v in zip(parts, vectors)])
                report["added"].append(name)
            except Exception as e:
                report["failed"].append(f"{name}: {e}")
    return report

def search(cfg: dict, question: str) -> list[dict]:
    """Vector + keyword search, merged by reciprocal rank fusion, then reranked."""
    args = {"p": cfg["name"], "q": question, "n": cfg["candidates"],
            "v": embedder().embed_query(question)}
    sql = """
    WITH vec AS (
      SELECT id, row_number() OVER (ORDER BY embedding <=> %(v)s::vector) r
      FROM chunks WHERE project=%(p)s ORDER BY r LIMIT %(n)s),
    kw AS (
      SELECT id, row_number() OVER (ORDER BY ts_rank_cd(tsv, t.q) DESC) r
      FROM chunks, (SELECT replace(plainto_tsquery('simple', %(q)s)::text,
                                   '&', '|')::tsquery q) t
      WHERE project=%(p)s AND tsv @@ t.q ORDER BY r LIMIT %(n)s),
    fused AS (
      SELECT id, sum(1.0 / (60 + r)) s
      FROM (SELECT * FROM vec UNION ALL SELECT * FROM kw) u GROUP BY id)
    SELECT source, page, content FROM fused JOIN chunks USING (id)
    ORDER BY s DESC LIMIT %(n)s"""
    with connect() as con:
        rows = con.execute(sql, args).fetchall()
    if not rows:
        return []
    scores = reranker().predict([(question, r[2]) for r in rows],
                                activation_fn=torch.nn.Sigmoid())
    ranked = sorted(zip(scores, rows), key=lambda x: -x[0])[:cfg["top_k"]]
    return [{"source": s, "page": p, "content": c, "score": round(float(x), 3)}
            for x, (s, p, c) in ranked if x >= cfg["min_score"]]


def list_documents(cfg: dict) -> list[dict]:
    docs = cfg["docs"]
    if not docs.is_dir():
        return []
    items = []
    for p in sorted(docs.iterdir()):
        if not p.is_file() or p.name == ".gitkeep":
            continue
        items.append({"name": p.name, "size": p.stat().st_size, "supported": p.suffix.lower() in LOADERS})
    return items


def delete_document(cfg: dict, source: str) -> dict:
    path = cfg["docs"] / source
    removed_file = False
    if path.is_file():
        path.unlink()
        removed_file = True
    with connect() as con:
        cur = con.execute("DELETE FROM chunks WHERE project=%s AND source=%s",
                          (cfg["name"], source))
        removed_chunks = cur.rowcount
    return {"source": source, "removed_file": removed_file, "removed_chunks": removed_chunks}
