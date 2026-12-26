#!/usr/bin/env bash
# Compares free embedding models on the published catalogue. Writes only to data/fase2/.
#
#   ./scripts/fase2.sh                  # MiniLM (current), e5-small and e5-base
#   ./scripts/fase2.sh BAAI/bge-m3      # any other sentence-transformers model
#
# Models already computed are reused, so it is safe to stop it and run it again.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$PWD"
MAIN="$(cd "$(git rev-parse --git-common-dir)/.." && pwd)"
export FASE2_DIR="$ROOT/data/fase2"

if [ "$#" -gt 0 ]; then
  MODELS=("$@")
else
  MODELS=(
    sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
    intfloat/multilingual-e5-small
    intfloat/multilingual-e5-base
  )
fi

PY="$MAIN/.venv/bin/python"
if ! { [ -x "$PY" ] && "$PY" -c "import sentence_transformers, dotenv" 2>/dev/null; }; then
  echo "==> Instalando dependencias (solo la primera vez)"
  [ -d .venv ] || python3 -m venv .venv
  PY="$ROOT/.venv/bin/python"
  "$PY" -m pip install --quiet --upgrade pip
  "$PY" -m pip install --quiet -e ".[ml]"
fi

echo "==> 1/3 Preparando las búsquedas de prueba"
(cd web && { [ -d node_modules ] || npm ci --silent; })
(cd web && FASE2_STEP=queries npx vitest run tests/relevance/experiment.test.ts)

echo "==> 2/3 Calculando embeddings (la parte lenta)"
PYTHONPATH="$ROOT" "$PY" -m src.experiments.compare_models --output "$FASE2_DIR" "${MODELS[@]}"

echo "==> 3/3 Midiendo"
(cd web && FASE2_STEP=measure npx vitest run tests/relevance/experiment.test.ts)

echo
echo "Listo. Resultados en $FASE2_DIR/resultados.txt"
cat "$FASE2_DIR/resultados.txt"
