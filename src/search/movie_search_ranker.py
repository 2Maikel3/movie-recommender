from __future__ import annotations

import re
from typing import Any


class MovieSearchRanker:
    """
    Rank movie search candidates according to title relevance.
    """

    def __init__(
        self,
        exact_weight: float = 1.0,
        prefix_weight: float = 0.8,
        word_weight: float = 0.6,
        fuzzy_weight: float = 0.3,
    ):
        weights = {
            "exact": exact_weight,
            "prefix": prefix_weight,
            "word": word_weight,
            "fuzzy": fuzzy_weight,
        }

        if any(weight < 0 for weight in weights.values()):
            raise ValueError("weights must be non-negative")

        if all(weight == 0 for weight in weights.values()):
            raise ValueError("at least one weight must be greater than 0")

        self.weights = weights

    @staticmethod
    def _normalize(text: str) -> str:
        """
        Normalize text for comparison.
        """

        text = text.lower().strip()

        text = re.sub(
            r"[^\w\s]",
            " ",
            text,
            flags=re.UNICODE,
        )

        text = re.sub(
            r"\s+",
            " ",
            text,
        )

        return text

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """
        Split normalized text into words.
        """

        normalized = MovieSearchRanker._normalize(text)

        if not normalized:
            return []

        return normalized.split()

    def _exact_score(
        self,
        query: str,
        title: str,
    ) -> float:
        return float(
            self._normalize(query)
            == self._normalize(title)
        )

    def _prefix_score(
        self,
        query: str,
        title: str,
    ) -> float:
        normalized_query = self._normalize(query)
        normalized_title = self._normalize(title)

        if not normalized_query or not normalized_title:
            return 0.0

        if normalized_title.startswith(normalized_query):
            return 1.0

        return 0.0

    def _word_score(
        self,
        query: str,
        title: str,
    ) -> float:
        query_words = self._tokenize(query)
        title_words = self._tokenize(title)

        if not query_words or not title_words:
            return 0.0

        matched_words = sum(
            word in title_words
            for word in query_words
        )

        return matched_words / len(query_words)

    def _fuzzy_score(
        self,
        query: str,
        title: str,
    ) -> float:
        """
        Simple character-level similarity.

        Uses SequenceMatcher from the Python standard library,
        so no additional dependency is required.
        """

        from difflib import SequenceMatcher

        normalized_query = self._normalize(query)
        normalized_title = self._normalize(title)

        if not normalized_query or not normalized_title:
            return 0.0

        return SequenceMatcher(
            None,
            normalized_query,
            normalized_title,
        ).ratio()

    def score(
        self,
        query: str,
        candidate: dict[str, Any],
    ) -> float:
        """
        Calculate the relevance score of one candidate.
        """

        title = candidate.get("title", "")

        if not isinstance(title, str):
            return 0.0

        exact = self._exact_score(
            query,
            title,
        )

        prefix = self._prefix_score(
            query,
            title,
        )

        word = self._word_score(
            query,
            title,
        )

        fuzzy = self._fuzzy_score(
            query,
            title,
        )

        return (
            self.weights["exact"] * exact
            + self.weights["prefix"] * prefix
            + self.weights["word"] * word
            + self.weights["fuzzy"] * fuzzy
        )

    def rank(
        self,
        query: str,
        candidates: list[dict[str, Any]],
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Rank candidates according to title relevance.
        """

        if not isinstance(query, str):
            raise TypeError("query must be a string")

        if limit <= 0:
            raise ValueError("limit must be greater than 0")

        if not candidates:
            return []

        ranked = []

        for candidate in candidates:
            result = dict(candidate)

            result["search_score"] = self.score(
                query,
                candidate,
            )

            ranked.append(result)

        ranked.sort(
            key=lambda result: result["search_score"],
            reverse=True,
        )

        return ranked[:limit]