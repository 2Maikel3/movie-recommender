"""Write the versioned data package consumed by the web app."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from src.pipeline.contract import (
    FILMS_FILE,
    FORMAT_VERSION,
    LANGUAGES,
    MANIFEST_FILE,
    MOOD_SCORES_FILE,
    MOODS_FILE,
    MOVIE,
    NEIGHBORS_FILE,
    SEARCH_FILES,
    SERIES,
    TITLE_INDEX_FILE,
    VECTOR_SCALE,
    VECTORS_FILE,
    validate_film,
    validate_manifest,
)
from src.pipeline.embedders import Embedder
from src.pipeline.films import (
    build_film,
    clean,
    embedding_text,
    normalise_title,
    rating_parameters,
)
from src.pipeline.moods import MOOD_SCALE, mood_scores, mood_vocabulary
from src.pipeline.series import media_of
from src.pipeline.textindex import build_text_index, write_text_index
from src.ranking.quality_score import RatingParameters
from src.ranking.relevance import is_relevant
from src.recommendation.content_based import ContentBasedRecommender

DEFAULT_NEIGHBORS = 24
CHUNK = 512
MIN_VOTES = 5
MIN_POPULARITY = 5


def quantise(vectors: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(vectors * VECTOR_SCALE), -127, 127).astype(np.int8)


def tfidf_neighbors(
    movies: list[dict], k: int
) -> tuple[np.ndarray, np.ndarray]:
    """Top-k TF-IDF neighbours of each title among the others of ``movies``."""

    matrix = ContentBasedRecommender(movies=movies).matrix
    count = matrix.shape[0]
    k = min(k, count - 1)

    indices = np.zeros((count, k), dtype=np.uint32)
    scores = np.zeros((count, k), dtype=np.float32)

    for start in range(0, count, CHUNK):
        stop = min(start + CHUNK, count)
        similarity = cosine_similarity(matrix[start:stop], matrix)
        for offset in range(stop - start):
            similarity[offset, start + offset] = -1.0
        top = np.argsort(-similarity, axis=1)[:, :k]
        indices[start:stop] = top
        scores[start:stop] = np.take_along_axis(similarity, top, axis=1)

    return indices, scores


def neighbors_by_media(movies: list[dict], k: int) -> tuple[np.ndarray, np.ndarray]:
    """Films next to films and series next to series, as indices into ``movies``."""

    media = np.array([media_of(movie) for movie in movies])
    groups = [np.flatnonzero(media == kind) for kind in dict.fromkeys(media)]
    k = min(k, *(len(rows) - 1 for rows in groups))
    if k < 1:
        raise ValueError("at least two titles of each kind are needed")

    indices = np.zeros((len(movies), k), dtype=np.uint32)
    scores = np.zeros((len(movies), k), dtype=np.float32)
    for rows in groups:
        near, score = tfidf_neighbors([movies[row] for row in rows], k)
        indices[rows] = rows[near]
        scores[rows] = score
    return indices, scores


def rating_parameters_by_media(movies: list[dict]) -> dict[str, RatingParameters]:
    """Series get fewer votes and higher ratings, so each kind has its own scale."""

    groups: dict[str, list[dict]] = {}
    for movie in movies:
        groups.setdefault(media_of(movie), []).append(movie)
    return {kind: rating_parameters(group) for kind, group in groups.items()}


def is_publishable(movie: dict) -> bool:
    """Leave out adult titles and records nobody could recognise or judge."""

    if movie.get("adult") or not movie.get("poster_path"):
        return False
    if media_of(movie) == SERIES and not has_overview(movie):
        return False
    known = (movie.get("vote_count") or 0) >= MIN_VOTES
    # Upcoming films have no votes yet but do have an audience.
    if not (known or (movie.get("popularity") or 0) >= MIN_POPULARITY):
        return False
    return is_relevant(movie)


def has_overview(movie: dict) -> bool:
    texts = [movie, *(t.get("data") or {} for t in movie.get("translations", []))]
    return any(clean(text.get("overview")) for text in texts)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def file_entry(path: Path) -> dict:
    return {"sha256": sha256(path), "bytes": path.stat().st_size}


def write_moods(output_dir: Path, moods: np.ndarray) -> None:
    (output_dir / MOODS_FILE).write_text(
        json.dumps(mood_vocabulary(), ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (output_dir / MOOD_SCORES_FILE).write_bytes(moods.tobytes())


def moods_entry(moods: np.ndarray) -> dict:
    return {
        "count": int(moods.shape[1]),
        "scale": MOOD_SCALE,
        "layout": "uint8[film_count*count], row i = film i, column j = moods.json moods[j]",
    }


def add_search_index(movies: list[dict], package_dir: Path) -> dict:
    """Add the search index (and moods, if missing) to a package already built.

    Nothing is embedded again, so it takes seconds and needs no API key.
    """

    manifest_path = package_dir / MANIFEST_FILE
    manifest = json.loads(manifest_path.read_text("utf-8"))
    films = json.loads((package_dir / FILMS_FILE).read_text("utf-8"))
    by_key = {(media_of(movie), movie["id"]): movie for movie in movies}
    keys = [(film.get("media", MOVIE), film["id"]) for film in films]
    missing = [key for key in keys if key not in by_key]
    if missing:
        raise ValueError(f"{len(missing)} films of the package are not in the input")

    ordered = [by_key[key] for key in keys]
    index = build_text_index(ordered)
    manifest["search"] = write_text_index(index, package_dir)
    written = list(SEARCH_FILES)

    if "moods" not in manifest:
        moods = mood_scores(ordered, index.film_vectors, index)
        write_moods(package_dir, moods)
        manifest["moods"] = moods_entry(moods)
        written += [MOODS_FILE, MOOD_SCORES_FILE]

    for name in written:
        manifest["files"][name] = file_entry(package_dir / name)

    validate_manifest(manifest)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def build_package(
    movies: list[dict],
    output_dir: Path,
    embedder: Embedder,
    neighbors: int = DEFAULT_NEIGHBORS,
    package_version: str | None = None,
) -> dict:
    """Build every package file in ``output_dir`` and return the manifest."""

    movies = [movie for movie in movies if is_publishable(movie)]

    if len(movies) < 2:
        raise ValueError("at least two movies are needed")

    output_dir.mkdir(parents=True, exist_ok=True)
    parameters = rating_parameters_by_media(movies)
    films = [build_film(movie, parameters[media_of(movie)]) for movie in movies]

    for film in films:
        validate_film(film)

    vectors = embedder.embed([embedding_text(movie) for movie in movies])
    if vectors.shape != (len(movies), embedder.dimensions):
        raise ValueError("embedder returned an unexpected shape")

    moods = mood_scores(movies, vectors, embedder)

    neighbor_indices, neighbor_scores = neighbors_by_media(movies, neighbors)

    title_index = sorted(
        {
            (normalise_title(text), index)
            for index, film in enumerate(films)
            for text in {*film["title"].values()}
            if normalise_title(text)
        }
    )

    (output_dir / FILMS_FILE).write_text(
        json.dumps(films, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (output_dir / VECTORS_FILE).write_bytes(quantise(vectors).tobytes())
    (output_dir / NEIGHBORS_FILE).write_bytes(
        neighbor_indices.astype("<u4").tobytes()
        + neighbor_scores.astype("<f4").tobytes()
    )
    (output_dir / TITLE_INDEX_FILE).write_text(
        json.dumps(
            [{"t": text, "i": index} for text, index in title_index],
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )

    write_moods(output_dir, moods)

    search = write_text_index(build_text_index(movies), output_dir)

    created = datetime.now(timezone.utc)
    files = {
        name: file_entry(output_dir / name)
        for name in (
            FILMS_FILE,
            VECTORS_FILE,
            NEIGHBORS_FILE,
            TITLE_INDEX_FILE,
            MOODS_FILE,
            MOOD_SCORES_FILE,
            *SEARCH_FILES,
        )
    }

    manifest = {
        "format_version": FORMAT_VERSION,
        "package_version": package_version
        or created.strftime("%Y%m%d-%H%M%S"),
        "created_at": created.isoformat(),
        "film_count": len(films),
        "media": dict(Counter(film["media"] for film in films)),
        "languages": list(LANGUAGES),
        "embedding": {
            "model": embedder.name,
            "dimensions": embedder.dimensions,
            "dtype": "int8",
            "scale": VECTOR_SCALE,
        },
        "neighbors": {
            "k": int(neighbor_indices.shape[1]),
            "source": "tfidf",
            "layout": "uint32[film_count*k] indices then float32[film_count*k] scores, little-endian",
        },
        "moods": moods_entry(moods),
        "search": search,
        "files": files,
    }

    validate_manifest(manifest)
    (output_dir / MANIFEST_FILE).write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )

    return manifest


def read_package(directory: Path) -> dict:
    """Load and verify a package. This is the reference reader for the contract."""

    manifest = json.loads((directory / MANIFEST_FILE).read_text("utf-8"))
    validate_manifest(manifest)

    for name, entry in manifest["files"].items():
        if sha256(directory / name) != entry["sha256"]:
            raise ValueError(f"checksum mismatch for {name}")

    count = manifest["film_count"]
    dimensions = manifest["embedding"]["dimensions"]
    k = manifest["neighbors"]["k"]
    raw = (directory / NEIGHBORS_FILE).read_bytes()
    split = count * k * 4

    package = {
        "manifest": manifest,
        "films": json.loads((directory / FILMS_FILE).read_text("utf-8")),
        "vectors": np.frombuffer(
            (directory / VECTORS_FILE).read_bytes(), dtype=np.int8
        ).reshape(count, dimensions),
        "neighbor_indices": np.frombuffer(raw[:split], dtype="<u4").reshape(
            count, k
        ),
        "neighbor_scores": np.frombuffer(raw[split:], dtype="<f4").reshape(
            count, k
        ),
        "title_index": json.loads(
            (directory / TITLE_INDEX_FILE).read_text("utf-8")
        ),
    }

    if "moods" in manifest:
        package["moods"] = json.loads((directory / MOODS_FILE).read_text("utf-8"))
        package["mood_scores"] = np.frombuffer(
            (directory / MOOD_SCORES_FILE).read_bytes(), dtype=np.uint8
        ).reshape(count, manifest["moods"]["count"])

    return package


__all__ = ["add_search_index", "build_package", "read_package"]
