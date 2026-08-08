"""Extrae un catálogo de TMDB en JSON crudo, listo para su transformación."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from movie_recommender.tmdb_client import TMDBClient, load_local_env  # noqa: E402


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-year", type=int, default=1980)
    parser.add_argument("--end-year", type=int, default=2025)
    parser.add_argument("--max-movies", type=int, default=5000)
    parser.add_argument(
        "--run-name",
        help="Nombre de ejecución. Por defecto, una marca de tiempo UTC.",
    )
    return parser.parse_args()


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def discover_movie_ids(client: TMDBClient, args: argparse.Namespace, run_dir: Path) -> list[int]:
    movie_ids: list[int] = []
    seen_ids: set[int] = set()
    years = list(range(args.start_year, args.end_year + 1))
    base_quota, remainder = divmod(args.max_movies, len(years))
    year_quotas = {
        year: base_quota + (1 if index < remainder else 0)
        for index, year in enumerate(years)
    }

    for year in years:
        selected_for_year = 0
        page = 1
        total_pages = 1
        max_pages = (year_quotas[year] + 19) // 20
        while page <= min(total_pages, max_pages) and selected_for_year < year_quotas[year]:
            response = client.get(
                "/discover/movie",
                {
                    "primary_release_date.gte": f"{year}-01-01",
                    "primary_release_date.lte": f"{year}-12-31",
                    "sort_by": "popularity.desc",
                    "include_adult": "false",
                    "include_video": "false",
                    "language": "en-US",
                    "page": page,
                },
            )
            write_json(run_dir / "discover" / f"{year}_{page:02d}.json", response)
            total_pages = int(response.get("total_pages", 0))

            for movie in response.get("results", []):
                movie_id = movie.get("id")
                if isinstance(movie_id, int) and movie_id not in seen_ids:
                    seen_ids.add(movie_id)
                    movie_ids.append(movie_id)
                    selected_for_year += 1
                    if selected_for_year >= year_quotas[year]:
                        break
            page += 1

    return movie_ids


def extract_movie_details(client: TMDBClient, movie_ids: list[int], run_dir: Path) -> tuple[int, list[int]]:
    extracted = 0
    failed_ids: list[int] = []
    total = len(movie_ids)

    for index, movie_id in enumerate(movie_ids, start=1):
        try:
            response = client.get(
                f"/movie/{movie_id}",
                {"append_to_response": "credits,keywords,external_ids", "language": "en-US"},
            )
            write_json(run_dir / "movies" / f"{movie_id}.json", response)
            extracted += 1
        except RuntimeError:
            failed_ids.append(movie_id)

        if index == total or index % 25 == 0:
            print(f"Detalles: {index}/{total} consultados; {extracted} guardados.")

    return extracted, failed_ids


def main() -> int:
    args = parse_arguments()
    if args.start_year > args.end_year or args.max_movies <= 0:
        print("Los años y --max-movies deben definir un rango válido.")
        return 1

    load_local_env(PROJECT_ROOT / ".env")
    run_name = args.run_name or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir = PROJECT_ROOT / "data" / "raw" / "tmdb" / "runs" / run_name
    if run_dir.exists():
        print(f"La ejecución '{run_name}' ya existe. Elige otro --run-name.")
        return 1

    try:
        client = TMDBClient()
        movie_ids = discover_movie_ids(client, args, run_dir)
        extracted, failed_ids = extract_movie_details(client, movie_ids, run_dir)
    except (RuntimeError, ValueError) as error:
        print(f"Extracción detenida: {error}")
        return 1

    manifest = {
        "source": "TMDB",
        "extracted_at_utc": datetime.now(UTC).isoformat(),
        "parameters": vars(args),
        "discovered_movie_ids": len(movie_ids),
        "saved_movie_details": extracted,
        "failed_movie_ids": failed_ids,
    }
    write_json(run_dir / "manifest.json", manifest)
    print(f"Extracción finalizada: {extracted} películas en {run_dir.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
