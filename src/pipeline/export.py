"""Write the versioned data package consumed by the web app."""

from __future__ import annotations

import hashlib
import json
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
    NEIGHBORS_FILE,
    TITLE_INDEX_FILE,
    VECTOR_SCALE,
    VECTORS_FILE,
    validate_film,
    validate_manifest,
)
from src.pipeline.embedders import Embedder
from src.pipeline.films import (
    build_film,
    embedding_text,
    normalise_title,
    rating_parameters,
)
from src.pipeline.moods import mood_scores, mood_vocabulary
from src.recommendation.content_based import ContentBasedRecommender

DEFAULT_NEIGHBORS = 50
CHUNK = 512


def quantise(vectors: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(vectors * VECTOR_SCALE), -127, 127).astype(np.int8)


def tfidf_neighbors(
    movies_path: Path, order: list[int], k: int
) -> tuple[np.ndarray, np.ndarray]:
    """Top-k TF-IDF neighbours per film, as indices into ``order``."""

    model = ContentBasedRecommender(details_path=movies_path)
    position = {tmdb_id: i for i, tmdb_id in enumerate(model.movie_ids)}
    rows = [position[tmdb_id] for tmdb_id in order]
    matrix = model.matrix[rows]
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


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_package(
    movies: list[dict],
    movies_path: Path,
    output_dir: Path,
    embedder: Embedder,
    neighbors: int = DEFAULT_NEIGHBORS,
    package_version: str | None = None,
) -> dict:
    """Build every package file in ``output_dir`` and return the manifest."""

    # Adult titles never reach the public site.
    movies = [movie for movie in movies if not movie.get("adult")]

    if len(movies) < 2:
        raise ValueError("at least two movies are needed")

    output_dir.mkdir(parents=True, exist_ok=True)
    parameters = rating_parameters(movies)
    films = [build_film(movie, parameters) for movie in movies]

    for film in films:
        validate_film(film)

    order = [film["id"] for film in films]

    vectors = embedder.embed([embedding_text(movie) for movie in movies])
    if vectors.shape != (len(movies), embedder.dimensions):
        raise ValueError("embedder returned an unexpected shape")

    moods = mood_scores(movies, vectors, embedder)
    vocabulary = mood_vocabulary()

    neighbor_indices, neighbor_scores = tfidf_neighbors(
        movies_path, order, neighbors
    )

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

    (output_dir / MOODS_FILE).write_text(
        json.dumps(vocabulary, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (output_dir / MOOD_SCORES_FILE).write_bytes(moods.tobytes())

    created = datetime.now(timezone.utc)
    files = {
        name: {
            "sha256": sha256(output_dir / name),
            "bytes": (output_dir / name).stat().st_size,
        }
        for name in (
            FILMS_FILE,
            VECTORS_FILE,
            NEIGHBORS_FILE,
            TITLE_INDEX_FILE,
            MOODS_FILE,
            MOOD_SCORES_FILE,
        )
    }

    manifest = {
        "format_version": FORMAT_VERSION,
        "package_version": package_version
        or created.strftime("%Y%m%d-%H%M%S"),
        "created_at": created.isoformat(),
        "film_count": len(films),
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
        "moods": {
            "count": int(moods.shape[1]),
            "scale": vocabulary["scale"],
            "layout": "uint8[film_count*count], row i = film i, column j = moods.json moods[j]",
        },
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


__all__ = ["build_package", "read_package"]
