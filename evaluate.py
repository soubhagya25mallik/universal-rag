"""Usage: python evaluate.py <project>. Reports retrieval hit rate and refusal accuracy."""
import json, sys
from app.config import PROJECTS, load_project
from app.graph import rag, NOT_FOUND

name = sys.argv[1] if len(sys.argv) > 1 else "default"
cfg = load_project(name)
lines = (PROJECTS / name / "evals.jsonl").read_text(encoding="utf-8").splitlines()
results = {}
for case in map(json.loads, filter(str.strip, lines)):
    out = rag.invoke({"cfg": cfg, "question": case["question"]})
    expected = case.get("source")  # null means the app should refuse
    kind = "retrieval" if expected else "refusal"
    ok = (any(c["source"] == expected for c in out.get("chunks", [])) if expected
          else NOT_FOUND in out["answer"])
    results.setdefault(kind, []).append(ok)
    print("PASS" if ok else "FAIL", case["question"])
for kind, r in results.items():
    print(f"{kind}: {sum(r)}/{len(r)}")
