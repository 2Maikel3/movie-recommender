import json
import sys
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer


# ============================================================
# PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"

RAW_DETAILS_PATH = (
    DATA_DIR
    / "raw"
    / "tmdb_movie_details.jsonl"
)

EMBEDDINGS_DIR = (
    DATA_DIR
    / "embeddings"
)

EMBEDDINGS_PATH = (
    EMBEDDINGS_DIR
    / "movie_embeddings.npy"
)

IDS_PATH = (
    EMBEDDINGS_DIR
    / "movie_ids.npy"
)

METADATA_PATH = (
    EMBEDDINGS_DIR
    / "embedding_metadata.json"
)


# ============================================================
# MODEL
# ============================================================

MODEL_NAME = (
    "sentence-transformers/all-MiniLM-L6-v2"
)

BATCH_SIZE = 64


# ============================================================
# TEXT BUILDING
# ============================================================

def clean_text(
    value,
) -> str:
    """
    Convert a value into clean text.
    """

    if value is None:
        return ""

    return str(value).strip()


def get_genres(
    movie: dict,
) -> list[str]:

    return [
        clean_text(genre.get("name"))
        for genre in movie.get(
            "genres",
            [],
        )
        if genre.get("name")
    ]


def get_keywords(
    movie: dict,
) -> list[str]:

    keywords = (
        movie
        .get("keywords", {})
        .get("keywords", [])
    )

    return [
        clean_text(keyword.get("name"))
        for keyword in keywords
        if keyword.get("name")
    ]


def get_directors(
    movie: dict,
) -> list[str]:

    crew = (
        movie
        .get("credits", {})
        .get("crew", [])
    )

    return [
        clean_text(person.get("name"))
        for person in crew
        if person.get("job") == "Director"
        and person.get("name")
    ]


def get_cast(
    movie: dict,
    limit: int = 10,
) -> list[str]:

    cast = (
        movie
        .get("credits", {})
        .get("cast", [])
    )

    cast = sorted(
        cast,
        key=lambda person: (
            person.get("order", 9999)
        ),
    )

    return [
        clean_text(person.get("name"))
        for person in cast[:limit]
        if person.get("name")
    ]


def build_movie_text(
    movie: dict,
) -> str:
    """
    Build a semantic representation of a movie.

    This text will be converted into an embedding.
    """

    title = clean_text(
        movie.get("title")
    )

    original_title = clean_text(
        movie.get("original_title")
    )

    overview = clean_text(
        movie.get("overview")
    )

    tagline = clean_text(
        movie.get("tagline")
    )

    original_language = clean_text(
        movie.get("original_language")
    )

    genres = get_genres(
        movie
    )

    keywords = get_keywords(
        movie
    )

    directors = get_directors(
        movie
    )

    cast = get_cast(
        movie
    )

    sections = []

    if title:
        sections.append(
            f"Title: {title}"
        )

    if original_title:
        sections.append(
            f"Original title: {original_title}"
        )

    if overview:
        sections.append(
            f"Plot: {overview}"
        )

    if tagline:
        sections.append(
            f"Tagline: {tagline}"
        )

    if genres:
        sections.append(
            "Genres: "
            + ", ".join(genres)
        )

    if keywords:
        sections.append(
            "Keywords: "
            + ", ".join(keywords)
        )

    if directors:
        sections.append(
            "Director: "
            + ", ".join(directors)
        )

    if cast:
        sections.append(
            "Cast: "
            + ", ".join(cast)
        )

    if original_language:
        sections.append(
            f"Original language: "
            f"{original_language}"
        )

    return "\n".join(
        sections
    )


# ============================================================
# DATA LOADING
# ============================================================

def load_movies() -> list[dict]:
    """
    Load all movie details from JSONL.
    """

    if not RAW_DETAILS_PATH.exists():
        raise FileNotFoundError(
            f"Source file not found: "
            f"{RAW_DETAILS_PATH}"
        )

    movies = []

    with RAW_DETAILS_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:

        for line_number, line in enumerate(
            file,
            start=1,
        ):

            line = line.strip()

            if not line:
                continue

            try:

                movie = json.loads(
                    line
                )

            except json.JSONDecodeError as error:

                raise ValueError(
                    f"Invalid JSON at "
                    f"line {line_number}"
                ) from error

            if "id" not in movie:

                raise ValueError(
                    f"Movie at line "
                    f"{line_number} "
                    f"has no TMDB ID."
                )

            movies.append(
                movie
            )

    return movies


# ============================================================
# EMBEDDING BUILDING
# ============================================================

def build_embeddings(
    movies: list[dict],
):
    """
    Generate embeddings for all movies.
    """

    if not movies:
        raise ValueError(
            "No movies found."
        )

    texts = [
        build_movie_text(movie)
        for movie in movies
    ]

    ids = np.array(
        [
            movie["id"]
            for movie in movies
        ],
        dtype=np.int64,
    )

    if len(ids) != len(
        np.unique(ids)
    ):
        raise ValueError(
            "Duplicate TMDB IDs found."
        )

    print()
    print(
        "Loading embedding model..."
    )

    print(
        f"Model: {MODEL_NAME}"
    )

    model = SentenceTransformer(
        MODEL_NAME
    )

    print()
    print(
        "Generating embeddings..."
    )

    embeddings = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    embeddings = np.asarray(
        embeddings,
        dtype=np.float32,
    )

    return ids, embeddings


# ============================================================
# VALIDATION
# ============================================================

def validate_embeddings(
    ids: np.ndarray,
    embeddings: np.ndarray,
) -> None:
    """
    Validate generated embeddings.
    """

    if len(ids) != len(
        embeddings
    ):
        raise ValueError(
            "Number of IDs does not match "
            "number of embeddings."
        )

    if len(ids) == 0:
        raise ValueError(
            "No embeddings generated."
        )

    if len(ids) != len(
        np.unique(ids)
    ):
        raise ValueError(
            "Duplicate IDs detected."
        )

    if not np.isfinite(
        embeddings
    ).all():
        raise ValueError(
            "Embeddings contain NaN "
            "or infinite values."
        )

    if embeddings.ndim != 2:
        raise ValueError(
            "Embeddings must be a "
            "2-dimensional matrix."
        )

    norms = np.linalg.norm(
        embeddings,
        axis=1,
    )

    if not np.allclose(
        norms,
        1.0,
        atol=1e-4,
    ):
        raise ValueError(
            "Embeddings are not normalized."
        )


# ============================================================
# SAVING
# ============================================================

def save_embeddings(
    ids: np.ndarray,
    embeddings: np.ndarray,
) -> None:
    """
    Save embeddings and metadata.
    """

    EMBEDDINGS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    np.save(
        EMBEDDINGS_PATH,
        embeddings,
    )

    np.save(
        IDS_PATH,
        ids,
    )

    metadata = {
        "model": MODEL_NAME,
        "movie_count": int(
            len(ids)
        ),
        "embedding_dimension": int(
            embeddings.shape[1]
        ),
        "normalized": True,
        "source": str(
            RAW_DETAILS_PATH
        ),
    }

    METADATA_PATH.write_text(
        json.dumps(
            metadata,
            indent=2,
        ),
        encoding="utf-8",
    )

    print()
    print(
        "Saved embeddings:"
    )

    print(
        f"  Embeddings: "
        f"{EMBEDDINGS_PATH}"
    )

    print(
        f"  IDs:        "
        f"{IDS_PATH}"
    )

    print(
        f"  Metadata:   "
        f"{METADATA_PATH}"
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 60)
    print("MOVIE EMBEDDING BUILD")
    print("=" * 60)

    print()
    print(
        f"Source: {RAW_DETAILS_PATH}"
    )

    movies = load_movies()

    print(
        f"Movies found: {len(movies)}"
    )

    ids, embeddings = (
        build_embeddings(
            movies
        )
    )

    print()
    print(
        "Validating embeddings..."
    )

    validate_embeddings(
        ids,
        embeddings,
    )

    print(
        "Embedding validation: PASSED"
    )

    print()
    print(
        "Shape:",
        embeddings.shape,
    )

    print(
        "Dtype:",
        embeddings.dtype,
    )

    save_embeddings(
        ids,
        embeddings,
    )

    print()
    print("=" * 60)
    print("EMBEDDING BUILD COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()