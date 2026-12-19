"""Embedding backends for the offline build.

The catalogue and, in production, free-text queries must be embedded with the
same model, so the model name is stored in the package manifest.
"""

from __future__ import annotations

import hashlib
import re
from typing import Protocol

import numpy as np


class Embedder(Protocol):
    name: str
    dimensions: int

    def embed(self, texts: list[str]) -> np.ndarray:
        """Return an (n, dimensions) float32 array of L2-normalised rows."""


def normalise_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (matrix / norms).astype(np.float32)


class HashingEmbedder:
    """Deterministic bag-of-words embedder. For tests and dry runs only."""

    def __init__(self, dimensions: int = 128) -> None:
        self.name = f"hashing-{dimensions}"
        self.dimensions = dimensions

    def embed(self, texts: list[str]) -> np.ndarray:
        matrix = np.zeros((len(texts), self.dimensions), dtype=np.float32)

        for row, text in enumerate(texts):
            for token in re.findall(r"\w+", text.lower()):
                digest = hashlib.sha256(token.encode()).digest()
                column = int.from_bytes(digest[:4], "big") % self.dimensions
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                matrix[row, column] += sign

        return normalise_rows(matrix)


class SentenceTransformerEmbedder:
    """Local sentence-transformers model (extra ``ml``)."""

    def __init__(self, model_name: str, batch_size: int = 64) -> None:
        from sentence_transformers import SentenceTransformer

        self.name = model_name
        self.batch_size = batch_size
        self._model = SentenceTransformer(model_name)
        self.dimensions = int(
            self._model.get_sentence_embedding_dimension()
        )

    def embed(self, texts: list[str]) -> np.ndarray:
        matrix = self._model.encode(
            texts,
            batch_size=self.batch_size,
            show_progress_bar=True,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return np.asarray(matrix, dtype=np.float32)


def get_embedder(spec: str) -> Embedder:
    """``hashing`` or ``hashing:256`` or any sentence-transformers model name."""

    if spec.startswith("hashing"):
        _, _, size = spec.partition(":")
        return HashingEmbedder(int(size) if size else 128)

    return SentenceTransformerEmbedder(spec)
