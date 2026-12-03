#!/usr/bin/env bash
# Reproduce every number in the write-up, end to end.
#   bash scripts/run_all.sh
# Needs: Python >= 3.10, ANTHROPIC_API_KEY in the environment, network access.
# Optional: Java 17+ (for Synthea alert-burden patients).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs
exec > >(tee -a logs/run_all.log) 2>&1
echo "== RxCheck run started $(date)"

: "${ANTHROPIC_API_KEY:?Set ANTHROPIC_API_KEY first}"

# 1. Python environment
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3,10))'; then PY="$c"; break; fi
done
[ -n "$PY" ] || { echo "Need Python >= 3.10"; exit 1; }
[ -d .venv ] || "$PY" -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -e ".[app,dev]"
pytest -q

# 2. DDInter reference standard
mkdir -p data/raw/ddinter
for code in A B D H L P R V; do
  f="data/raw/ddinter/ddinter_downloads_code_${code}.csv"
  [ -s "$f" ] || curl -fsSL -o "$f" "https://ddinter.scbdd.com/static/media/download/ddinter_downloads_code_${code}.csv"
done
ls -l data/raw/ddinter

# 3. Labels, splits, evaluation
rxcheck-fetch --top-n 400
rxcheck-split
rxcheck-eval --split dev --limit 20      # smoke test before the real run
rxcheck-eval --split heldout

# 4. Alert burden on Synthea patients (skipped without Java)
if java -version >/dev/null 2>&1; then
  mkdir -p data/raw/synthea_tool data/raw/synthea
  jar=data/raw/synthea_tool/synthea-with-dependencies.jar
  [ -s "$jar" ] || curl -fsSL -o "$jar" https://github.com/synthetichealth/synthea/releases/download/master-branch-latest/synthea-with-dependencies.jar
  if [ ! -s data/raw/synthea/medications.csv ]; then
    (cd data/raw/synthea_tool && java -jar synthea-with-dependencies.jar -s 20261204 -p 1000 --exporter.csv.export true --exporter.fhir.export false >/dev/null)
    cp data/raw/synthea_tool/output/csv/medications.csv data/raw/synthea/
  fi
  rxcheck-burden --systems openrx_rules,rxcheck --max-patients 50
else
  echo "Java not found: skipping alert burden"
fi

# 5. Publish splits and result summaries
git add data/splits results configs scripts
git commit -m "Add frozen splits and held-out results ($(grep '^run_name' configs/default.yaml | awk '{print $2}'))" || true
git push
echo "== RxCheck run finished $(date)"
