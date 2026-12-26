"""Map the STAR dataset (Mosig et al. 2020, MIT license) into CSPO and check
its wizard actions against the task graphs.

Outputs: kg/star-policy.ttl, kg/star-traces.ttl, results/star_conformance_v2.json
Run: python3 -I code/build_star.py <project_dir>
"""
import collections
import io
import json
import sys
import tarfile
from pathlib import Path

from rdflib import RDF, Graph, Literal, Namespace
from rdflib.namespace import SKOS

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
BASE = "https://w3id.org/cspolicy/"
CSPO = Namespace(BASE + "ontology#")
RES = Namespace(BASE + "star/")
VIRTUAL = {"query_success", "query_failure", "info_missing", "info_missing2", "available", "unavailable"}
# Booking tasks query twice: a check (available or unavailable) and a booking (success or failure).
BRANCH_OF = {"available": "query_check", "unavailable": "query_check"}


def query_nodes(nodes):
    return {n for n in nodes if n.startswith("query") and n not in VIRTUAL}


def branch_source(v, nodes):
    """The query node whose result a virtual branch node reports."""
    if v in BRANCH_OF:
        return BRANCH_OF[v]
    if v in ("query_success", "query_failure"):
        return "query_book" if "query_book" in nodes else "query"
    return None
GENERIC = {"hello", "anything_else", "out_of_scope", "goodbye_1", "goodbye_2", "ask_name", "custom"}


def is_generic(label):
    return label in GENERIC or label.endswith("_bye")

tf = tarfile.open(ROOT / "data" / "star" / "star_tasks_dialogues.tgz")
tasks, dialogues = {}, []
for m in tf.getmembers():
    if not m.isfile():
        continue
    data = json.load(io.TextIOWrapper(tf.extractfile(m), encoding="utf-8"))
    if m.name.startswith("tasks/") and m.name.count("/") == 2 and m.name.endswith(".json") \
            and Path(m.name).stem == Path(m.name).parent.name:
        tasks[data["task"]] = data
    elif m.name.startswith("dialogues/"):
        dialogues.append(data)

pol = Graph(); pol.bind("cspo", CSPO); pol.bind("star", RES); pol.bind("skos", SKOS)
depth_of = {}
stats = collections.Counter()
for task, spec in tasks.items():
    g = spec["graph"]
    domain = task.split("_")[0]
    fu = RES["flow/" + domain]
    pol.add((fu, RDF.type, CSPO.Flow)); pol.add((fu, SKOS.prefLabel, Literal(domain)))
    wu = RES["workflow/" + task]
    pol.add((wu, RDF.type, CSPO.Workflow)); pol.add((wu, CSPO.inFlow, fu)); pol.add((wu, SKOS.prefLabel, Literal(task)))
    stats["workflows"] += 1
    nodes = set(g) | set(g.values())
    # Breadth-first order from "hello"; virtual branch nodes join at their own depth.
    depth = {"hello": 0}; frontier = ["hello"]
    while frontier:
        nxt = []
        for n in frontier:
            if n in g and g[n] not in depth:
                depth[g[n]] = depth[n] + 1; nxt.append(g[n])
        for v in sorted(VIRTUAL & nodes):
            src = branch_source(v, nodes)
            if v not in depth and v in g and src in depth:
                depth[v] = depth[src] + 1; nxt.append(v)
            elif v.startswith("info_missing") and v not in depth and v in g:
                depth[v] = 1; nxt.append(v)
        frontier = nxt
    for n in sorted(nodes):
        depth.setdefault(n, max(depth.values()) + 1)
    depth_of[task] = depth
    act = RES[f"action/{task}-query"]
    pol.add((act, RDF.type, CSPO.KBQueryAction)); pol.add((act, SKOS.prefLabel, Literal(f"{task} query")))
    for n in nodes:
        su = RES[f"step/{task}/{n}"]
        pol.add((wu, CSPO.hasStep, su)); pol.add((su, RDF.type, CSPO.Step)); stats["steps"] += 1
        pol.add((su, CSPO.stepIndex, Literal(depth[n])))
        pol.add((su, CSPO.guidanceText, Literal(spec["replies"].get(n, n))))
        if n in query_nodes(nodes):
            pol.add((su, CSPO.invokesAction, act))
        else:
            pol.add((su, RDF.type, CSPO.CommunicationStep))
        if n in VIRTUAL:
            pol.add((su, RDF.type, CSPO.ConditionalStep)); stats["conditional"] += 1
            pol.add((su, CSPO.conditionText, Literal(spec["replies"].get(n, n))))
        if n in g:
            pol.add((su, CSPO.nextStep, RES[f"step/{task}/{g[n]}"]))
        else:
            pol.add((su, RDF.type, CSPO.TerminationPoint)); stats["termination"] += 1
    # Replies outside the flowchart are optional responses the agent may give at any point.
    # Generic replies (greetings, goodbyes, out of scope) are optional in every task.
    for n in (set(spec["replies"]) | GENERIC) - nodes - VIRTUAL:
        su = RES[f"step/{task}/{n}"]
        pol.add((wu, CSPO.hasStep, su)); pol.add((su, RDF.type, CSPO.OptionalStep))
        pol.add((su, RDF.type, CSPO.CommunicationStep))
        pol.add((su, CSPO.guidanceText, Literal(spec["replies"].get(n, n)))); stats["optional"] += 1
pol.serialize(ROOT / "kg" / "star-policy.ttl", format="turtle")


def allowed_next(g, a):
    out = set()
    nodes = set(g) | set(g.values())
    if a in g:
        out.add(g[a])
        if g[a] in VIRTUAL and g[a] in g:
            out.add(g[g[a]])
    if a in query_nodes(nodes):
        out |= {g[v] for v in VIRTUAL if v in g and branch_source(v, nodes) == a}
    out |= {g[v] for v in ("info_missing", "info_missing2") if v in g}  # user can fail to recall at any time
    return out


tr = Graph(); tr.bind("cspo", CSPO); tr.bind("star", RES)
res = collections.Counter(); by_happy = collections.defaultdict(collections.Counter)
for d in dialogues:
    sc = d["Scenario"]
    if sc.get("MultiTask") or len(sc["WizardCapabilities"]) != 1:
        continue
    task = sc["WizardCapabilities"][0]["Task"]
    if task not in tasks:
        continue
    g = tasks[task]["graph"]
    labels = []
    for e in d["Events"]:
        if e["Agent"] != "Wizard":
            continue
        if e["Action"] == "pick_suggestion" and e.get("ActionLabel"):
            labels.append(e["ActionLabel"])
        elif e["Action"] == "query":
            qn = query_nodes(set(g) | set(g.values()))
            if "query" in qn:
                labels.append("query")
            else:  # booking task: the query's RequestType says whether it checks or books
                rt = "".join(str(v) for c in e.get("Constraints") or [] for k, v in c.items() if k == "RequestType")
                labels.append("query_book" if "book" in rt.lower() else "query_check")
    seq = [x for i, x in enumerate(labels) if i == 0 or x != labels[i - 1]]
    cu = RES[f"conversation/{d['DialogueID']}"]
    tr.add((cu, RDF.type, CSPO.Conversation)); tr.add((cu, CSPO.followsWorkflow, RES["workflow/" + task]))
    tr.add((cu, CSPO.intentLabel, Literal(task)))
    prev = None
    for j, lab in enumerate(seq):
        eu = RES[f"conversation/{d['DialogueID']}/event/{j}"]
        tr.add((eu, RDF.type, CSPO.ActionEvent)); tr.add((eu, CSPO.partOfConversation, cu))
        tr.add((eu, CSPO.eventIndex, Literal(j)))
        tr.add((eu, CSPO.realizesStep, RES[f"step/{task}/{lab}"]))
        if lab.startswith("query") and lab not in VIRTUAL:
            tr.add((eu, CSPO.executesAction, RES[f"action/{task}-query"]))
        if prev is not None:
            tr.add((prev, CSPO.nextEvent, eu))
        prev = eu
    optional = set(tasks[task]["replies"]) - set(depth_of[task])
    core = [x for x in seq if not is_generic(x) and x not in optional]
    known = [x for x in core if x in depth_of[task]]
    qn = query_nodes(set(g) | set(g.values()))
    edge_ok = all(b in allowed_next(g, a) or (b in qn and b in core[:i + 1])
                  for i, (a, b) in enumerate(zip(core, core[1:])))
    # A repeated query starts a new search loop, so depth may reset at a query.
    order_ok, last, seen = True, -1, set()
    for x in known:
        dx = depth_of[task][x]
        if x in qn and x in seen:
            last = dx; continue
        seen.add(x)
        if dx < last:
            order_ok = False; break
        last = dx
    label = "edge_valid" if edge_ok else ("order_consistent" if order_ok else "deviation")
    if len(known) < len(core):
        label = "off_schema_label"
    res[label] += 1; by_happy[sc.get("Happy")][label] += 1; res["checked"] += 1
tr.serialize(ROOT / "kg" / "star-traces.ttl", format="turtle")
out = {"policy": dict(stats), "policy_triples": len(pol), "trace_triples": len(tr),
       "conformance": dict(res), "by_happy_flag": {str(k): dict(v) for k, v in by_happy.items()}}
(ROOT / "results").mkdir(exist_ok=True)
json.dump(out, open(ROOT / "results" / "star_conformance_v2.json", "w"), indent=1)
print(json.dumps(out, indent=1))
