"""Next-action experiment: does grounding in the policy graph help an open model?

Three prompt conditions per ABCD action point, same model:
  none  - dialogue history, workflow name, list of all actions
  text  - plus the raw guideline text of the workflow (text retrieval)
  graph - plus the workflow's steps read from the KG with SPARQL
          (order, conditions, end points, delegated actions)
Symbolic baselines that need no model run here:
  majority - most frequent next action given workflow and actions so far (train split)
  graph_rule - first required graph action not yet taken, else first allowed one

Usage:
  python3 -I code/llm_experiment.py build <project_dir> [n_convs]   # writes prompts and runs baselines
  python3 -I code/llm_experiment.py run <project_dir> <base_url> <model>  # calls an OpenAI-compatible
        endpoint, such as Ollama (http://localhost:11434/v1), vLLM, LM Studio or LiteLLM
  python3 -I code/llm_experiment.py score <project_dir>
For a reasoning model (name contains gpt-oss) the call asks for low reasoning effort and
allows 2,048 tokens; the answer is read from the message content only. Other models are
called exactly as before (12 tokens, first word).
"""
import collections
import gzip
import json
import random
import sys
import time
import urllib.request
from pathlib import Path

from rdflib import Graph

MODE, ROOT = sys.argv[1], Path(sys.argv[2])
DATA, KG, OUT = ROOT / "data" / "abcd", ROOT / "kg", ROOT / "results" / "llm"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "code"))

Q = """
PREFIX cspo: <https://w3id.org/cspolicy/ontology#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?wf ?idx ?act ?cond ?term ?ctext ?deleg WHERE {
  ?wf a cspo:Workflow ; cspo:hasStep ?s . ?s cspo:stepIndex ?idx .
  OPTIONAL { ?s cspo:invokesAction/skos:prefLabel ?act }
  OPTIONAL { ?s cspo:conditionText ?ctext }
  OPTIONAL { ?s cspo:delegatesTo/cspo:hasStep/cspo:invokesAction/skos:prefLabel ?deleg }
  BIND(EXISTS { ?s a cspo:ConditionalStep } AS ?cond)
  BIND(EXISTS { ?s a cspo:TerminationPoint } AS ?term)
} ORDER BY ?wf ?idx
"""


def load_graph_steps():
    g = Graph().parse(KG / "abcd-policy.ttl")
    steps = collections.defaultdict(dict)
    for wf, idx, act, cond, term, ctext, deleg in g.query(Q):
        w = str(wf).rsplit("/", 1)[1]
        s = steps[w].setdefault(int(idx), {"act": str(act) if act else None, "cond": bool(cond),
                                           "term": bool(term), "ctext": str(ctext) if ctext else None,
                                           "deleg": set()})
        if deleg:
            s["deleg"].add(str(deleg))
    return {w: [v for _, v in sorted(d.items())] for w, d in steps.items()}


def render_graph(steps):
    lines = []
    for i, s in enumerate(steps, 1):
        if not s["act"]:
            what = "talk to the customer (no system action)"
        else:
            what = s["act"]
        tag = []
        if s["cond"]:
            tag.append("only if: " + (s["ctext"] or "condition holds")[:120])
        else:
            tag.append("required")
        if s["deleg"]:
            tag.append("if needed, use another procedure: " + ", ".join(sorted(s["deleg"])))
        if s["term"]:
            tag.append("the conversation may end after this step")
        lines.append(f"{i}. {what} ({'; '.join(tag)})")
    return "\n".join(lines)


def action_points(conv):
    hist, taken, pts = [], [], []
    for t in conv["delexed"]:
        if t["speaker"] == "action":
            a = t["targets"][2]
            if not taken or taken[-1] != a:
                pts.append({"history": list(hist), "taken": list(taken), "gold": a})
                taken.append(a)
        else:
            hist.append(f"{t['speaker']}: {t['text']}")
    return pts


def build(n_convs):
    import re
    FAQ_PREFIX = re.compile(r"^(timing|pricing|policy|membership|boots|shirt|jeans|jacket)_(how_|other_)?\d$")
    d = json.load(gzip.open(DATA / "abcd_v1.1.json.gz"))
    guide = json.load(open(DATA / "guidelines.json"))
    onto = json.load(open(DATA / "ontology.json"))
    actions = sorted({a for t in onto["actions"].values() for a in t})
    gsteps = load_graph_steps()
    # map workflow id -> guideline text
    gflows = {k.lower().replace(" ", "_").replace("-", "_"): k for k in guide}
    gtext = {}
    for f in onto["intents"]["flows"]:
        for sid, sname in zip(onto["intents"]["subflows"][f], guide[gflows[f]]["subflows"]):
            sf = guide[gflows[f]]["subflows"][sname]
            gtext[sid] = "\n".join(f"- [{a['button']}] {a['text']} " + " ".join(a["subtext"]) for a in sf["actions"])

    def wf_of(c):
        m = FAQ_PREFIX.match(c["scenario"]["subflow"])
        return m.group(1) if m else c["scenario"]["subflow"]

    # majority baseline from train
    trans = collections.defaultdict(collections.Counter)
    for c in d["train"]:
        w = wf_of(c)
        for p in action_points(c):
            trans[(w, tuple(p["taken"]))][p["gold"]] += 1
            trans[(w, len(p["taken"]))][p["gold"]] += 1
    random.seed(17)
    test = [c for c in d["test"] if wf_of(c) in gsteps]
    sample = random.sample(test, min(n_convs, len(test)))
    rows = []
    for c in sample:
        w = wf_of(c)
        for k, p in enumerate(action_points(c)):
            base = ("You are a customer service agent. Choose the next system action.\n"
                    f"Customer issue (workflow): {w}\n"
                    f"Allowed system actions: {', '.join(actions)}\n"
                    f"Actions already taken: {', '.join(p['taken']) or 'none'}\n"
                    "Conversation so far:\n" + "\n".join(p["history"][-30:]) + "\n")
            tail = "\nAnswer with exactly one action name from the allowed list and nothing else."
            prompts = {
                "none": base + tail,
                "text": base + "\nCompany guideline for this issue:\n" + gtext.get(w, "") + "\n" + tail,
                "graph": base + "\nProcedure for this issue (from the policy knowledge graph):\n" + render_graph(gsteps[w]) + "\n" + tail,
            }
            maj = (trans.get((w, tuple(p["taken"]))) or trans.get((w, len(p["taken"]))) or collections.Counter({"pull-up-account": 1})).most_common(1)[0][0]
            req = [s["act"] for s in gsteps[w] if s["act"] and not s["cond"]]
            allowed = [s["act"] for s in gsteps[w] if s["act"]]
            rule = next((a for a in req if a not in p["taken"]), next((a for a in allowed if a not in p["taken"]), "pull-up-account"))
            rows.append({"conv": c["convo_id"], "k": k, "wf": w, "gold": p["gold"], "taken": p["taken"],
                         "prompts": prompts, "pred": {"majority": maj, "graph_rule": rule}})
    with open(OUT / "points.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    toks = sum(len(r["prompts"][m]) for r in rows for m in r["prompts"]) / 4
    print(json.dumps({"conversations": len(sample), "action_points": len(rows), "model_calls": 3 * len(rows),
                      "approx_prompt_tokens": int(toks)}))


def is_reasoning(model):
    """Reasoning models (gpt-oss) think before they answer, so they need room for that."""
    return "gpt-oss" in model.lower()


def call(base_url, model, prompt, vocab=None):
    req_body = {"model": model, "temperature": 0, "max_tokens": 12,
                "messages": [{"role": "user", "content": prompt}]}
    if is_reasoning(model):
        # Low effort keeps the hidden reasoning short; the answer still comes from
        # message.content, never from the reasoning text.
        req_body.update({"max_tokens": 2048, "reasoning_effort": "low"})
    body = json.dumps(req_body).encode()
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", body, {"Content-Type": "application/json"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                text = json.load(r)["choices"][0]["message"]["content"] or ""
            break
        except OSError as e:  # server busy or restarting: wait and retry
            if attempt == 4:
                raise
            print(f"retrying after error: {e}", flush=True)
            time.sleep(10 * (attempt + 1))
    if is_reasoning(model):
        # Accept "**pull-up-account**" or "Next action: pull-up-account": take the first
        # word that is a known action name, else the first word.
        words = [w.strip(".,`'\"*:()[]") for w in text.strip().split()]
        for w in words:
            if vocab and w in vocab:
                return w
        return words[0] if words else ""
    words = text.strip().split()
    return words[0].strip(".,`'\"") if words else ""


def run(base_url, model):
    rows = [json.loads(l) for l in open(OUT / "points.jsonl")]
    done_path = OUT / f"preds_{model.replace('/', '_').replace(':', '_')}.jsonl"
    done = {(json.loads(l)["conv"], json.loads(l)["k"]) for l in open(done_path)} if done_path.exists() else set()
    vocab = None
    if is_reasoning(model):
        vocab = {r["gold"] for r in rows} | {s["act"] for st in load_graph_steps().values() for s in st if s["act"]}
        print(f"{model}: reasoning model, low effort, up to 2048 tokens per answer", flush=True)
    empty = 0
    with open(done_path, "a") as fh:
        for i, r in enumerate(rows):
            if (r["conv"], r["k"]) in done:
                continue
            out = {"conv": r["conv"], "k": r["k"], "model": model}
            for cond, p in r["prompts"].items():
                out[cond] = call(base_url, model, p, vocab)
                empty += out[cond] == ""
            fh.write(json.dumps(out) + "\n"); fh.flush()
            if i % 50 == 0:
                print(f"{i}/{len(rows)}" + (f" ({empty} empty answers so far)" if vocab else ""), flush=True)


def score():
    rows = {(r["conv"], r["k"]): r for r in map(json.loads, open(OUT / "points.jsonl"))}
    gsteps = load_graph_steps()
    res = {}
    preds = {"baselines": [{"conv": r["conv"], "k": r["k"], **r["pred"]} for r in rows.values()]}
    for p in OUT.glob("preds_*.jsonl"):
        preds[p.stem[6:]] = [json.loads(l) for l in open(p)]
    for name, plist in preds.items():
        conds = [c for c in ("none", "text", "graph", "majority", "graph_rule") if c in plist[0]]
        for c in conds:
            acc = valid = n = 0
            for p in plist:
                r = rows[(p["conv"], p["k"])]
                allowed = {s["act"] for s in gsteps[r["wf"]] if s["act"]} | {a for s in gsteps[r["wf"]] for a in s["deleg"]}
                n += 1; acc += p[c] == r["gold"]; valid += p[c] in allowed and p[c] not in r["taken"]
            res[f"{name}/{c}"] = {"n": n, "accuracy": round(acc / n, 3), "policy_valid": round(valid / n, 3)}
    json.dump(res, open(OUT / "scores.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    if MODE == "build":
        build(int(sys.argv[3]) if len(sys.argv) > 3 else 300)
        score()
    elif MODE == "run":
        run(sys.argv[3], sys.argv[4])
    else:
        score()
