"""Search index computed offline: exact words plus meaning, with no model or API.

Two structures share one vocabulary of stems:

- An inverted index with BM25F weights (title, people, keywords, genres, plot).
- Latent semantic vectors (TF-IDF + truncated SVD) for films and terms. Every film
  document mixes its Spanish and English texts, so a Spanish word and its English
  counterpart end up close and a query matches across languages.

A query vector is just the sum of the vectors of its terms, so the web app can
search free text by meaning with a table lookup.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.utils.extmath import randomized_svd

from src.pipeline.contract import (
    LANGUAGES,
    POSTINGS_FILE,
    SEMANTIC_FILE,
    SERIES,
    TERMS_FILE,
    VECTOR_SCALE,
)
from src.pipeline.films import (
    cast,
    clean,
    directors,
    localised,
    names,
    normalise_title,
    translation,
)

DIMENSIONS = 256
MIN_SEMANTIC_DF = 2
IMPACT_SCALE = 8
K1 = 1.2
CAST_IN_INDEX = 15

# field: (weight, length normalisation)
FIELDS = {
    "title": (3.0, 0.3),
    "people": (2.0, 0.0),
    "keywords": (2.0, 0.2),
    "genres": (1.5, 0.0),
    "plot": (1.0, 0.5),
}

STOPWORDS = frozenset(
    (
        "a al an and are as at be by con como cuando de del el en es for from he her his in "
        "is it la las lo los mas no o of on or para pero por que se sin sobre su sus that the "
        "their them they this to un una uno unos unas was who when with y"
    ).split()
)


def stem(token: str) -> str:
    """Light Spanish/English stemmer. Must match stem() in web/lib/search/text.ts."""

    if token.isdigit():
        return token
    if len(token) > 4 and token.endswith("es"):
        token = token[:-2]
    elif len(token) > 3 and token.endswith("s"):
        token = token[:-1]
    if len(token) > 4 and token[-1] in "aeo":
        token = token[:-1]
    return token


def terms(text: str) -> list[str]:
    return [
        stem(token)
        for token in normalise_title(text).split()
        if token not in STOPWORDS and (len(token) > 1 or token.isdigit())
    ]


def film_fields(movie: dict) -> dict[str, str]:
    texts = localised(movie)
    taglines = [clean(translation(movie, x).get("tagline")) for x in LANGUAGES]
    titles = {*texts["title"].values(), clean(movie.get("original_title"))}
    collection = clean((movie.get("belongs_to_collection") or {}).get("name"))
    return {
        "title": " ".join([*sorted(titles), collection]),
        "people": " ".join(directors(movie) + cast(movie, CAST_IN_INDEX)),
        "keywords": " ".join(names(movie.get("keywords", {}).get("keywords", []))),
        "genres": " ".join(names(movie.get("genres", []))),
        "plot": " ".join([*dict.fromkeys(texts["overview"].values()), *taglines]),
    }


@dataclass
class TextIndex:
    """Terms are ordered by film frequency; the first ``semantic_terms`` have a vector."""

    terms: list[str]
    offsets: np.ndarray  # uint32[terms + 1]
    postings: np.ndarray  # uint32[P], film rows
    impacts: np.ndarray  # uint8[P], BM25F weight * IMPACT_SCALE
    term_vectors: np.ndarray  # float32[S, D], unit rows
    term_weights: np.ndarray  # float32[S], norm * idf of each term
    film_vectors: np.ndarray  # float32[N, D], unit rows

    name = "text-index"

    @property
    def dimensions(self) -> int:
        return self.term_vectors.shape[1]

    def embed(self, texts: list[str]) -> np.ndarray:
        """Project free text, as the web app does with queries (an ``Embedder``)."""

        row = {term: i for i, term in enumerate(self.terms[: len(self.term_weights)])}
        out = np.zeros((len(texts), self.dimensions), dtype=np.float32)
        for i, text in enumerate(texts):
            for term in terms(text):
                if term in row:
                    out[i] += self.term_vectors[row[term]] * self.term_weights[row[term]]
        return _unit(out)[0]


def _unit(matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    norms = np.linalg.norm(matrix, axis=1)
    safe = np.where(norms == 0, 1.0, norms)
    return (matrix / safe[:, None]).astype(np.float32), norms.astype(np.float32)


def _semantic(
    documents: list[list[str]], fitted: list[list[str]], dimensions: int
) -> tuple[list[str], np.ndarray, np.ndarray]:
    """Term matrix (already multiplied by idf) and film matrix in the latent space.

    The space is learnt from ``fitted`` and every document is projected into it.
    """

    vectorizer = TfidfVectorizer(
        analyzer=lambda document: document,
        min_df=min(MIN_SEMANTIC_DF, len(fitted)),
        sublinear_tf=True,
    )
    matrix = vectorizer.fit_transform(fitted)
    size = min(dimensions, min(matrix.shape) - 1)
    _, _, components = randomized_svd(matrix, size, random_state=0)
    films = vectorizer.transform(documents) @ components.T
    return (
        list(vectorizer.get_feature_names_out()),
        components.T * vectorizer.idf_[:, None],
        films,
    )


def build_text_index(movies: list[dict], dimensions: int = DIMENSIONS) -> TextIndex:
    fields = [
        {name: terms(text) for name, text in film_fields(movie).items()}
        for movie in movies
    ]
    count = len(fields)
    average = {
        name: max(1.0, sum(len(f[name]) for f in fields) / count) for name in FIELDS
    }

    weighted: list[dict[str, float]] = []
    frequency: Counter[str] = Counter()
    for film in fields:
        weights: dict[str, float] = {}
        for name, (boost, b) in FIELDS.items():
            length = 1 - b + b * len(film[name]) / average[name]
            for term, tf in Counter(film[name]).items():
                weights[term] = weights.get(term, 0.0) + boost * tf / length
        weighted.append(weights)
        frequency.update(weights.keys())

    documents = [
        # People's names say nothing about meaning; keywords say a lot.
        f["title"] + f["plot"] + f["keywords"] * 2 + f["genres"]
        for f in fields
    ]
    # Films alone define the space of meaning, so adding series does not change how
    # films are found. Series are placed in it like any other text.
    films_only = [d for d, movie in zip(documents, movies) if movie.get("media") != SERIES]
    semantic_names, term_matrix, film_matrix = _semantic(
        documents, films_only or documents, dimensions
    )
    semantic_row = {term: row for row, term in enumerate(semantic_names)}

    vocabulary = sorted(
        frequency, key=lambda t: (t not in semantic_row, -frequency[t], t)
    )
    position = {term: i for i, term in enumerate(vocabulary)}

    lists: list[list[tuple[int, int]]] = [[] for _ in vocabulary]
    for row, weights in enumerate(weighted):
        for term, weight in weights.items():
            df = frequency[term]
            idf = math.log(1 + (count - df + 0.5) / (df + 0.5))
            impact = idf * weight * (K1 + 1) / (weight + K1)
            lists[position[term]].append(
                (row, max(1, min(255, round(impact * IMPACT_SCALE))))
            )

    offsets = np.zeros(len(vocabulary) + 1, dtype=np.uint32)
    offsets[1:] = np.cumsum([len(x) for x in lists])
    flat = [entry for entries in lists for entry in entries]

    order = [semantic_row[t] for t in vocabulary[: len(semantic_names)]]
    term_vectors, term_weights = _unit(term_matrix[order])
    film_vectors, _ = _unit(film_matrix)

    return TextIndex(
        terms=vocabulary,
        offsets=offsets,
        postings=np.array([row for row, _ in flat], dtype=np.uint32),
        impacts=np.array([impact for _, impact in flat], dtype=np.uint8),
        term_vectors=term_vectors,
        term_weights=term_weights,
        film_vectors=film_vectors,
    )


def _int8(vectors: np.ndarray) -> bytes:
    return (
        np.clip(np.rint(vectors * VECTOR_SCALE), -127, 127).astype(np.int8).tobytes()
    )


def write_text_index(index: TextIndex, output_dir: Path) -> dict:
    """Write the index files and return the manifest ``search`` entry."""

    (output_dir / TERMS_FILE).write_text("\n".join(index.terms), encoding="utf-8")
    (output_dir / POSTINGS_FILE).write_bytes(
        index.offsets.astype("<u4").tobytes()
        + index.postings.astype("<u4").tobytes()
        + index.impacts.tobytes()
    )
    (output_dir / SEMANTIC_FILE).write_bytes(
        index.term_weights.astype("<f4").tobytes()
        + _int8(index.term_vectors)
        + _int8(index.film_vectors)
    )
    return {
        "terms": len(index.terms),
        "postings": int(index.postings.size),
        "semantic_terms": int(index.term_vectors.shape[0]),
        "dimensions": int(index.term_vectors.shape[1]),
    }


__all__ = ["TextIndex", "build_text_index", "stem", "terms", "write_text_index"]
