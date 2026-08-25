import os
import time
from typing import Any

import requests
from dotenv import load_dotenv


class TMDBClient:
    """Client for interacting with the TMDB API."""

    BASE_URL = "https://api.themoviedb.org/3"

    def __init__(
        self,
        timeout: int = 30,
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ) -> None:
        load_dotenv()

        self.api_token = os.getenv("TMDB_API_TOKEN")

        if not self.api_token:
            raise ValueError(
                "TMDB_API_TOKEN is not configured in the environment."
            )

        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay

        self.session = requests.Session()

        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.api_token}",
                "accept": "application/json",
            }
        )

    def _get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Perform a GET request against the TMDB API with retries."""

        url = f"{self.BASE_URL}/{endpoint.lstrip('/')}"

        last_exception: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.get(
                    url,
                    params=params,
                    timeout=self.timeout,
                )

                response.raise_for_status()

                return response.json()

            except requests.RequestException as exc:
                last_exception = exc

                print(
                    f"Request failed "
                    f"(attempt {attempt}/{self.max_retries}): {exc}"
                )

                if attempt < self.max_retries:
                    time.sleep(
                        self.retry_delay * attempt
                    )

        raise RuntimeError(
            f"TMDB request failed after "
            f"{self.max_retries} attempts."
        ) from last_exception

    def get_movie(self, movie_id: int) -> dict[str, Any]:
        """Get basic information about a movie."""

        return self._get(
            f"movie/{movie_id}"
        )

    def get_movie_details(
        self,
        movie_id: int,
    ) -> dict[str, Any]:
        """Get enriched movie information."""

        return self._get(
            f"movie/{movie_id}",
            params={
                "append_to_response": (
                    "credits,keywords,external_ids,"
                    "watch/providers"
                ),
            },
        )

    def discover_movies(
        self,
        page: int = 1,
        language: str = "en-US",
        sort_by: str = "popularity.desc",
    ) -> dict[str, Any]:
        """Discover movies using TMDB's discovery endpoint."""

        return self._get(
            "discover/movie",
            params={
                "page": page,
                "language": language,
                "sort_by": sort_by,
                "include_adult": "false",
                "include_video": "false",
            },
        )