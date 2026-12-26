"""Run the competency-question SPARQL queries (queries/*.rq) over all graphs.

Uses pyoxigraph, an in-memory RDF store. Writes results/cq/<query>.csv and
results/cq/cq_summary.json (row counts and run times).
Run: python3 -I code/run_cqs.py <project_dir>
"""
import csv
import json
import sys
import time
from pathlib import Path

from pyoxigraph import RdfFormat, Store

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
store = Store()
t0 = time.time()
for f in sorted((ROOT / "kg").glob("*.ttl")):
    if "shapes" in f.name:
        continue
    store.bulk_load(path=str(f), format=RdfFormat.TURTLE)
summary = {"triples": len(store), "load_seconds": round(time.time() - t0, 1), "queries": {}}
out = ROOT / "results" / "cq"
out.mkdir(parents=True, exist_ok=True)


def cell(v):
    if v is None:
        return ""
    return v.value


for q in sorted((ROOT / "queries").glob("*.rq")):
    t = time.time()
    res = store.query(q.read_text())
    names = [v.value for v in res.variables]
    rows = [[cell(r[n]) for n in names] for r in res]
    with open(out / (q.stem + ".csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(names); w.writerows(rows)
    summary["queries"][q.stem] = {"rows": len(rows), "seconds": round(time.time() - t, 2), "first_rows": rows[:5]}
    print(q.stem, len(rows), round(time.time() - t, 2), rows[:4], flush=True)
json.dump(summary, open(out / "cq_summary.json", "w"), indent=1)
print("triples", summary["triples"])
