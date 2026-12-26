# Contrato del paquete de datos

El pipeline offline (Python) escribe un paquete versionado y la web (Vercel) lo
lee. La definición ejecutable está en `src/pipeline/contract.py`; este fichero
la documenta para quien escriba el lector en TypeScript.

Ficheros (todos en little-endian), con `N = film_count`, `D = embedding.dimensions`
y `K = neighbors.k`, tal como los declara `manifest.json`:

| Fichero | Formato |
| --- | --- |
| `manifest.json` | JSON: `format_version`, `package_version`, `created_at`, `film_count`, `languages`, `embedding {model, dimensions, dtype, scale}`, `neighbors {k, source, layout}`, `files {nombre: {sha256, bytes}}` |
| `films.json` | Lista de N fichas (películas y series): `media` (`movie` o `tv`), `id` (único solo dentro de cada tipo), `title {es, en, original}`, `overview {es, en}`, `year`, `genres`, `rating`, `votes`, `popularity`, `quality`, `poster`, `runtime`, `language`, `directors`, `cast`, `providers_es [{id, name, type, logo}]`; las series añaden `seasons`, `episodes`, `ended`, `last_year`, y en ellas `directors` son sus creadores y `runtime` la duración de un episodio |
| `vectors.i8.bin` | `int8[N*D]`, fila `i` = película `i` de `films.json`. Valor real = `x / embedding.scale`. Filas normalizadas (norma 1) antes de cuantizar |
| `neighbors.bin` | `uint32[N*K]` índices de película, seguido de `float32[N*K]` similitudes. Fila `i` ordenada de más a menos parecida; no incluye la propia película |
| `moods.json` (opcional) | JSON: `scale`, `moods [{id, label {es, en}, terms}]`, `feeling_terms`. Vocabulario de sensaciones; `terms` están normalizados y un `*` final indica prefijo |
| `moods.u8.bin` (opcional) | `uint8[N*M]`, `M = moods.count`; fila `i` = película `i`, columna `j` = `moods[j]`. Intensidad = `x / moods.scale` (0..1) |
| `terms.txt` (opcional) | Vocabulario del índice, una raíz por línea, de más a menos frecuente. Las primeras `search.semantic_terms` tienen vector |
| `postings.bin` (opcional) | `uint32[terms+1]` desplazamientos, `uint32[P]` películas y `uint8[P]` pesos BM25F, con `P = search.postings`. La raíz `t` ocupa `[off[t], off[t+1])` |
| `semantic.bin` (opcional) | `float32[S]` peso de cada raíz, `int8[S*d]` vectores de las raíces e `int8[N*d]` vectores de las películas, con `S = search.semantic_terms` y `d = search.dimensions` |
| `title_index.json` | Lista de `{t, i}`: título normalizado (minúsculas, sin acentos ni puntuación) → índice de película |

Los dos ficheros de sensaciones van juntos: si `manifest.json` tiene la clave
`moods {count, scale}`, ambos están en `files` y el lector los verifica. Un paquete
sin ellos sigue siendo válido; la web simplemente no ofrece búsqueda por sensaciones.
Se calculan en `src/pipeline/moods.py` con keywords de TMDB, géneros y similitud
del vector de la película con una descripción de cada sensación (mismo modelo).

Los tres ficheros del índice también van juntos: si `manifest.json` tiene la clave
`search {terms, postings, semantic_terms, dimensions}`, están los tres en `files`. El vector de una
consulta es la suma de `peso * vector` de sus raíces: no hace falta ningún modelo. Sin ellos, la web
construye en memoria un índice solo de palabras. `stem()` está en Python y en TypeScript y debe dar
lo mismo; `contracts/stems.json` lo comprueba en ambos lados.

Las series se mezclan con las películas en los mismos ficheros. Los vecinos de una película son películas y los de una serie, series. `manifest.json` cuenta cada tipo en `media`. Una ficha sin `media` es una película.

Reglas:

- Todo cambio incompatible sube `format_version`; el lector debe rechazar versiones que no conozca.
- El lector debe verificar el `sha256` de cada fichero antes de usarlo.
- El modelo de `embedding.model` es el mismo que debe usarse para vectorizar las consultas.

Lector de referencia: `read_package()` en `src/pipeline/export.py`.
