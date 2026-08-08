"""Convierte una extracción cruda de TMDB en catálogos Parquet para contenido."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-name", required=True, help="Ejecución cruda de TMDB a procesar.")
    parser.add_argument("--output-name", default="initial-5000")
    return parser.parse_args()


def names(items: list[dict[str, Any]] | None, *, limit: int | None = None) -> list[str]:
    values = [item["name"].strip() for item in (items or []) if item.get("name", "").strip()]
    return values[:limit] if limit else values


def people(movie: dict[str, Any], role: str) -> list[str]:
    credits = movie.get("credits") or {}
    if role == "cast":
        cast = sorted(credits.get("cast") or [], key=lambda person: person.get("order", 9999))
        return names(cast, limit=10)
    return [
        person["name"].strip()
        for person in credits.get("crew") or []
        if person.get("job") == role and person.get("name", "").strip()
    ]


def content_text(row: dict[str, Any]) -> str:
    """Construye texto con pesos simples y explícitos para el baseline TF-IDF."""
    title = row["title"]
    genres = " ".join(row["genres"])
    keywords = " ".join(row["keywords"])
    directors = " ".join(row["director"])
    cast = " ".join(row["cast"])
    overview = row["overview"]
    return " ".join(
        [title, title, genres, genres, genres, keywords, keywords, directors, directors, cast, overview]
    ).strip()


def flatten_movie(movie: dict[str, Any]) -> dict[str, Any]:
    release_date = (movie.get("release_date") or "").strip()
    return {
        "tmdb_id": movie.get("id"),
        "imdb_id": movie.get("imdb_id") or None,
        "title": (movie.get("title") or "").strip(),
        "original_title": (movie.get("original_title") or "").strip(),
        "overview": (movie.get("overview") or "").strip(),
        "release_date": release_date or None,
        "release_year": int(release_date[:4]) if len(release_date) >= 4 and release_date[:4].isdigit() else None,
        "genres": names(movie.get("genres")),
        "keywords": names((movie.get("keywords") or {}).get("keywords")),
        "cast": people(movie, "cast"),
        "director": people(movie, "Director"),
        "original_language": movie.get("original_language") or None,
        "runtime_minutes": movie.get("runtime") or None,
        "vote_average": movie.get("vote_average") or None,
        "vote_count": movie.get("vote_count") or 0,
        "popularity": movie.get("popularity") or None,
        "poster_path": movie.get("poster_path") or None,
    }


def main() -> int:
    args = parse_arguments()
    raw_dir = PROJECT_ROOT / "data" / "raw" / "tmdb" / "runs" / args.run_name / "movies"
    if not raw_dir.exists():
        print(f"No existe la extracción cruda: {raw_dir}")
        return 1

    records: list[dict[str, Any]] = []
    for path in sorted(raw_dir.glob("*.json")):
        try:
            records.append(flatten_movie(json.loads(path.read_text(encoding="utf-8"))))
        except (json.JSONDecodeError, OSError, TypeError, ValueError) as error:
            print(f"No se pudo procesar {path.name}: {error}")

    if not records:
        print("No se encontró ninguna película procesable.")
        return 1

    catalog = pd.DataFrame(records).drop_duplicates(subset="tmdb_id", keep="first")
    interim_path = PROJECT_ROOT / "data" / "interim" / f"tmdb_{args.output_name}.parquet"
    interim_path.parent.mkdir(parents=True, exist_ok=True)
    catalog.to_parquet(interim_path, index=False)

    required = (catalog["tmdb_id"].notna() & catalog["title"].ne("") & catalog["overview"].ne("") & catalog["release_date"].notna())
    processed = catalog.loc[required].copy()
    processed["content_text"] = [content_text(row) for row in processed.to_dict(orient="records")]
    processed_path = PROJECT_ROOT / "data" / "processed" / f"catalog_{args.output_name}.parquet"
    processed_path.parent.mkdir(parents=True, exist_ok=True)
    processed.to_parquet(processed_path, index=False)

    report = {
        "created_at_utc": datetime.now(UTC).isoformat(),
        "raw_movie_files": len(records),
        "unique_tmdb_ids": int(len(catalog)),
        "valid_content_movies": int(len(processed)),
        "discarded_movies": int(len(catalog) - len(processed)),
        "discard_reasons": {
            "missing_title": int(catalog["title"].eq("").sum()),
            "missing_overview": int(catalog["overview"].eq("").sum()),
            "missing_release_date": int(catalog["release_date"].isna().sum()),
        },
        "top_original_languages": dict(Counter(processed["original_language"].dropna()).most_common(10)),
    }
    report_path = PROJECT_ROOT / "data" / "processed" / f"catalog_{args.output_name}_quality_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Intermedio: {interim_path.relative_to(PROJECT_ROOT)} ({len(catalog)} películas)")
    print(f"Procesado: {processed_path.relative_to(PROJECT_ROOT)} ({len(processed)} películas válidas)")
    print(f"Calidad: {report_path.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
