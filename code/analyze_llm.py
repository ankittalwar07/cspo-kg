"""Paired analysis of the next-action runs: significance, confidence intervals and a graph guard.
Usage: python3 -I analyze_llm.py <project_dir>   (reads results/llm/preds_*.jsonl, writes results/llm/analysis.json)"""
import collections, json, math, random, sys
from pathlib import Path
from rdflib import Graph

ROOT = Path(sys.argv[1]); OUT = ROOT / "results" / "llm"
src = (ROOT / "code" / "llm_experiment.py").read_text()
Q = src.split('Q = """')[1].split('"""')[0]
g = Graph().parse(ROOT / "kg" / "abcd-policy.ttl")
steps = collections.defaultdict(dict)
for wf, idx, act, cond, term, ctext, deleg in g.query(Q):
    s = steps[str(wf).rsplit("/", 1)[1]].setdefault(int(idx), {"act": str(act) if act else None, "deleg": set()})
    if deleg:
        s["deleg"].add(str(deleg))
rows = {(r["conv"], r["k"]): r for r in map(json.loads, open(OUT / "points.jsonl"))}

def allowed(r):
    st = steps[r["wf"]].values()
    return {s["act"] for s in st if s["act"]} | {a for s in st for a in s["deleg"]}

def mcnemar(a, b):
    b01 = sum(1 for x, y in zip(a, b) if not x and y); b10 = sum(1 for x, y in zip(a, b) if x and not y)
    chi = (abs(b01 - b10) - 1) ** 2 / max(b01 + b10, 1)
    return {"b_only": b01, "a_only": b10, "chi2": round(chi, 1), "p": math.erfc(math.sqrt(chi / 2))}

def boot(a, b, convs_of, seed=0, reps=2000):
    by = collections.defaultdict(list)
    for i, c in enumerate(convs_of):
        by[c].append(i)
    keys = sorted(by); random.seed(seed); d = []
    for _ in range(reps):
        idx = [i for c in random.choices(keys, k=len(keys)) for i in by[c]]
        d.append(sum(b[i] - a[i] for i in idx) / len(idx))
    d.sort(); return [round(d[int(0.025 * reps)], 3), round(d[int(0.975 * reps) - 1], 3)]

res = {}
for pf in sorted(OUT.glob("preds_*.jsonl")):
    model = pf.stem[6:]; preds = [json.loads(l) for l in open(pf)]
    rs = [rows[(p["conv"], p["k"])] for p in preds]; n = len(preds)
    corr, val = {}, {}
    for c in ("none", "text", "graph", "majority", "graph_rule"):
        vals = [p[c] if c in p else r["pred"][c] for p, r in zip(preds, rs)]
        corr[c] = [v == r["gold"] for v, r in zip(vals, rs)]
        val[c] = [v in allowed(r) and v not in r["taken"] for v, r in zip(vals, rs)]
    m = {"n": n, "accuracy": {c: round(sum(v) / n, 3) for c, v in corr.items()},
         "policy_valid": {c: round(sum(v) / n, 3) for c, v in val.items()},
         "empty": {c: sum(p[c] == "" for p in preds) for c in ("none", "text", "graph")}}
    convs = [p["conv"] for p in preds]
    m["graph_vs_text"] = {"accuracy_mcnemar": mcnemar(corr["text"], corr["graph"]),
                          "accuracy_diff_ci95": boot(corr["text"], corr["graph"], convs),
                          "valid_mcnemar": mcnemar(val["text"], val["graph"]),
                          "valid_diff_ci95": boot(val["text"], val["graph"], convs)}
    guard = {}
    for c in ("none", "text", "graph"):
        xs = [p[c] if val[c][i] else r["pred"]["graph_rule"] for i, (p, r) in enumerate(zip(preds, rs))]
        guard[c] = {"accuracy": round(sum(x == r["gold"] for x, r in zip(xs, rs)) / n, 3),
                    "policy_valid": round(sum(x in allowed(r) and x not in r["taken"] for x, r in zip(xs, rs)) / n, 3),
                    "replaced": n - sum(val[c])}
    m["graph_guard"] = guard
    res[model] = m
json.dump(res, open(OUT / "analysis.json", "w"), indent=1)
print(json.dumps(res, indent=1))
