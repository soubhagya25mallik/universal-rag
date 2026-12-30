import sys
from app.config import load_project
from app.store import ingest

print(ingest(load_project(sys.argv[1] if len(sys.argv) > 1 else "default")))
