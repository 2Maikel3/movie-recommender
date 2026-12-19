# Movie Recommender

Recomendador de películas con dos formas de buscar: por películas que te gustan
("parecidas a *Interstellar*") y por lenguaje natural ("parecida a *Dune* con
ambientación de *Blade Runner*").

> **Estado:** en reestructuración. El código actual es el pipeline de datos en
> Python y una app Streamlit provisional. La arquitectura objetivo (pipeline
> offline + web en Vercel) está en [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Requisitos

- Python 3.11 o superior.
- Un token de lectura de la API de TMDB para descargar el catálogo
  (copia `.env.example` a `.env` y rellénalo).

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"          # pipeline y tests
pip install -e ".[ml,app,dev]"   # además: modelo de embeddings y app Streamlit
```

## Tests

```bash
pytest                       # tests unitarios: sin red ni datos reales
pytest --run-integration     # además tests/integration: necesita data/, el
                             # extra "ml" y TMDB_API_TOKEN
ruff check .
```

Los tests unitarios usan un catálogo sintético de 10 películas en
`tests/fixtures/movies.jsonl` con el esquema SQLite real.

## Regenerar los datos locales (`data/`)

La carpeta `data/` no está en git. Para crearla desde cero, desde la raíz del
repositorio:

```bash
python -m src.ingestion.build_candidate_pool     # candidatos desde TMDB
python -m src.ingestion.catalog_selector         # selección del catálogo
python -m src.ingestion.tmdb_details_ingest      # detalles de cada película
python -m src.database.database                  # crear el esquema SQLite
python -m src.database.catalog_loader            # cargar el catálogo
python -m src.database.build_search_index        # índice de texto (FTS5)
python -m src.embeddings.build_embeddings        # vectores (app Streamlit actual)
```

Para volver a descargar los textos en español hace falta repetir el paso de
detalles (`tmdb_details_ingest`), que ahora pide también las traducciones.

## Paquete de datos para la web

Desde el JSONL de detalles se genera el paquete versionado que consumirá la
web (contrato en [`contracts/README.md`](contracts/README.md)):

```bash
python -m src.pipeline.build                       # vectoriza con el AI Gateway (AI_GATEWAY_API_KEY)
python -m src.pipeline.build --embedder hashing    # prueba rápida sin modelo
```

Escribe `data/package/`. Todo el proceso, de TMDB al paquete, está en `./scripts/build_data.sh` (ver [`docs/RUNBOOK.md`](docs/RUNBOOK.md)). El modelo por defecto es provisional: la fase 2
compara modelos con el benchmark y fija el definitivo.

## Web (Next.js)

La web vive en `web/` y solo lee el paquete de datos. Con el paquete de ejemplo
incluido (`web/sample-data/`, 9 películas sintéticas) funciona sin nada más:

```bash
cd web
npm install
npm run dev          # http://localhost:3000
npm test             # tests del motor de búsqueda y del lector del paquete
```

Variables de entorno:

| Variable | Para qué |
| --- | --- |
| `PACKAGE_DIR` | Carpeta con un paquete real, p. ej. `../data/package` |
| `PACKAGE_URL` | URL base de un paquete publicado (Vercel Blob), para producción |
| `AI_GATEWAY_API_KEY` | Activa la búsqueda semántica del texto libre (vectoriza la consulta vía Vercel AI Gateway con el mismo modelo del catálogo). Sin ella, el texto libre se busca por palabras |

## App provisional (Streamlit, se retirará)

```bash
streamlit run app.py
```

## Estructura

```text
src/
  ingestion/       descarga y selección del catálogo desde TMDB
  database/        esquema SQLite, carga e índice de texto
  embeddings/      generación y búsqueda de vectores
  recommendation/  recomendadores (TF-IDF, híbrido, adaptativo)
  ranking/         nota ponderada y reordenación
  search/          búsqueda por texto y filtros
  graph/           similitud por personas y keywords compartidos
  evaluation/      dataset y métricas de evaluación
tests/
  unit/            sin red ni datos reales (los ejecuta la CI)
  integration/     necesitan data/, modelos o la API de TMDB
  fixtures/        catálogo sintético
docs/
  ARCHITECTURE.md  arquitectura objetivo y plan por fases
  archive/         diseño anterior, solo como referencia
```
