#!/usr/bin/env bash
# Adds TV series to the catalogue: downloads them from TMDB and builds a package with the
# films already downloaded plus the series. Films are not downloaded again.
#
#   ./scripts/series.sh
#
# Works from a git worktree too: it reads .env and data/raw/ of the main checkout and
# writes data/package-series/ there. web/data/package is not touched.
# Safe to stop and run again: the download continues where it left off.
#
# Options: SERIES_MIN_VOTES=10 (lower = more series), EMBEDDER=..., SKIP_INGEST=1.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$PWD"
MAIN="$(cd "$(git rev-parse --git-common-dir)/.." && pwd)"
FILMS="$MAIN/data/raw/tmdb_movie_details.jsonl"
SERIES="$MAIN/data/raw/tmdb_series_details.jsonl"
OUTPUT="$MAIN/data/package-series"
EMBEDDER="${EMBEDDER:-sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2}"

if [ ! -f "$FILMS" ]; then
  echo "No encuentro las películas descargadas en $FILMS" >&2
  exit 1
fi

if [ -f "$MAIN/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$MAIN/.env"
  set +a
fi

case "$EMBEDDER" in
  sentence-transformers/*) NEEDED="sentence_transformers, sklearn, requests, dotenv" ;;
  *) NEEDED="sklearn, requests, dotenv" ;;
esac
PY="$MAIN/.venv/bin/python"
if ! { [ -x "$PY" ] && "$PY" -c "import $NEEDED" 2>/dev/null; }; then
  echo "==> Instalando dependencias"
  [ -d .venv ] || python3 -m venv .venv
  PY="$ROOT/.venv/bin/python"
  "$PY" -m pip install --quiet --upgrade pip
  "$PY" -m pip install --quiet -e ".[ml]"
fi

if [ "${SKIP_INGEST:-0}" != "1" ]; then
  if [ -z "${TMDB_API_TOKEN:-}" ]; then
    echo "Falta TMDB_API_TOKEN en $MAIN/.env" >&2
    exit 1
  fi
  echo "==> 1/2 Descargando series de TMDB"
  "$PY" -m src.ingestion.series --output "$SERIES"
fi

echo "==> 2/2 Preparando el catálogo de películas y series"
"$PY" -m src.pipeline.build --input "$FILMS" --series "$SERIES" --output "$OUTPUT" --embedder "$EMBEDDER"

echo
echo "Listo. Escribe \"listo\" en el chat y deja la app de Claude abierta."
