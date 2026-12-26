"""Embed the published catalogue and the benchmark queries with several free local models.

Films are read in the row order of web/data/package so the vectors can be swapped in for
a comparison. Nothing outside --output is written. Run through scripts/fase2.sh.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from src.pipeline.contract import VECTOR_SCALE
from src.pipeline.embedders import get_embedder
from src.pipeline.films import cast, clean, directors, localised, names

ROOT = Path(__file__).resolve().parents[2]
RAW_NAME = "tmdb_movie_details.jsonl"


def main_checkout() -> Path:
    """The original clone, also when running from a git worktree."""

    common = subprocess.check_output(
        ["git", "rev-parse", "--git-common-dir"], cwd=ROOT, text=True
    ).strip()
    return (ROOT / common).resolve().parent


def find_raw(ids: set[int]) -> tuple[Path, dict[int, dict]]:
    """The raw TMDB file that covers most of the published films."""

    base = main_checkout() / "data"
    candidates = [*base.glob(f"raw/{RAW_NAME}"), *base.glob(f"*/data/raw/{RAW_NAME}")]
    best: tuple[Path | None, dict[int, dict]] = (None, {})
    for path in candidates:
        movies = {}
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    movie = json.loads(line)
                    if int(movie["id"]) in ids:
                        movies[int(movie["id"])] = movie
        print(f"  {path}: {len(movies)} de {len(ids)} películas")
        if len(movies) > len(best[1]):
            best = (path, movies)
    if best[0] is None or len(best[1]) < 0.99 * len(ids):
        raise SystemExit("No encuentro los datos originales de TMDB de este catálogo.")
    return best[0], best[1]


def film_text(movie: dict) -> str:
    """Like embedding_text(), with the short fields first so truncation hits the plot."""

    texts = localised(movie)
    titles = [texts["title"]["en"], texts["title"]["es"], clean(movie.get("original_title"))]
    plots = [texts["overview"]["en"], texts["overview"]["es"]]
    sections = [
        ("Title", " / ".join(dict.fromkeys(t for t in titles if t))),
        ("Genres", ", ".join(names(movie.get("genres", [])))),
        ("Keywords", ", ".join(names(movie.get("keywords", {}).get("keywords", [])))),
        *(("Plot", p) for p in dict.fromkeys(plots) if p and p not in titles),
        ("Director", ", ".join(directors(movie))),
        ("Cast", ", ".join(cast(movie))),
    ]
    return "\n".join(f"{name}: {value}" for name, value in sections if value)


def fallback_text(film: dict) -> str:
    return f"Title: {film['title']['en']}\nGenres: {', '.join(film['genres'])}\nPlot: {film['overview']['en']}"


def to_int8(matrix: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(matrix * VECTOR_SCALE), -127, 127).astype(np.int8)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "fase2")
    parser.add_argument("models", nargs="+")
    args = parser.parse_args()

    films = json.loads((ROOT / "web" / "data" / "package" / "films.json").read_text("utf-8"))
    queries = json.loads((args.output / "queries.json").read_text("utf-8"))
    print("Buscando los datos originales...")
    _, movies = find_raw({f["id"] for f in films})
    documents = [
        film_text(movies[f["id"]]) if f["id"] in movies else fallback_text(f) for f in films
    ]

    for model in args.models:
        folder = args.output / model.split("/")[-1].replace(":", "-")
        if (folder / "queries.json").exists():
            print(f"{model}: ya calculado, lo reutilizo")
            continue
        print(f"\n== {model}")
        embedder = get_embedder(model)
        # E5 models are trained with these prefixes.
        e5 = "e5" in model.lower()
        vectors = embedder.embed([("passage: " if e5 else "") + d for d in documents])
        asked = embedder.embed([("query: " if e5 else "") + q for q in queries])
        folder.mkdir(parents=True, exist_ok=True)
        to_int8(vectors).tofile(folder / "vectors.i8.bin")
        meta = {"model": model, "dimensions": int(vectors.shape[1])}
        (folder / "queries.json").write_text(
            json.dumps({**meta, "vectors": dict(zip(queries, asked.round(5).tolist()))}), "utf-8"
        )


if __name__ == "__main__":
    main()
