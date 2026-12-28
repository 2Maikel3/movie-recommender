# Runbook: datos y despliegue

## 1. Generar los datos (en tu ordenador)

Requisitos: Python 3.11 o superior y un token de TMDB. No hace falta ninguna API de pago.

```bash
cp .env.example .env     # rellena TMDB_API_TOKEN
./scripts/build_data.sh
```

El script crea `.venv`, instala dependencias, descarga el catálogo de TMDB (se puede
interrumpir y relanzar: continúa donde lo dejó y no repite las películas que ya están en
`data/raw/`), calcula vectores, sensaciones e índice de búsqueda y escribe `data/package/`.

- **Tamaño del catálogo:** recorre TMDB año por año y se queda con todo lo que tenga al menos
  30 votos (5 si es cine en español), más los estrenos populares, y se queda con los de nota 6,5
  o más, o con 500 votos o más (`src/ranking/relevance.py`). Hay un tope de seguridad de 60.000. Para
  cambiarlo: `CATALOG_MIN_VOTES=20 ./scripts/build_data.sh`.
- **Qué se publica:** se descartan las películas sin cartel, las de adultos y las que casi nadie
  ha votado (menos de 5 votos y poca popularidad) y las que no pasan el filtro de nota anterior.
- **Texto libre:** lo resuelve el índice de búsqueda del paquete (`src/pipeline/textindex.py`),
  sin modelos ni claves. `EMBEDDER` solo afecta a "parecidas a X".
- **Modelos (`EMBEDDER`):** por defecto, uno local y gratuito. `gemini` y `gateway:...` siguen
  disponibles; si se usan, la web suma su vector al del índice cuando tiene la clave.
- **Solo rehacer el índice** de un paquete ya generado (segundos):
  `python -m src.pipeline.build --index-only --output web/data/package`
- Para refrescar los datos de las películas ya descargadas, borra `data/raw/` antes.

### Series

`./scripts/build_data.sh` descarga películas y series. Para añadir las series a las películas ya
descargadas, sin volver a pedir las películas:

```bash
./scripts/series.sh                                 # escribe data/package-series/
INGEST=series ./scripts/build_data.sh               # lo mismo, sobre data/package/
```

Se descargan las series con al menos 10 votos (5 si son en español) y los estrenos populares,
con el mismo filtro de nota y un tope de seguridad de 25.000, sin noticiarios ni programas de entrevistas. `SERIES_MIN_VOTES` cambia el umbral.

## 2. Probar la web con los datos reales

```bash
cd web
npm install
PACKAGE_DIR=../data/package npm run dev
npm test                 # incluye tests/relevance: calidad del buscador con el paquete real
```

## 3. Publicar el paquete

El flujo `Update catalogue` de GitHub Actions (`.github/workflows/catalogue.yml`) lo hace solo
cada lunes: descarga TMDB, genera el paquete, comprueba que no ha encogido y que el buscador
sigue pasando las pruebas, lo sube a GitHub Releases y apunta a él en `web/package-release.json`.
Vercel despliega al recibir ese commit.

- **Una sola vez:** en GitHub, Settings > Secrets and variables > Actions, crea el secreto
  `TMDB_API_TOKEN`.
- **A mano:** pestaña Actions > Update catalogue > Run workflow. `force` publica aunque fallen
  las comprobaciones.
- **Volver a unos datos anteriores:** revierte el commit de `web/package-release.json`.

La web comprime el paquete antes de `dev` y `build` (`web/scripts/package.mjs`), así ocupa la
mitad en la función de Vercel.

## 4. Desplegar la web en Vercel

1. Importa el repositorio en Vercel y fija **Root Directory** en `web`.
2. No hace falta ninguna variable de entorno. Opcionales: `PACKAGE_URL`, `GEMINI_API_KEY` y `AI_GATEWAY_API_KEY`.
3. Despliega.

Si se usa una API de embeddings, el modelo de `manifest.json` es el que la web usa para las consultas.
