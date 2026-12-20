# Arquitectura

Este documento resume la arquitectura objetivo acordada tras la auditoría de
diciembre de 2026. El informe completo (diagnóstico, alternativas evaluadas y
justificación) está en el documento de auditoría del proyecto.

## Principio

Todo el procesamiento pesado ocurre **offline**, en el ordenador del
desarrollador. La aplicación **online** (Vercel) solo lee un paquete de datos
versionado y nunca carga ni ejecuta modelos de IA.

```text
Offline (Python, local)                    Online (Vercel, TypeScript)
-----------------------                    ---------------------------
TMDB (ES + EN)                             Web Next.js
  -> catálogo SQLite + validación            /api/search  (entidades, vectores, BM25)
  -> embeddings multilingües                 /api/similar (vecinos precalculados)
  -> vecinos TF-IDF / grafo, calidad         caché CDN + límite por IP
  -> evaluación (bloquea si empeora)                 |
  -> paquete versionado  ---- Vercel Blob ---->      | solo texto libre
                                                     v
                                             API de embeddings (Vercel AI Gateway)
```

## Decisiones

| Tema | Decisión |
| --- | --- |
| Texto libre en las consultas | API de embeddings externa vía Vercel AI Gateway, con el mismo modelo usado offline para el catálogo |
| Títulos, personas, géneros, conceptos | Se reconocen sin modelo y se usan sus vectores precalculados |
| Idioma | Multilingüe: interfaz ES/EN, consultas en cualquier idioma, textos de TMDB en ambos |
| Frontend | Next.js en Vercel; la app Streamlit y los recomendadores heredados ya se retiraron |
| Índice vectorial | Fuerza bruta en memoria (~10.000 películas, int8); sin base de datos vectorial |
| Hosting | Vercel, plan Hobby |
| Datos | `data/` se regenera desde cero con el pipeline |

## Paquete de datos (contrato offline/online)

| Fichero | Contenido |
| --- | --- |
| `manifest.json` | versión, modelo de embeddings, dimensiones, hashes |
| `films.json` | ficha por película (títulos ES/EN, año, géneros, nota, póster, proveedores en España) |
| `vectors.i8.bin` | vectores de películas en int8, mismo orden que `films.json` |
| `concepts.json` + `concepts.i8.bin` | vocabulario de conceptos, géneros y personas con su vector |
| `neighbors.bin` | top 50 vecinos precalculados por película |
| `title_index.json` | títulos y alias normalizados para reconocerlos en la consulta |
| `bm25.json` | índice léxico invertido |

El esquema vivirá en `contracts/` y lo validarán los tests de ambos lados.

## Plan por fases

| Fase | Contenido | Criterio de salida |
| --- | --- | --- |
| 0 | Saneamiento: `pyproject.toml`, imports, tests separados con fixture, CI, docs archivados | `pytest` pasa sin red ni datos; la app Streamlit sigue funcionando |
| 1 | Paquete de datos y comando `python -m src.pipeline.build`, textos ES/EN, contrato en `contracts/` (la reorganización física de carpetas se hace al final de la fase 2) | `build` genera un paquete válido y reproducible desde cero |
| 2 | Elección de modelo multilingüe y evaluación; vecinos TF-IDF + grafo | Tabla de métricas y decisión documentada aquí |
| 3 | Motor de búsqueda en TypeScript (`web/lib/search`; hecho: títulos + vectores + vecinos, texto libre por API con respaldo por palabras) | Mismo top 10 que Python en el benchmark; p95 < 300 ms sin API |
| 4 | Web Next.js (`web/`; hecha, pendiente de datos reales) y despliegue en Vercel | URL pública; actualizar datos = `build` + `publish` + variable |
