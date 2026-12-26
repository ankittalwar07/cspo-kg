"""Validate the policy graphs and trace graphs with SHACL.

Core shapes (kg/cspo-shapes.ttl) check the resource's structure. Audit shapes
(kg/cspo-audit-shapes.ttl) report findings about logged behaviour, such as STAR
events that realize a reply outside the task's procedure.
Run: python3 -I code/validate_shacl.py <project_dir>
"""
import collections
import json
import sys
import time
from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Namespace

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
KG = ROOT / "kg"
SH = Namespace("http://www.w3.org/ns/shacl#")
core = Graph().parse(KG / "cspo-shapes.ttl")
audit = Graph().parse(KG / "cspo-audit-shapes.ttl")
out = {}
for name, files in {"abcd": ["abcd-policy.ttl", "abcd-curation.ttl", "abcd-traces.ttl"],
                    "star": ["star-policy.ttl", "star-traces.ttl"]}.items():
    g = Graph().parse(KG / "cspo-ontology.ttl")
    for f in files:
        g.parse(KG / f)
    for label, shapes in (("core", core), ("audit", audit)):
        t = time.time()
        # No inference: rdfs:range would otherwise type any linked node (even a missing step) as a Step.
        # sh:class still follows rdfs:subClassOf in the loaded ontology.
        ok, rep, _ = validate(g, shacl_graph=shapes, inference="none",
                              allow_warnings=True)
        sev = collections.Counter(str(s).rsplit("#", 1)[1] for s in rep.objects(None, SH.resultSeverity))
        kinds = collections.Counter()
        for r in rep.subjects(SH.resultSeverity, None):
            path = rep.value(r, SH.resultPath)
            comp = rep.value(r, SH.sourceConstraintComponent)
            kinds[f"{str(path).rsplit('#', 1)[-1] if path else '-'} {str(comp).rsplit('#', 1)[-1]}"] += 1
        out[f"{name}/{label}"] = {"triples": len(g), "conforms": bool(ok), "results": dict(sev),
                                  "by_constraint": dict(kinds.most_common(10)),
                                  "seconds": round(time.time() - t, 1)}
        print(name, label, out[f"{name}/{label}"], flush=True)
(ROOT / "results" / "shacl").mkdir(parents=True, exist_ok=True)
json.dump(out, open(ROOT / "results" / "shacl" / "shacl_summary.json", "w"), indent=1)
