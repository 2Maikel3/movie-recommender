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


class GatewayEmbedder:
    """Embeddings through the Vercel AI Gateway, e.g. ``openai/text-embedding-3-small``.

    This is the SAME service and model the web app uses to vectorise queries, so the
    catalogue and the queries live in the same vector space. Needs AI_GATEWAY_API_KEY.
    """

    URL = "https://ai-gateway.vercel.sh/v1/embeddings"

    def __init__(
        self,
        model: str,
        dimensions: int,
        api_key: str | None = None,
        batch_size: int = 96,
        session=None,
    ) -> None:
        import os

        import requests

        key = api_key or os.getenv("AI_GATEWAY_API_KEY")
        if not key:
            raise RuntimeError("AI_GATEWAY_API_KEY is not configured.")

        self.name = model
        self.dimensions = dimensions
        self.batch_size = batch_size
        self._session = session or requests.Session()
        self._headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }

    def embed(self, texts: list[str]) -> np.ndarray:
        rows: list[list[float]] = []

        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            response = self._session.post(
                self.URL,
                headers=self._headers,
                json={
                    "model": self.name,
                    "input": batch,
                    "dimensions": self.dimensions,
                },
                timeout=120,
            )
            response.raise_for_status()
            data = sorted(response.json()["data"], key=lambda d: d["index"])
            if len(data) != len(batch):
                raise ValueError("gateway returned a different number of rows")
            rows.extend(item["embedding"] for item in data)
            print(f"Embedded {min(start + self.batch_size, len(texts))}/{len(texts)}")

        matrix = np.asarray(rows, dtype=np.float32)
        if matrix.shape[1] != self.dimensions:
            raise ValueError(
                f"gateway returned {matrix.shape[1]} dimensions, "
                f"expected {self.dimensions}"
            )
        return normalise_rows(matrix)


def get_embedder(spec: str) -> Embedder:
    """Build an embedder from a command-line spec.

    - ``hashing`` / ``hashing:256``: test embedder.
    - ``gateway:openai/text-embedding-3-small:512``: AI Gateway model, optional dimensions.
    - anything else: a local sentence-transformers model name.
    """

    if spec.startswith("hashing"):
        _, _, size = spec.partition(":")
        return HashingEmbedder(int(size) if size else 128)

    if spec.startswith("gateway:"):
        model, _, size = spec.removeprefix("gateway:").rpartition(":")
        if not size.isdigit():
            model, size = f"{model}:{size}" if model else size, ""
        return GatewayEmbedder(model, int(size) if size else 1536)

    return SentenceTransformerEmbedder(spec)
