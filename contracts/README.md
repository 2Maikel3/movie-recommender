# Contrato del paquete de datos

El pipeline offline (Python) escribe un paquete versionado y la web (Vercel) lo
lee. La definición ejecutable está en `src/pipeline/contract.py`; este fichero
la documenta para quien escriba el lector en TypeScript.

Ficheros (todos en little-endian), con `N = film_count`, `D = embedding.dimensions`
y `K = neighbors.k`, tal como los declara `manifest.json`:

| Fichero | Formato |
| --- | --- |
| `manifest.json` | JSON: `format_version`, `package_version`, `created_at`, `film_count`, `languages`, `embedding {model, dimensions, dtype, scale}`, `neighbors {k, source, layout}`, `files {nombre: {sha256, bytes}}` |
| `films.json` | Lista de N fichas: `id`, `title {es, en, original}`, `overview {es, en}`, `year`, `genres`, `rating`, `votes`, `popularity`, `quality`, `poster`, `runtime`, `language`, `directors`, `cast`, `providers_es [{id, name, type, logo}]` |
| `vectors.i8.bin` | `int8[N*D]`, fila `i` = película `i` de `films.json`. Valor real = `x / embedding.scale`. Filas normalizadas (norma 1) antes de cuantizar |
| `neighbors.bin` | `uint32[N*K]` índices de película, seguido de `float32[N*K]` similitudes. Fila `i` ordenada de más a menos parecida; no incluye la propia película |
| `moods.json` (opcional) | JSON: `scale`, `moods [{id, label {es, en}, terms}]`, `feeling_terms`. Vocabulario de sensaciones; `terms` están normalizados y un `*` final indica prefijo |
| `moods.u8.bin` (opcional) | `uint8[N*M]`, `M = moods.count`; fila `i` = película `i`, columna `j` = `moods[j]`. Intensidad = `x / moods.scale` (0..1) |
| `title_index.json` | Lista de `{t, i}`: título normalizado (minúsculas, sin acentos ni puntuación) → índice de película |

Los dos ficheros de sensaciones van juntos: si `manifest.json` tiene la clave
`moods {count, scale}`, ambos están en `files` y el lector los verifica. Un paquete
sin ellos sigue siendo válido; la web simplemente no ofrece búsqueda por sensaciones.
Se calculan en `src/pipeline/moods.py` con keywords de TMDB, géneros y similitud
del vector de la película con una descripción de cada sensación (mismo modelo).

Reglas:

- Todo cambio incompatible sube `format_version`; el lector debe rechazar versiones que no conozca.
- El lector debe verificar el `sha256` de cada fichero antes de usarlo.
- El modelo de `embedding.model` es el mismo que debe usarse para vectorizar las consultas.

Lector de referencia: `read_package()` en `src/pipeline/export.py`.
