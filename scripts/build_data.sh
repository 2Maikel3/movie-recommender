#!/usr/bin/env bash
# Builds everything the web app needs, from TMDB to data/package/.
#
#   ./scripts/build_data.sh
#
# Needs a .env file (copy .env.example) with TMDB_API_TOKEN, plus GEMINI_API_KEY
# (free) when using EMBEDDER=gemini.
# It is safe to re-run: the TMDB download resumes from its checkpoint.
#
# Options (environment variables):
#   SKIP_INGEST=1   reuse data/raw/tmdb_movie_details.jsonl, skip the TMDB download
#   INGEST="movies series"  what to download. INGEST=series adds series to the films
#                   already in data/raw/ without asking TMDB for films again
#   SERIES_MIN_VOTES=10  the same as below, for series
#   CATALOG_MIN_VOTES=30  votes a film needs on TMDB to be listed (lower = bigger catalogue)
#   EMBEDDER=...    model for "films like X". Default: a free local model, no API key.
#                   Also gemini (free key, slow daily quota) or gateway:... (paid)
#                   (hashing = quick dry run with no API key)
set -euo pipefail

cd "$(dirname "$0")/.."

EMBEDDER="${EMBEDDER:-sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2}"

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

if [ ! -d .venv ]; then
  echo "==> Creating virtual environment"
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
. .venv/bin/activate

echo "==> Installing dependencies"
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -e ".[dev]"
case "$EMBEDDER" in
  gateway:*|gemini*|hashing*) ;;
  *) python -m pip install --quiet -e ".[ml]" ;;
esac

if [ "${SKIP_INGEST:-0}" != "1" ]; then
  if [ -z "${TMDB_API_TOKEN:-}" ]; then
    echo "TMDB_API_TOKEN is missing. Copy .env.example to .env and fill it in." >&2
    exit 1
  fi
  INGEST="${INGEST:-movies series}"
  case " $INGEST " in *" movies "*)
    echo "==> Downloading the candidate pool from TMDB"
    python -m src.ingestion.build_candidate_pool
    echo "==> Selecting the catalogue"
    python -m src.ingestion.catalog_selector
    echo "==> Downloading film details (resumes if interrupted; this is the slow step)"
    python -m src.ingestion.tmdb_details_ingest
    ;;
  esac
  case " $INGEST " in *" series "*)
    echo "==> Downloading TV series (resumes if interrupted)"
    python -m src.ingestion.series
    ;;
  esac
fi

case "$EMBEDDER" in
  gemini*)
    if [ -z "${GEMINI_API_KEY:-}" ]; then
      echo "GEMINI_API_KEY is missing. Create a free key at https://aistudio.google.com/apikey and add it to .env." >&2
      exit 1
    fi
    ;;
  gateway:*)
    if [ -z "${AI_GATEWAY_API_KEY:-}" ]; then
      echo "AI_GATEWAY_API_KEY is missing. Create one in the Vercel dashboard (AI Gateway) and add it to .env." >&2
      exit 1
    fi
    ;;
esac

echo "==> Building the data package ($EMBEDDER)"
python -m src.pipeline.build --embedder "$EMBEDDER"

echo
echo "Done. Package in data/package/. To try it in the web app:"
echo "  cd web && npm install && PACKAGE_DIR=../data/package npm run dev"
echo "To publish it, copy it over web/data/package/ and push (see docs/RUNBOOK.md)."
