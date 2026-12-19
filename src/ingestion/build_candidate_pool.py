import json
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb_client import TMDBClient


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"


PAGES_PER_STRATEGY = 20


STRATEGIES = [
    # -------------------------------------------------
    # Global popularity
    # -------------------------------------------------
    {
        "name": "popular",
        "sort_by": "popularity.desc",
    },
    {
        "name": "high_vote_count",
        "sort_by": "vote_count.desc",
    },
    {
        "name": "highly_rated",
        "sort_by": "vote_average.desc",
        "vote_count_gte": 500,
    },

    # -------------------------------------------------
    # Recent
    # -------------------------------------------------
    {
        "name": "recent",
        "sort_by": "primary_release_date.desc",
        "vote_count_gte": 50,
    },

    # -------------------------------------------------
    # Classics
    # -------------------------------------------------
    {
        "name": "classic",
        "sort_by": "vote_average.desc",
        "vote_count_gte": 200,
        "release_date_lte": "1999-12-31",
    },

    # -------------------------------------------------
    # Low popularity / hidden gems
    # -------------------------------------------------
    {
        "name": "hidden_gems",
        "sort_by": "vote_average.desc",
        "vote_count_gte": 50,
        "vote_count_lte": 1000,
    },

    # -------------------------------------------------
    # Decades
    # -------------------------------------------------
    {
        "name": "1970s",
        "sort_by": "vote_average.desc",
        "vote_count_gte": 50,
        "release_date_gte": "1970-01-01",
        "release_date_lte": "1979-12-31",
    },
    {
        "name": "1980s",
        "sort_by": "vote_average.desc",
        "vote_count_gte": 50,
        "release_date_gte": "1980-01-01",
        "release_date_lte": "1989-12-31",
    },
    {
        "name": "1990s",
        "sort_by": "vote_average.desc",
        "vote_count_gte": 50,
        "release_date_gte": "1990-01-01",
        "release_date_lte": "1999-12-31",
    },
    {
        "name": "2000s",
        "sort_by": "vote_average.desc",
        "vote_count_gte": 50,
        "release_date_gte": "2000-01-01",
        "release_date_lte": "2009-12-31",
    },
    {
        "name": "2010s",
        "sort_by": "vote_average.desc",
        "vote_count_gte": 50,
        "release_date_gte": "2010-01-01",
        "release_date_lte": "2019-12-31",
    },

    # -------------------------------------------------
    # Major languages
    # -------------------------------------------------
    {
        "name": "spanish",
        "sort_by": "popularity.desc",
        "original_language": "es",
    },
    {
        "name": "french",
        "sort_by": "popularity.desc",
        "original_language": "fr",
    },
    {
        "name": "german",
        "sort_by": "popularity.desc",
        "original_language": "de",
    },
    {
        "name": "italian",
        "sort_by": "popularity.desc",
        "original_language": "it",
    },
    {
        "name": "japanese",
        "sort_by": "popularity.desc",
        "original_language": "ja",
    },
    {
        "name": "korean",
        "sort_by": "popularity.desc",
        "original_language": "ko",
    },
    {
        "name": "hindi",
        "sort_by": "popularity.desc",
        "original_language": "hi",
    },

    # -------------------------------------------------
    # Important genres
    # -------------------------------------------------
    {
        "name": "action",
        "sort_by": "popularity.desc",
        "genres": "28",
    },
    {
        "name": "adventure",
        "sort_by": "popularity.desc",
        "genres": "12",
    },
    {
        "name": "animation",
        "sort_by": "popularity.desc",
        "genres": "16",
    },
    {
        "name": "comedy",
        "sort_by": "popularity.desc",
        "genres": "35",
    },
    {
        "name": "crime",
        "sort_by": "popularity.desc",
        "genres": "80",
    },
    {
        "name": "documentary",
        "sort_by": "popularity.desc",
        "genres": "99",
    },
    {
        "name": "drama",
        "sort_by": "popularity.desc",
        "genres": "18",
    },
    {
        "name": "horror",
        "sort_by": "popularity.desc",
        "genres": "27",
    },
    {
        "name": "mystery",
        "sort_by": "popularity.desc",
        "genres": "9648",
    },
    {
        "name": "romance",
        "sort_by": "popularity.desc",
        "genres": "10749",
    },
    {
        "name": "science_fiction",
        "sort_by": "popularity.desc",
        "genres": "878",
    },
    {
        "name": "thriller",
        "sort_by": "popularity.desc",
        "genres": "53",
    },
]


def build_pool() -> Path:
    client = TMDBClient()

    movies_by_id: dict[int, dict] = {}

    total_received = 0

    for strategy in STRATEGIES:

        name = strategy["name"]

        print()
        print(
            f"Strategy: {name}"
        )

        print("-" * 60)

        for page in range(
            1,
            PAGES_PER_STRATEGY + 1,
        ):

            print(
                f"  Page {page}/"
                f"{PAGES_PER_STRATEGY}..."
            )

            params = {
                key: value
                for key, value in strategy.items()
                if key != "name"
            }

            response = client.discover_movies(
                page=page,
                **params,
            )

            movies = response.get(
                "results",
                [],
            )

            total_received += len(
                movies
            )

            for movie in movies:

                movie_id = movie.get(
                    "id"
                )

                if movie_id is not None:
                    movies_by_id[
                        movie_id
                    ] = movie

    movies = list(
        movies_by_id.values()
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime(
        "%Y%m%dT%H%M%SZ"
    )

    RAW_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        RAW_DATA_DIR
        / f"tmdb_candidate_pool_{timestamp}.json"
    )

    payload = {
        "source": "tmdb",
        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "strategies": STRATEGIES,
        "pages_per_strategy": (
            PAGES_PER_STRATEGY
        ),
        "movies_received": total_received,
        "unique_movies": len(movies),
        "movies": movies,
    }

    with output_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            payload,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print()
    print("=" * 60)
    print("CANDIDATE POOL SUMMARY")
    print("=" * 60)

    print(
        f"Strategies:       "
        f"{len(STRATEGIES)}"
    )

    print(
        f"Pages/strategy:   "
        f"{PAGES_PER_STRATEGY}"
    )

    print(
        f"Records received: "
        f"{total_received}"
    )

    print(
        f"Unique movies:    "
        f"{len(movies)}"
    )

    print(
        f"Duplicates removed: "
        f"{total_received - len(movies)}"
    )

    print(
        f"Output: {output_path}"
    )

    return output_path


if __name__ == "__main__":
    build_pool()