"""Build the ABCD customer-service policy knowledge graph (v0).

Inputs: ABCD v1.1 files (MIT license) in data/abcd/.
Outputs (kg/): cspo-ontology.ttl (TBox), abcd-policy.ttl (workflows, steps,
actions, slots, branches), abcd-traces.ttl (logged agent actions as PROV-O).
Run: python3 -I code/build_kg.py <project_dir>
"""
import gzip
import json
import re
import sys
from pathlib import Path

from rdflib import RDF, RDFS, OWL, XSD, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, PROV, SKOS

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
DATA = ROOT / "data" / "abcd"
OUT = ROOT / "kg"
OUT.mkdir(exist_ok=True)

# Placeholder base. A persistent w3id.org namespace needs the author's own
# registration later; swap BASE then.
BASE = "https://w3id.org/cspolicy/"
CSPO = Namespace(BASE + "ontology#")
RES = Namespace(BASE + "abcd/")

BUTTON_TO_ACTION = {
    "Pull up Account": "pull-up-account", "Verify Identity": "verify-identity",
    "Validate Purchase": "validate-purchase", "Ask the Oracle": "ask-the-oracle",
    "Make Password": "make-password", "Promo Code": "promo-code",
    "Subscription Status": "subscription-status", "Offer Refund": "offer-refund",
    "Make Purchase": "make-purchase", "Record Reason": "record-reason",
    "Enter Details": "enter-details", "Enter Detail": "enter-details",
    "Shipping Status": "shipping-status", "Update Order": "update-order",
    "Update Account": "update-account", "Send Link": "send-link",
    "Notify Internal Team": "notify-team", "Membership Privileges": "membership",
    "Search FAQ": "search-faq", "Select Answer": "select-faq",
    "Instructions": "instructions", "Log Out/In": "log-out-in", "Try Again": "try-again",
    "Boots": "search-boots", "Jacket": "search-jacket", "Jeans": "search-jeans",
    "Shirt": "search-shirt", "Membership": "search-membership", "Policy": "search-policy",
    "Pricing": "search-pricing", "Timing": "search-timing",
}
TYPE_CLASS = {"kb query": "KBQueryAction", "interaction": "InteractionAction",
              "faq/policy": "FAQPolicyAction", "communication": "CommunicationStep"}
COND = re.compile(r"\s*(\(only if|(\(option [a-z]\)\s*)?(if|alternatively|option\s*\d|optional)\b)", re.I)
GATE = re.compile(r"skip the following|skip the next step|go to the next step|move to the next step|too late|only applies to futur|skip to the", re.I)
# Curation layer (author judgment, kept apart from the extracted graph): actions that change
# the customer's order, account or money. Running one of these after skipping a required
# check is a higher-risk deviation than stopping early.
EFFECT_ACTIONS = ["offer-refund", "make-purchase", "update-order", "update-account", "promo-code", "make-password"]
FAQ_PREFIX = re.compile(r"^(timing|pricing|policy|membership|boots|shirt|jeans|jacket)_(how_|other_)?\d$")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def tbox():
    t = Graph()
    t.bind("cspo", CSPO); t.bind("skos", SKOS); t.bind("prov", PROV); t.bind("dcterms", DCTERMS)
    onto = URIRef(BASE + "ontology")
    t.add((onto, RDF.type, OWL.Ontology))
    t.add((onto, RDFS.label, Literal("Customer Service Policy Ontology (CSPO)", lang="en")))
    t.add((onto, DCTERMS.license, URIRef("https://creativecommons.org/licenses/by/4.0/")))
    t.add((onto, OWL.versionInfo, Literal("0.2")))
    classes = {
        "Flow": "A top-level customer intent family, such as Product Defect.",
        "Workflow": "A procedure an agent follows for one customer intent (ABCD subflow).",
        "Step": "One ordered instruction inside a workflow.",
        "ConditionalStep": "A step the agent takes only when a stated condition holds.",
        "OptionalStep": "A response the agent may give at any point; it is outside the main flow.",
        "AlternativeStep": "One of several interchangeable options, tried in any order until one works.",
        "TerminationPoint": "A step after which the guideline allows the conversation to end.",
        "Action": "A system action an agent can trigger (button).",
        "KBQueryAction": "An action that queries a knowledge base.",
        "InteractionAction": "An action that changes or records customer data.",
        "FAQPolicyAction": "An action that looks up policy or FAQ content.",
        "CommunicationStep": "A step carried out by talking to the customer, with no system action.",
        "Slot": "A value an action takes as input.",
        "Conversation": "One logged support conversation.",
        "ActionEvent": "A logged execution of an action inside a conversation.",
        "MembershipLevel": "A customer loyalty tier that conditions policy.",
        "DecisionGate": "A step whose outcome decides whether the following steps happen (for example a shipping status or eligibility check).",
        "EffectAction": "An action that changes the customer's order, account or money (curated).",
    }
    for c, d in classes.items():
        t.add((CSPO[c], RDF.type, OWL.Class)); t.add((CSPO[c], RDFS.comment, Literal(d, lang="en")))
    for c in ("KBQueryAction", "InteractionAction", "FAQPolicyAction", "EffectAction"):
        t.add((CSPO[c], RDFS.subClassOf, CSPO.Action))
    for c in ("ConditionalStep", "AlternativeStep", "OptionalStep", "TerminationPoint", "CommunicationStep", "DecisionGate"):
        t.add((CSPO[c], RDFS.subClassOf, CSPO.Step))
    t.add((CSPO.ActionEvent, RDFS.subClassOf, PROV.Activity))
    t.add((CSPO.Conversation, RDFS.subClassOf, PROV.Activity))
    obj = {"inFlow": ("Workflow", "Flow"), "hasStep": ("Workflow", "Step"),
           "nextStep": ("Step", "Step"), "invokesAction": ("Step", "Action"), "mayInvokeAction": ("Step", "Action"),
           "takesSlot": ("Action", "Slot"), "delegatesTo": ("Step", "Workflow"),
           "followsWorkflow": ("Conversation", "Workflow"), "partOfConversation": ("ActionEvent", "Conversation"),
           "executesAction": ("ActionEvent", "Action"), "realizesStep": ("ActionEvent", "Step"), "nextEvent": ("ActionEvent", "ActionEvent"),
           "customerTier": ("Conversation", "MembershipLevel")}
    for p, (d, r) in obj.items():
        t.add((CSPO[p], RDF.type, OWL.ObjectProperty)); t.add((CSPO[p], RDFS.domain, CSPO[d])); t.add((CSPO[p], RDFS.range, CSPO[r]))
    dat = {"stepIndex": XSD.integer, "guidanceText": XSD.string, "conditionText": XSD.string,
           "eventIndex": XSD.integer, "dataSplit": XSD.string, "intentLabel": XSD.string}
    for p, r in dat.items():
        t.add((CSPO[p], RDF.type, OWL.DatatypeProperty)); t.add((CSPO[p], RDFS.range, r))
    return t


def abox():
    g_json = json.load(open(DATA / "guidelines.json"))
    o_json = json.load(open(DATA / "ontology.json"))
    a = Graph(); a.bind("cspo", CSPO); a.bind("abcd", RES); a.bind("skos", SKOS)
    for typ, acts in o_json["actions"].items():
        for act, slots in acts.items():
            au = RES["action/" + act]
            a.add((au, RDF.type, CSPO[{"kb_query": "KBQueryAction", "interaction": "InteractionAction",
                                        "faq_policy": "FAQPolicyAction"}[typ]]))
            a.add((au, SKOS.prefLabel, Literal(act)))
            for s in slots:
                su = RES["slot/" + s]
                a.add((su, RDF.type, CSPO.Slot)); a.add((su, SKOS.prefLabel, Literal(s)))
                a.add((au, CSPO.takesSlot, su))
    for lvl in ("guest", "bronze", "silver", "gold"):
        a.add((RES["tier/" + lvl], RDF.type, CSPO.MembershipLevel))
    gflows = {k.lower().replace(" ", "_").replace("-", "_"): k for k in g_json}
    name_to_id = {}
    for f in o_json["intents"]["flows"]:
        gf = g_json[gflows[f]]
        for sid, sname in zip(o_json["intents"]["subflows"][f], gf["subflows"]):
            name_to_id[sname.lower()] = sid
    stats = {"workflows": 0, "steps": 0, "conditional": 0, "termination": 0, "delegations": 0}
    for f in o_json["intents"]["flows"]:
        gf = g_json[gflows[f]]
        fu = RES["flow/" + f]
        a.add((fu, RDF.type, CSPO.Flow)); a.add((fu, SKOS.prefLabel, Literal(gflows[f])))
        a.add((fu, SKOS.definition, Literal(gf["description"])))
        for sid, sname in zip(o_json["intents"]["subflows"][f], gf["subflows"]):
            sf = gf["subflows"][sname]
            wu = RES["workflow/" + sid]
            a.add((wu, RDF.type, CSPO.Workflow)); a.add((wu, CSPO.inFlow, fu))
            a.add((wu, SKOS.prefLabel, Literal(sname)))
            stats["workflows"] += 1
            prev = None
            first_branch_seen = False
            gate_text = None  # set when the previous step is a decision gate
            for i, st in enumerate(sf["actions"]):
                su = RES[f"step/{sid}/{i}"]
                a.add((su, RDF.type, CSPO.Step)); a.add((wu, CSPO.hasStep, su))
                a.add((su, CSPO.stepIndex, Literal(i)))
                text = " ".join([st["text"]] + st["subtext"])
                a.add((su, CSPO.guidanceText, Literal(text)))
                stats["steps"] += 1
                if st["type"] == "communication" or st["button"] in ("N/A", "End Conversation"):
                    a.add((su, RDF.type, CSPO.CommunicationStep))
                act = BUTTON_TO_ACTION.get(st["button"])
                if act and st["type"] != "communication":
                    a.add((su, CSPO.invokesAction, RES["action/" + act]))
                if re.match(r"\s*option\s*\d", st["text"], re.I):
                    a.add((su, RDF.type, CSPO.AlternativeStep))
                    stats["alternatives"] = stats.get("alternatives", 0) + 1
                if COND.match(st["text"]):
                    a.add((su, RDF.type, CSPO.ConditionalStep))
                    a.add((su, CSPO.conditionText, Literal(st["text"])))
                    stats["conditional"] += 1
                is_cond = bool(COND.match(st["text"]))
                if gate_text and not is_cond:
                    # The previous step decides whether this one happens at all (v0.2 rule).
                    a.add((su, RDF.type, CSPO.ConditionalStep)); a.add((su, CSPO.conditionText, Literal(gate_text)))
                    stats["conditional"] += 1; stats["gated"] = stats.get("gated", 0) + 1
                    is_cond = True
                gate_text = None
                if GATE.search(text) and st["button"] != "End Conversation":
                    # A decision gate: the guideline lets the agent stop or skip after it.
                    a.add((su, RDF.type, CSPO.DecisionGate)); a.add((su, RDF.type, CSPO.TerminationPoint))
                    stats["termination"] += 1; stats["gates"] = stats.get("gates", 0) + 1
                    gate_text = text
                if is_cond and prev is not None and not first_branch_seen:
                    # The agent may legitimately finish before a conditional tail.
                    a.add((prev, RDF.type, CSPO.TerminationPoint)); stats["termination"] += 1
                if is_cond:
                    first_branch_seen = True
                if "end conversation" in text.lower() and prev is not None:
                    a.add((prev, RDF.type, CSPO.TerminationPoint)); stats["termination"] += 1
                for b in re.findall(r"\[([^\]]+)\]", " ".join(st["subtext"])):
                    extra_act = BUTTON_TO_ACTION.get(b.strip())
                    if extra_act and extra_act != act:
                        a.add((su, CSPO.mayInvokeAction, RES["action/" + extra_act]))
                for m in re.finditer(r"(?:use|follow) the '?([A-Z][\w\- ]+?)'? (?:sub)?flow", text):
                    target = name_to_id.get(m.group(1).strip().lower())
                    if target:
                        a.add((su, CSPO.delegatesTo, RES["workflow/" + target])); stats["delegations"] += 1
                if prev is not None:
                    a.add((prev, CSPO.nextStep, su))
                prev = su
    return a, stats


def traces():
    d = json.load(gzip.open(DATA / "abcd_v1.1.json.gz"))
    t = Graph(); t.bind("cspo", CSPO); t.bind("abcd", RES); t.bind("prov", PROV)
    n_conv = n_ev = n_unlinked = 0
    o_json = json.load(open(DATA / "ontology.json"))
    known = {sid for f in o_json["intents"]["flows"] for sid in o_json["intents"]["subflows"][f]}
    for split, convs in d.items():
        for c in convs:
            sf = c["scenario"]["subflow"]
            m = FAQ_PREFIX.match(sf)
            wf = m.group(1) if m else sf
            cu = RES[f"conversation/{c['convo_id']}"]
            t.add((cu, RDF.type, CSPO.Conversation)); t.add((cu, CSPO["dataSplit"], Literal(split)))
            t.add((cu, CSPO.intentLabel, Literal(sf)))
            if wf in known:  # a few logged labels have no guideline; keep the label, link nothing
                t.add((cu, CSPO.followsWorkflow, RES["workflow/" + wf]))
            else:
                n_unlinked += 1
            lvl = c["scenario"]["personal"].get("member_level")
            if lvl:
                t.add((cu, CSPO.customerTier, RES["tier/" + lvl]))
            n_conv += 1
            prev = None; j = 0
            for turn in c["delexed"]:
                if turn["speaker"] != "action":
                    continue
                eu = RES[f"conversation/{c['convo_id']}/event/{j}"]
                t.add((eu, RDF.type, CSPO.ActionEvent)); t.add((eu, CSPO.partOfConversation, cu))
                t.add((eu, CSPO.executesAction, RES["action/" + turn["targets"][2]]))
                t.add((eu, CSPO.eventIndex, Literal(j)))
                if prev is not None:
                    t.add((prev, CSPO.nextEvent, eu))
                prev = eu; j += 1; n_ev += 1
    return t, {"conversations": n_conv, "events": n_ev, "unlinked_conversations": n_unlinked}


def curation():
    c = Graph(); c.bind("cspo", CSPO); c.bind("abcd", RES); c.bind("prov", PROV); c.bind("dcterms", DCTERMS)
    doc = URIRef(BASE + "abcd/curation")
    c.add((doc, RDF.type, PROV.Entity))
    c.add((doc, DCTERMS.description, Literal("Manual curation layer over the extracted ABCD policy graph.", lang="en")))
    for act in EFFECT_ACTIONS:
        c.add((RES["action/" + act], RDF.type, CSPO.EffectAction))
        c.add((RES["action/" + act], PROV.wasDerivedFrom, doc))
    return c


if __name__ == "__main__":
    T = tbox(); T.serialize(OUT / "cspo-ontology.ttl", format="turtle")
    A, s1 = abox(); A.serialize(OUT / "abcd-policy.ttl", format="turtle")
    C = curation(); C.serialize(OUT / "abcd-curation.ttl", format="turtle")
    X, s2 = traces(); X.serialize(OUT / "abcd-traces.ttl", format="turtle")
    print(json.dumps({**s1, **s2, "policy_triples": len(A), "trace_triples": len(X), "tbox_triples": len(T)}))
