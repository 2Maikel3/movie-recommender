# Movie Recommender

Recomendador de películas y series con dos formas de buscar: por películas que te gustan
("parecidas a *Interstellar*") y por lenguaje natural ("parecida a *Dune* con
ambientación de *Blade Runner*").

> **Estado:** pipeline de datos en Python (offline) + web Next.js en Vercel (`web/`).
> La arquitectura está en [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Requisitos

- Python 3.11 o superior.
- Un token de lectura de la API de TMDB para descargar el catálogo
  (copia `.env.example` a `.env` y rellénalo).

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"          # pipeline y tests
pip install -e ".[ml,dev]"       # además: modelo de embeddings local (sentence-transformers)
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
```

Para volver a descargar los textos en español hace falta repetir el paso de
detalles (`tmdb_details_ingest`), que ahora pide también las traducciones.

## Paquete de datos para la web

Desde el JSONL de detalles se genera el paquete versionado que consumirá la
web (contrato en [`contracts/README.md`](contracts/README.md)):

```bash
python -m src.pipeline.build                       # modelo local gratuito (extra "ml")
python -m src.pipeline.build --index-only          # solo rehace el índice de búsqueda
python -m src.pipeline.build --embedder hashing    # prueba rápida sin modelo
```

Escribe `data/package/`. Todo el proceso, de TMDB al paquete, está en `./scripts/build_data.sh` (ver [`docs/RUNBOOK.md`](docs/RUNBOOK.md)).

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
| `GEMINI_API_KEY` | Opcional. Si el paquete se generó con `EMBEDDER=gemini`, suma el vector de Gemini de la consulta al índice local |
| `AI_GATEWAY_API_KEY` | Opcional y de pago. Igual, para paquetes generados con `gateway:...` |

El catálogo publicado se renueva cada semana solo (ver [`docs/RUNBOOK.md`](docs/RUNBOOK.md)).

El buscador no necesita ninguna clave: el texto libre se resuelve con el índice del paquete.

Orden de resultados (`web/lib/search/engine.ts`): parecido con la consulta multiplicado por lo
conocida y bien valorada que es la película. En consultas cortas ("far west", "mafia"),
`topic.ts` toma las películas que mejor encajan como ejemplos del tema, sube las que se parecen
a ellas y las de su mismo género. Si la consulta es una sola palabra, las
películas que nunca la usan (ni otra de su familia) bajan puestos. No hay listas de sinónimos por tema.

La web tiene tres pestañas (todo, películas, series). Las series reciben menos votos en TMDB, así que
`web/lib/search/audience.ts` las pone en la escala de las películas antes de ordenar.
El espacio de significado del índice se aprende solo con las películas y las series se proyectan en
él, así que añadir series apenas cambia cómo se encuentran las películas. Las pruebas de relevancia
se miden en la pestaña de películas.

La calidad se mide con `web/tests/relevance/cases.json` (consultas reales y lo que deberían
encontrar) y `topics.json` (103 temas con películas conocidas de cada uno; los `topic-new` no se
usan para ajustar pesos, solo para comprobar). `npm test` falla si una consulta que funcionaba deja de hacerlo de forma apreciable.

## Estructura

```text
src/
  ingestion/       descarga y selección del catálogo desde TMDB
  database/        esquema SQLite, carga e índice de texto
  pipeline/        genera el paquete de datos para la web (embeddings, vecinos, contrato)
  recommendation/  vecinos TF-IDF (content_based)
  ranking/         nota ponderada (quality_score)
tests/
  unit/            sin red ni datos reales (los ejecuta la CI)
  integration/     necesitan data/, modelos o la API de TMDB
  fixtures/        catálogo sintético
docs/
  ARCHITECTURE.md  arquitectura objetivo y plan por fases
  archive/         diseño anterior, solo como referencia
```
