"""Comprueba que las credenciales de TMDB funcionan sin revelar secretos."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_local_env(path: Path) -> None:
    """Carga variables simples de un archivo .env sin añadir dependencias."""
    if not path.exists():
        raise FileNotFoundError("No existe .env. Crea uno a partir de .env.example.")

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def build_request() -> Request:
    token = os.getenv("TMDB_READ_ACCESS_TOKEN")
    api_key = os.getenv("TMDB_API_KEY")

    if token:
        return Request(
            "https://api.themoviedb.org/3/configuration",
            headers={"Authorization": f"Bearer {token}", "accept": "application/json"},
        )
    if api_key:
        return Request(
            f"https://api.themoviedb.org/3/configuration?api_key={api_key}",
            headers={"accept": "application/json"},
        )
    raise ValueError("Define TMDB_READ_ACCESS_TOKEN o TMDB_API_KEY en .env.")


def main() -> int:
    try:
        load_local_env(PROJECT_ROOT / ".env")
        with urlopen(build_request(), timeout=15) as response:
            if response.status != 200:
                raise RuntimeError(f"TMDB respondió con HTTP {response.status}.")
    except (FileNotFoundError, ValueError, RuntimeError) as error:
        print(f"Error de configuración: {error}")
        return 1
    except HTTPError as error:
        print(f"TMDB rechazó la solicitud (HTTP {error.code}). Revisa la credencial en .env.")
        return 1
    except URLError:
        print("No se pudo conectar con TMDB. Revisa tu conexión a Internet.")
        return 1

    print("Conexión con TMDB verificada correctamente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
