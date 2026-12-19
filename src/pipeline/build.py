"""Command line entry point: ``python -m src.pipeline.build``."""

from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv

from src.database.catalog_loader import load_movies
from src.pipeline.embedders import get_embedder
from src.pipeline.export import DEFAULT_NEIGHBORS, build_package

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "tmdb_movie_details.jsonl"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "package"

# Same model the web app uses for queries (through the AI Gateway), 512 dimensions.
DEFAULT_MODEL = "gateway:openai/text-embedding-3-small:512"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Build the versioned data package for the web app."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--embedder",
        default=DEFAULT_MODEL,
        help=(
            "gateway:<model>[:dims] (needs AI_GATEWAY_API_KEY), a local "
            "sentence-transformers model name, or hashing[:dims] for a dry run"
        ),
    )
    parser.add_argument("--neighbors", type=int, default=DEFAULT_NEIGHBORS)
    args = parser.parse_args(argv)

    load_dotenv()

    movies = load_movies(args.input)
    print(f"Movies: {len(movies)} from {args.input}")

    embedder = get_embedder(args.embedder)
    manifest = build_package(
        movies,
        args.input,
        args.output,
        embedder,
        neighbors=args.neighbors,
    )

    print(
        f"Package {manifest['package_version']} written to {args.output} "
        f"({manifest['film_count']} films, {manifest['embedding']['model']})"
    )


if __name__ == "__main__":
    main()
