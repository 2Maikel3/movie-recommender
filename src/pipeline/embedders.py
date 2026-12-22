"""Embedding backends for the offline build.

The catalogue and, in production, free-text queries must be embedded with the
same model, so the model name is stored in the package manifest.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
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


class GeminiEmbedder:
    """Google Gemini embeddings (free tier available), e.g. ``gemini-embedding-001``.

    Documents are embedded with taskType RETRIEVAL_DOCUMENT; the web app embeds
    queries with RETRIEVAL_QUERY on the same model. Needs GEMINI_API_KEY
    (create one for free at https://aistudio.google.com/apikey).
    """

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
    RATE_LIMIT_WAIT = 61

    def __init__(
        self,
        model: str,
        dimensions: int,
        api_key: str | None = None,
        batch_size: int = 100,
        session=None,
        sleep=None,
        max_attempts: int = 8,
        cache_path=None,
    ) -> None:
        import os
        import time

        import requests

        key = api_key or os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")

        self.name = model
        self.dimensions = dimensions
        self.batch_size = batch_size
        self.max_attempts = max_attempts
        self._sleep = sleep or time.sleep
        self._session = session or requests.Session()
        self._headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
        # Finished batches are saved here, so an interrupted build resumes instead of
        # spending the free quota again.
        self._cache_path = Path(cache_path) if cache_path else None
        self._cache: dict[str, list[float]] = {}
        if self._cache_path and self._cache_path.exists():
            for line in self._cache_path.read_text("utf-8").splitlines():
                if line.strip():
                    entry = json.loads(line)
                    self._cache[entry["k"]] = entry["v"]

    @staticmethod
    def _key(text: str) -> str:
        return hashlib.sha1(text.encode("utf-8")).hexdigest()

    def _remember(self, batch: list[str], rows: list[list[float]]) -> None:
        if not self._cache_path:
            return
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        with self._cache_path.open("a", encoding="utf-8") as handle:
            for text, row in zip(batch, rows):
                key = self._key(text)
                self._cache[key] = row
                handle.write(json.dumps({"k": key, "v": row}) + "\n")

    def _payload(self, batch: list[str], nested: bool) -> dict:
        requests_ = []
        for text in batch:
            item: dict = {
                "model": f"models/{self.name}",
                "content": {"parts": [{"text": text}]},
            }
            options = {
                "taskType": "RETRIEVAL_DOCUMENT",
                "outputDimensionality": self.dimensions,
            }
            if nested:
                item["embedContentConfig"] = options
            else:
                item.update(options)
            requests_.append(item)
        return {"requests": requests_}

    def _post(self, batch: list[str]) -> list[list[float]]:
        url = f"{self.BASE_URL}/{self.name}:batchEmbedContents"
        nested = False
        for attempt in range(self.max_attempts):
            response = self._session.post(
                url, headers=self._headers, json=self._payload(batch, nested), timeout=120
            )
            status = response.status_code
            if status == 400 and not nested:
                # Newer API versions expect the options inside embedContentConfig.
                nested = True
                continue
            if status == 429:
                # The free tier counts per minute: retrying sooner only burns attempts.
                wait = self.RATE_LIMIT_WAIT
                print(f"Gemini per-minute limit reached; waiting {wait}s...")
                self._sleep(wait)
                continue
            if status >= 500:
                wait = min(60, 2 ** attempt * 2)
                print(f"Gemini returned {status}; waiting {wait}s...")
                self._sleep(wait)
                continue
            if status >= 400:
                raise RuntimeError(f"Gemini error {status}: {response.text[:300]}")
            embeddings = response.json()["embeddings"]
            if len(embeddings) != len(batch):
                raise ValueError("gemini returned a different number of rows")
            return [item["values"] for item in embeddings]
        raise RuntimeError("Gemini kept failing after several retries (rate limit?).")

    def embed(self, texts: list[str]) -> np.ndarray:
        missing = list(dict.fromkeys(t for t in texts if self._key(t) not in self._cache))
        done = len(texts) - len(missing)
        if done and missing:
            print(f"Reusing {done} cached embeddings; {len(missing)} to go")

        fresh: dict[str, list[float]] = {}
        for start in range(0, len(missing), self.batch_size):
            batch = missing[start : start + self.batch_size]
            rows = self._post(batch)
            self._remember(batch, rows)
            fresh.update(zip(batch, rows))
            print(f"Embedded {done + min(start + self.batch_size, len(missing))}/{len(texts)}")

        rows = [fresh.get(t) or self._cache[self._key(t)] for t in texts]
        matrix = np.asarray(rows, dtype=np.float32)
        if matrix.shape[1] < self.dimensions:
            raise ValueError(
                f"gemini returned {matrix.shape[1]} dimensions, expected {self.dimensions}"
            )
        # Truncated Matryoshka vectors must be re-normalised.
        return normalise_rows(matrix[:, : self.dimensions])


def get_embedder(spec: str) -> Embedder:
    """Build an embedder from a command-line spec.

    - ``hashing`` / ``hashing:256``: test embedder.
    - ``gateway:openai/text-embedding-3-small:512``: AI Gateway model, optional dimensions.
    - ``gemini:gemini-embedding-001:768``: Google Gemini (free tier), optional dimensions.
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

    if spec.startswith("gemini"):
        model, _, size = spec.removeprefix("gemini:").partition(":")
        model = model if model and model != "gemini" else "gemini-embedding-001"
        if model.isdigit():
            model, size = "gemini-embedding-001", model
        dimensions = int(size) if size.isdigit() else 768
        return GeminiEmbedder(
            model,
            dimensions,
            cache_path=Path("data") / "cache" / f"gemini-{model}-{dimensions}.jsonl",
        )

    return SentenceTransformerEmbedder(spec)
