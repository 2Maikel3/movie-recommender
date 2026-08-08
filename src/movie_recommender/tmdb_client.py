"""Cliente mínimo y seguro para consultar la API de TMDB."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


BASE_URL = "https://api.themoviedb.org/3"


def load_local_env(path: Path) -> None:
    """Carga variables simples de .env sin depender todavía de python-dotenv."""
    if not path.exists():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


class TMDBClient:
    """Cliente con reintentos para peticiones JSON de TMDB."""

    def __init__(self, *, max_retries: int = 3, request_pause: float = 0.25) -> None:
        self.token = os.getenv("TMDB_READ_ACCESS_TOKEN")
        self.api_key = os.getenv("TMDB_API_KEY")
        if not self.token and not self.api_key:
            raise ValueError("Define TMDB_READ_ACCESS_TOKEN o TMDB_API_KEY en .env.")
        self.max_retries = max_retries
        self.request_pause = request_pause

    def get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        query = dict(params or {})
        headers = {"accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        else:
            query["api_key"] = self.api_key

        url = f"{BASE_URL}{path}?{urlencode(query, doseq=True)}"
        for attempt in range(self.max_retries + 1):
            try:
                request = Request(url, headers=headers)
                with urlopen(request, timeout=30) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                time.sleep(self.request_pause)
                return payload
            except HTTPError as error:
                retryable = error.code == 429 or 500 <= error.code < 600
                if not retryable or attempt == self.max_retries:
                    raise RuntimeError(f"TMDB respondió con HTTP {error.code} para {path}.") from error
            except URLError as error:
                if attempt == self.max_retries:
                    raise RuntimeError(f"No se pudo conectar con TMDB para {path}.") from error

            time.sleep(2**attempt)

        raise RuntimeError("No se pudo completar la petición a TMDB.")
