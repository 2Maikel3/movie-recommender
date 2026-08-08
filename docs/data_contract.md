# Contrato de datos — Fase 1: recomendación por contenido

## Propósito

Construir un catálogo de aproximadamente 5.000 películas con metadatos
suficientes para recomendar títulos similares y explicar el motivo de cada
recomendación.

La fuente principal será TMDB. Esta fase no usa todavía ratings de usuarios:
MovieLens se incorporará al empezar la parte colaborativa.

## Alcance inicial del catálogo

La muestra debe incluir películas de distintas épocas, idiomas y niveles de
popularidad. Para evitar que los años recientes agoten el cupo, el extractor
asigna una cuota prácticamente igual a cada año entre 1980 y 2025 y, dentro de
cada año, ordena por popularidad. No será simplemente una lista de los títulos
más populares ni una colección limitada al cine reciente.

Excluiremos inicialmente películas sin título, sin fecha de estreno o sin
sinopsis. Conservaremos una copia cruda para poder revisar y cambiar estos
criterios sin volver a consultar la API.

## Capas y formatos

| Capa | Ruta | Formato | Contenido |
| --- | --- | --- | --- |
| Cruda | `data/raw/tmdb/` | JSON | Respuestas originales de TMDB, sin modificar. |
| Intermedia | `data/interim/` | Parquet | Una fila por película con listas aún estructuradas. |
| Procesada | `data/processed/` | Parquet | Catálogo limpio y campos preparados para modelado. |

Los datos en `data/` no se suben a Git. Sí se versionan el código de
extracción, esta especificación y los metadatos de la ejecución.

## Identidad y trazabilidad

Cada película usa `tmdb_id` como clave primaria. Cuando TMDB lo proporcione,
guardaremos `imdb_id`; será útil para enlazar después con MovieLens.

Cada ejecución guardará un manifiesto con fecha, parámetros de descubrimiento,
número de resultados y errores. Las respuestas crudas se conservarán agrupadas
por ejecución para que el pipeline sea auditable.

## Esquema del catálogo procesado

| Campo | Tipo | Uso |
| --- | --- | --- |
| `tmdb_id` | entero | Identificador estable y clave primaria. |
| `imdb_id` | texto opcional | Enlace futuro con MovieLens. |
| `title` | texto | Presentación y búsqueda por título. |
| `original_title` | texto | Desambiguación. |
| `overview` | texto | Señal semántica principal. |
| `release_date` | fecha | Filtro y segmentación temporal. |
| `release_year` | entero | Versión derivada para filtros. |
| `genres` | lista de texto | Contenido y explicación. |
| `keywords` | lista de texto | Contenido y explicación. |
| `cast` | lista de texto | Contenido y explicación. |
| `director` | lista de texto | Contenido y explicación. |
| `original_language` | texto | Filtro; no se usará como señal dominante. |
| `runtime_minutes` | entero opcional | Filtro posterior. |
| `vote_average` | decimal opcional | Control de calidad, nunca señal de similitud. |
| `vote_count` | entero | Control de fiabilidad y filtro de catálogo. |
| `popularity` | decimal | Diagnóstico de sesgo y desempate opcional. |
| `poster_path` | texto opcional | Interfaz futura; no forma parte del modelo. |

## Campo de contenido para el baseline

Para el primer modelo derivaremos `content_text`, concatenando con pesos
explícitos:

- título y géneros;
- palabras clave;
- reparto y dirección;
- sinopsis.

La columna no sustituirá a los campos originales: conservarlos permite mostrar
explicaciones y ajustar los pesos sin reextraer datos.

## Validaciones mínimas

- `tmdb_id` debe ser único.
- `title`, `release_date` y `overview` no pueden estar vacíos.
- `genres`, `keywords`, `cast` y `director` siempre son listas, incluso vacías.
- Una película no puede tener una fecha de estreno futura respecto a la fecha
  de extracción, salvo que se indique expresamente en los parámetros.
- Las incidencias de API y registros descartados se anotan en el manifiesto.
