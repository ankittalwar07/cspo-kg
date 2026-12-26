"""Extra analyses for the journal version, from files already in the project.
1. Ablation of the graph-aware conformance check (which graph constructs matter).
2. Conformance pass rate by ABCD flow.
3. Next-action accuracy by position in the conversation, per prompt and model.
Usage: python3 -I code/journal_analysis.py <project_dir>  -> results/journal/analysis.json
"""
import collections, json, sys
from pathlib import Path
from rdflib import Graph

ROOT = Path(sys.argv[1]); KG = ROOT / "kg"
pol = Graph().parse(KG / "abcd-policy.ttl")
Q_STEPS = """PREFIX cspo: <https://w3id.org/cspolicy/ontology#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?wf ?idx ?act ?cond ?term ?flow WHERE { ?wf a cspo:Workflow ; cspo:hasStep ?s . ?s cspo:stepIndex ?idx .
 OPTIONAL { ?s cspo:invokesAction/skos:prefLabel ?act } OPTIONAL { ?wf cspo:inFlow/skos:prefLabel ?flow }
 BIND(EXISTS { ?s a cspo:ConditionalStep } AS ?cond) BIND(EXISTS { ?s a cspo:TerminationPoint } AS ?term) } ORDER BY ?wf ?idx"""
Q_DELEG = """PREFIX cspo: <https://w3id.org/cspolicy/ontology#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?wf ?act WHERE { { ?wf cspo:hasStep/cspo:delegatesTo/cspo:hasStep/(cspo:invokesAction|cspo:mayInvokeAction)/skos:prefLabel ?act . }
 UNION { ?wf cspo:hasStep/cspo:mayInvokeAction/skos:prefLabel ?act . } }"""
steps, flow = collections.defaultdict(list), {}
for wf, idx, act, cond, term, fl in pol.query(Q_STEPS):
    w = str(wf).rsplit("/", 1)[1]
    steps[w].append((int(idx), str(act) if act else None, bool(cond), bool(term)))
    if fl: flow[w] = str(fl)
deleg = collections.defaultdict(set)
for wf, act in pol.query(Q_DELEG):
    deleg[str(wf).rsplit("/", 1)[1]].add(str(act))

def in_order(req, seq):
    it = iter(seq); return all(x in it for x in req)

def check(wf, seq, use_cond=True, use_term=True, use_deleg=True):
    st = steps[wf]
    allowed = {a for _, a, _, _ in st if a} | (deleg[wf] if use_deleg else set())
    segs = [[]]
    for _, act, cond, term in st:
        if act and (not cond or not use_cond): segs[-1].append(act)
        if term and use_term: segs.append([])
    entered = max([k for k, s in enumerate(segs) if any(a in seq for a in s)] + [0])
    required = [a for s in segs[:entered + 1] for a in s]
    if not in_order(required, seq): return False
    return not [a for a in seq if a not in allowed]

rows = [json.loads(l) for l in open(ROOT / "results" / "conformance_rows_v3.jsonl")]
n = len(rows); out = {"n": n}
variants = {"full": {}, "no_termination_points": {"use_term": False}, "no_conditional_steps": {"use_cond": False},
            "no_delegation": {"use_deleg": False}, "no_branching_constructs": {"use_cond": False, "use_term": False, "use_deleg": False}}
out["ablation_pass_rate"] = {k: round(sum(check(r["wf"], r["seq"], **v) for r in rows) / n, 3) for k, v in variants.items()}
out["linear_baseline_pass_rate"] = round(sum(r["naive"] != "fail" for r in rows) / n, 3)
byflow = collections.defaultdict(lambda: [0, 0, 0])
for r in rows:
    f = flow.get(r["wf"], "unknown"); byflow[f][0] += 1
    byflow[f][1] += r["graph"] in ("conformant", "conformant_branch"); byflow[f][2] += r["naive"] != "fail"
out["by_flow"] = {f: {"conversations": a, "graph_pass": round(b / a, 3), "linear_pass": round(c / a, 3)} for f, (a, b, c) in sorted(byflow.items())}
# next action by position
pts = {(r["conv"], r["k"]): r for r in map(json.loads, open(ROOT / "results" / "llm" / "points.jsonl"))}
pos = {}
for pf in sorted((ROOT / "results" / "llm").glob("preds_*.jsonl")):
    m = pf.stem[6:]; acc = collections.defaultdict(lambda: [0, 0])
    for p in map(json.loads, open(pf)):
        r = pts[(p["conv"], p["k"])]; b = "first action" if p["k"] == 0 else ("actions 2 to 3" if p["k"] <= 2 else "action 4 or later")
        for c in ("none", "text", "graph"):
            acc[(b, c)][0] += 1; acc[(b, c)][1] += p[c] == r["gold"]
        for c in ("majority", "graph_rule"):
            acc[(b, c)][0] += 1; acc[(b, c)][1] += r["pred"][c] == r["gold"]
    pos[m] = {f"{b}/{c}": {"n": a, "accuracy": round(h / a, 3)} for (b, c), (a, h) in sorted(acc.items())}
out["accuracy_by_position"] = pos
# graph-grounded LLM against the graph rule, per position bucket (exact McNemar)
from math import comb
def exact_p(b, c):
    n = b + c; return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)
vs = {}
for pf in sorted((ROOT / "results" / "llm").glob("preds_*.jsonl")):
    m = pf.stem[6:]; cnt = collections.defaultdict(lambda: [0, 0])
    for p in map(json.loads, open(pf)):
        r = pts[(p["conv"], p["k"])]; b = "first action" if p["k"] == 0 else ("actions 2 to 3" if p["k"] <= 2 else "action 4 or later")
        g, rr = p["graph"] == r["gold"], r["pred"]["graph_rule"] == r["gold"]
        cnt[b][0] += g and not rr; cnt[b][1] += rr and not g
    vs[m] = {b: {"llm_only": x, "rule_only": y, "p_exact": round(exact_p(x, y), 4)} for b, (x, y) in cnt.items()}
out["graph_llm_vs_graph_rule_by_position"] = vs
json.dump(out, open(ROOT / "results" / "journal" / "analysis.json", "w"), indent=1)
print(json.dumps(out, indent=1))
