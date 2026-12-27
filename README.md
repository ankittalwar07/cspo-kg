# CSPO-KG: customer-service procedures and their executions as one knowledge graph

CSPO-KG links written customer-service procedures to the conversations in which agents carried
them out. It contains:

- **The CSPO ontology** (`kg/cspo-ontology.ttl`, namespace `https://w3id.org/cspolicy/ontology#`,
  version 0.2): 18 classes, 13 object properties and 6 datatype properties, aligned with PROV-O
  and SKOS. Human-readable documentation: `docs/index.html`.
- **SHACL shapes**: core shapes (`kg/cspo-shapes.ttl`) and audit shapes
  (`kg/cspo-audit-shapes.ttl`).
- **Knowledge graphs** built from two public datasets: the procedures and the conversation traces
  of ABCD (`kg/abcd-*.ttl`) and of STAR (`kg/star-*.ttl`), 340,811 triples in all.
- **Competency queries**: seven SPARQL queries (`queries/`) with their answers (`results/cq/`).
- **Conformance check**: a graph-aware check of each conversation against its procedure and a
  linear baseline (`code/check_conformance.py`, results in `results/`).
- **Next-action experiments**: prompts that give a language model no procedure, the procedure as
  text, or the procedure from the graph, with scores, predictions and significance tests
  (`results/llm/`, `results/journal/`).

## Reproduce

Requirements: Python 3.10 or later, git, and about 2 GB of free disk.

```
pip install -r requirements.txt
bash scripts/reproduce.sh
```

`scripts/fetch_data.sh` (called by `reproduce.sh`) clones ABCD and STAR at the pinned commits
below into `data/`, which is not tracked. A clean run takes a few minutes and regenerates every
graph, validation report, query answer, conformance figure and significance test. The language
model predictions themselves are released in `results/llm/preds_*.jsonl`; regenerating them needs
a local Ollama server and is optional (`code/llm_experiment.py run`).

| Source | Repository | Commit | License |
|---|---|---|---|
| ABCD | github.com/asappresearch/abcd | 6b8700ce67c6b37b062dd7a60abc76d7ef832a97 | MIT |
| STAR | github.com/RasaHQ/STAR | 3058975092cdd09798e4a3a9e4ae135755824545 | MIT |

## Repository layout

| Folder | Contents |
|---|---|
| `kg/` | ontology, shapes and the four knowledge graphs (Turtle) |
| `queries/` | competency queries CQ1 to CQ7 (SPARQL) |
| `code/` | build, validation, query, conformance and experiment scripts |
| `scripts/` | data download, full reproduction, documentation generator |
| `results/` | every number reported in the paper |
| `docs/` | ontology documentation, served by GitHub Pages |
| `figures/` | figures in the paper |
| `w3id/` | redirect rules for the persistent identifiers |

## Persistent identifiers

- Ontology: `https://w3id.org/cspolicy/ontology` (HTML documentation for browsers, Turtle for
  `Accept: text/turtle`)
- Resource: `https://w3id.org/cspolicy`
- Archived release (all versions): https://doi.org/10.5281/zenodo.25673726
- Author: Ankit Talwar, https://orcid.org/0009-0000-1506-9746

## Manual audit

`results/audit/audit_v1.md` holds the labels for the manual audit of flagged conversations.
They are a first pass and are being checked by hand; the file will be replaced by the checked
version before the paper is published.

## Maintenance

Issues and pull requests are welcome. New releases follow semantic versioning: changes to the
ontology that break existing graphs raise the major version, and every release is archived on
Zenodo.

## License

Code, graphs, queries and results: MIT (`LICENSE`). Ontology and shapes: CC BY 4.0
(`LICENSE-ontology.md`). The source datasets keep their own MIT licenses.

## Citation

See `CITATION.cff`. A journal reference will be added once the paper is published.
