"""Mood profiles: keywords and genres push the right moods up."""

import numpy as np

from src.pipeline.embedders import HashingEmbedder
from src.pipeline.moods import MOODS, mood_scores, mood_vocabulary


def column(mood_id: str) -> int:
    return [m.id for m in MOODS].index(mood_id)


def movie(genres, keywords):
    return {
        "genres": [{"name": g} for g in genres],
        "keywords": {"keywords": [{"name": k} for k in keywords]},
    }


def test_keywords_and_genres_drive_the_scores():
    movies = [
        movie(["Thriller", "Mystery"], ["psychological thriller", "twist ending", "paranoia"]),
        movie(["Comedy", "Family"], ["feel-good", "hilarious"]),
    ]
    embedder = HashingEmbedder(32)
    vectors = embedder.embed(["thriller asylum island", "comedy family dog"])

    scores = mood_scores(movies, vectors, embedder)

    assert scores.dtype == np.uint8
    assert scores[0, column("paranoid")] > scores[1, column("paranoid")]
    assert scores[0, column("twist")] > scores[1, column("twist")]
    assert scores[1, column("funny")] > scores[0, column("funny")]
    assert scores[1, column("heartwarming")] > scores[0, column("heartwarming")]


def test_vocabulary_terms_are_normalised():
    vocabulary = mood_vocabulary()

    terms = {t for m in vocabulary["moods"] for t in m["terms"]}
    assert "angusti*" in terms
    assert "humor negro" in terms
    assert all(t == t.lower() and "á" not in t for t in terms)
