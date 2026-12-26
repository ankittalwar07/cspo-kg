#!/usr/bin/env bash
# Rebuild the graphs and every result in the paper that needs no LLM.
# The LLM runs need a local OpenAI-compatible endpoint; see README.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/code"
[ -f "$ROOT/data/abcd/abcd_v1.1.json.gz" ] || bash "$ROOT/scripts/fetch_data.sh"
python3 build_kg.py "$ROOT"            # ABCD policy, curation and trace graphs
python3 build_star.py "$ROOT"          # STAR policy and trace graphs, STAR conformance
python3 validate_shacl.py "$ROOT"      # core and audit SHACL shapes
python3 run_cqs.py "$ROOT"             # competency questions CQ1 to CQ7
python3 check_conformance.py "$ROOT"   # linear vs graph-aware check, risk labels
python3 llm_experiment.py build "$ROOT"   # evaluation points and the two baselines
python3 analyze_llm.py "$ROOT"         # significance tests on the released predictions
python3 journal_analysis.py "$ROOT"    # ablation, per-flow and per-position analyses
python3 make_figures.py "$ROOT"
