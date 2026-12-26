"""Write docs/index.html, a plain HTML reference for the CSPO ontology, from kg/cspo-ontology.ttl.
Usage: python3 scripts/make_docs.py <repo_dir>"""
import html, sys
from pathlib import Path
from rdflib import Graph, RDF, RDFS, OWL, URIRef

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
g = Graph().parse(root / "kg" / "cspo-ontology.ttl")
NS = "https://w3id.org/cspolicy/ontology#"
def short(u):
    u = str(u)
    for p, ns in (("cspo:", NS), ("prov:", "http://www.w3.org/ns/prov#"), ("xsd:", "http://www.w3.org/2001/XMLSchema#"),
                  ("skos:", "http://www.w3.org/2004/02/skos/core#")):
        if u.startswith(ns): return p + u[len(ns):]
    return u
def rows(kind):
    out = []
    for s in sorted(set(g.subjects(RDF.type, kind)), key=str):
        if not str(s).startswith(NS): continue
        name = str(s)[len(NS):]
        cells = [f'<td id="{name}"><code>cspo:{name}</code></td>',
                 f"<td>{html.escape(str(g.value(s, RDFS.comment) or ''))}</td>"]
        rel = []
        for p, label in ((RDFS.subClassOf, "subclass of"), (RDFS.domain, "domain"), (RDFS.range, "range"), (RDFS.subPropertyOf, "subproperty of")):
            for o in g.objects(s, p):
                if isinstance(o, URIRef): rel.append(f"{label} <code>{short(o)}</code>")
        cells.append(f"<td>{'; '.join(rel)}</td>")
        out.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join(out)
onto = URIRef(NS.rstrip("#"))
version = g.value(onto, OWL.versionInfo)
page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>CSPO: Customer Service Policy Ontology</title>
<style>body{{font-family:sans-serif;max-width:980px;margin:2em auto;padding:0 1em;line-height:1.4}}table{{border-collapse:collapse;width:100%}}
td,th{{border-bottom:1px solid #ddd;padding:6px;text-align:left;vertical-align:top}}code{{font-size:0.95em}}</style></head><body>
<h1>CSPO: Customer Service Policy Ontology</h1>
<p>Namespace <code>{NS}</code>, version {version}. License: CC BY 4.0.
Turtle: <a href="https://w3id.org/cspolicy/ontology.ttl">https://w3id.org/cspolicy/ontology.ttl</a>.</p>
<p>CSPO models customer-service procedures (workflows, ordered steps, conditional steps, decision gates, termination points,
delegation, actions) and their logged executions as PROV-O activities. It is part of CSPO-KG, which also holds knowledge graphs
of the procedures and conversations of the public ABCD and STAR datasets.</p>
<h2>Classes</h2><table><tr><th>Term</th><th>Description</th><th>Relations</th></tr>
{rows(OWL.Class)}</table>
<h2>Object properties</h2><table><tr><th>Term</th><th>Description</th><th>Relations</th></tr>
{rows(OWL.ObjectProperty)}</table>
<h2>Datatype properties</h2><table><tr><th>Term</th><th>Description</th><th>Relations</th></tr>
{rows(OWL.DatatypeProperty)}</table>
</body></html>"""
(root / "docs").mkdir(exist_ok=True)
(root / "docs" / "index.html").write_text(page, encoding="utf-8")
print("wrote docs/index.html")
