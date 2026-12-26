"""Check logged ABCD agent actions against the policy knowledge graph (v3).

Compares a naive linear baseline (kb.json action lists) with a graph-aware
check that reads workflows from the KG with SPARQL and honours conditional
steps, termination points and delegation to other workflows.
Run: python3 -I code/check_conformance.py <project_dir>
"""
import collections
import json
import sys
from pathlib import Path

from rdflib import Graph

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
KG = ROOT / "kg"
DATA = ROOT / "data" / "abcd"

pol = Graph().parse(KG / "abcd-policy.ttl")
pol.parse(KG / "cspo-ontology.ttl")
pol.parse(KG / "abcd-curation.ttl")
EFFECT = {str(a) for (a,) in pol.query("""
PREFIX cspo: <https://w3id.org/cspolicy/ontology#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?l WHERE { ?a a cspo:EffectAction ; skos:prefLabel ?l }""")}

Q_STEPS = """
PREFIX cspo: <https://w3id.org/cspolicy/ontology#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?wf ?idx ?act ?cond ?term WHERE {
  ?wf a cspo:Workflow ; cspo:hasStep ?s .
  ?s cspo:stepIndex ?idx .
  OPTIONAL { ?s cspo:invokesAction/skos:prefLabel ?act }
  BIND(EXISTS { ?s a cspo:ConditionalStep } AS ?cond)
  BIND(EXISTS { ?s a cspo:TerminationPoint } AS ?term)
} ORDER BY ?wf ?idx
"""
Q_DELEG = """
PREFIX cspo: <https://w3id.org/cspolicy/ontology#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?wf ?act WHERE {
  { ?wf cspo:hasStep/cspo:delegatesTo/cspo:hasStep/(cspo:invokesAction|cspo:mayInvokeAction)/skos:prefLabel ?act . }
  UNION { ?wf cspo:hasStep/cspo:mayInvokeAction/skos:prefLabel ?act . }
}
"""

wf_steps = collections.defaultdict(list)
for wf, idx, act, cond, term in pol.query(Q_STEPS):
    wf_steps[str(wf).rsplit("/", 1)[1]].append((int(idx), str(act) if act else None, bool(cond), bool(term)))
deleg = collections.defaultdict(set)
for wf, act in pol.query(Q_DELEG):
    deleg[str(wf).rsplit("/", 1)[1]].add(str(act))

kb = json.load(open(DATA / "kb.json"))


def dedupe(seq):
    return [a for i, a in enumerate(seq) if i == 0 or a != seq[i - 1]]


def in_order(req, seq):
    it = iter(seq)
    return all(x in it for x in req)


def graph_check(wf, seq):
    steps = wf_steps[wf]
    allowed = {a for _, a, _, _ in steps if a} | deleg[wf]
    # Termination points cut the workflow into segments. The agent may stop at any
    # termination point; once it enters a segment (runs one of its actions), every
    # unconditional action up to and including that segment is required, in order.
    segments = [[]]
    for _, act, cond, term in steps:
        if act and not cond:
            segments[-1].append(act)
        if term:
            segments.append([])
    entered = max([k for k, segm in enumerate(segments) if any(a in seq for a in segm)] + [0])
    required = [a for segm in segments[:entered + 1] for a in segm]
    extra = [a for a in seq if a not in allowed]
    if not in_order(required, seq):
        missing = [a for a in required if a not in seq]
        if not missing:
            return "out_of_order", extra
        return ("missing_required" if any(a in segments[0] for a in missing) else "missing_after_branch"), extra
    if extra:
        return "extra_action", extra
    stopped_early = entered < len(segments) - 1 and any(segments[entered + 1:])
    skipped_cond = any(c for _, a, c, _ in steps if a and a not in seq)
    return ("conformant_branch" if stopped_early or skipped_cond else "conformant"), extra


import gzip
from build_kg import FAQ_PREFIX  # noqa: E402

d = json.load(gzip.open(DATA / "abcd_v1.1.json.gz"))
rows = []
for split, convs in d.items():
    for c in convs:
        sf = c["scenario"]["subflow"]
        m = FAQ_PREFIX.match(sf)
        wf = m.group(1) if m else sf
        if wf not in wf_steps:
            continue
        seq = dedupe([t["targets"][2] for t in c["delexed"] if t["speaker"] == "action"])
        naive = "exact" if seq == kb.get(wf) else ("in_order" if wf in kb and in_order(kb[wf], seq) else "fail")
        label, extra = graph_check(wf, seq)
        # Risk view: did the agent change the order, account or money despite the gap?
        risk = None
        if label in ("missing_required", "missing_after_branch", "out_of_order"):
            risk = "acted_despite_gap" if any(a in EFFECT for a in seq) else "stopped_before_acting"
        rows.append({"id": c["convo_id"], "split": split, "wf": wf, "naive": naive, "graph": label, "risk": risk,
                     "extra": extra, "seq": seq, "tier": c["scenario"]["personal"].get("member_level")})

n = len(rows)
naive = collections.Counter(r["naive"] for r in rows)
graph = collections.Counter(r["graph"] for r in rows)
extra = collections.Counter(a for r in rows for a in r["extra"])
summary = {"conversations_checked": n, "naive": dict(naive), "graph": dict(graph),
           "naive_pass_rate": round((naive["exact"] + naive["in_order"]) / n, 3),
           "graph_pass_rate": round((graph["conformant"] + graph["conformant_branch"]) / n, 3),
           "top_extra_actions": extra.most_common(8),
           "risk": dict(collections.Counter(r["risk"] for r in rows if r["risk"])),
           "effect_actions": sorted(EFFECT)}
print(json.dumps(summary, indent=1))
(ROOT / "results").mkdir(exist_ok=True)
json.dump(summary, open(ROOT / "results" / "conformance_summary_v3.json", "w"), indent=1)
with open(ROOT / "results" / "conformance_rows_v3.jsonl", "w") as fh:
    for r in rows:
        fh.write(json.dumps(r) + "\n")
