"""Each loader returns [(page_number, text)]. Add a file type by adding one entry."""
from pathlib import Path
from bs4 import BeautifulSoup
from docx import Document
from pypdf import PdfReader

def pdf(p: Path):
    return [(i, page.extract_text() or "") for i, page in enumerate(PdfReader(p).pages, 1)]

def word(p: Path):
    d = Document(p)
    rows = [" | ".join(c.text for c in r.cells) for t in d.tables for r in t.rows]
    return [(1, "\n".join([x.text for x in d.paragraphs] + rows))]

def text(p: Path):
    return [(1, p.read_text(encoding="utf-8", errors="ignore"))]

def html(p: Path):
    return [(1, BeautifulSoup(p.read_bytes(), "html.parser").get_text("\n"))]

LOADERS = {".pdf": pdf, ".docx": word, ".txt": text, ".md": text, ".html": html}
