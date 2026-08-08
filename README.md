# Movie Discovery & Hybrid Recommender

Proyecto de portafolio para construir un recomendador de películas de forma
iterativa. El producto final combinará similitud por contenido, señales de
usuarios y búsqueda en lenguaje natural.

## Objetivo

Ayudar a descubrir películas relevantes mediante dos entradas:

- **"Me gustó esta película"**: mostrar títulos similares por contenido.
- **"Busco una película…"**: interpretar una consulta en lenguaje natural y
  recuperar títulos semánticamente cercanos, respetando filtros cuando sea
  posible.

La primera versión no será personalizada: dado un título, recomendará cinco
películas similares y explicará brevemente cada recomendación.

## Desarrollo por fases

1. **Datos y exploración**: obtener metadatos de películas y entender su
   calidad, cobertura y campos disponibles.
2. **Recomendación por contenido — baseline**: TF-IDF y similitud coseno sobre
   sinopsis, géneros, reparto, dirección y palabras clave.
3. **Recomendación semántica**: embeddings de texto y búsqueda vectorial.
4. **Personalización colaborativa**: usar valoraciones de MovieLens para
   modelar preferencias de usuarios.
5. **Sistema híbrido**: combinar las señales de contenido y colaboración.
6. **Producto y evaluación**: interfaz, explicaciones, métricas y despliegue.

Los grafos se evaluarán como extensión posterior: solo se incorporarán si
aportan una mejora medible o una experiencia de exploración distinta.

## Fuentes de datos previstas

- **TMDB**: metadatos de películas (sinopsis, géneros, personas y palabras
  clave), obtenidos de forma reproducible mediante su API.
- **MovieLens**: ratings, tags y enlaces externos, que se usarán más adelante
  para la parte colaborativa.

No se versionan datos descargados ni credenciales. Las variables locales se
guardarán en `.env`.

### Configuración local de TMDB

1. Copia `.env.example` como `.env`.
2. Añade **solo una** credencial: `TMDB_READ_ACCESS_TOKEN` (recomendada) o
   `TMDB_API_KEY`.
3. No subas ni compartas el archivo `.env`.

Puedes comprobar la configuración sin imprimir ninguna credencial:

```powershell
.\.venv\Scripts\python scripts\check_tmdb_connection.py
```

## Estructura

```text
data/
  raw/          # Descargas o respuestas de API sin modificar
  interim/      # Transformaciones intermedias
  processed/    # Datos listos para los modelos
notebooks/      # Exploración y experimentos, numerados por fase
src/
  movie_recommender/  # Código reutilizable del proyecto
tests/          # Tests del código de src/
```

## Estado actual

Estamos en la fase 1. El próximo paso es elegir el tamaño de la primera
colección de películas y obtener los datos de TMDB de manera segura y
reproducible.

El esquema y las reglas de calidad del primer catálogo están definidos en
[`docs/data_contract.md`](docs/data_contract.md).

### Extracción inicial de TMDB

Primero realiza una extracción pequeña de prueba:

```powershell
.\.venv\Scripts\python scripts\extract_tmdb_catalog.py --max-movies 10 --run-name smoke-test
```

Cuando esa prueba termine correctamente, la extracción objetivo es:

El extractor reparte el cupo de forma uniforme entre los años incluidos. Para
crear el catálogo equilibrado:

```powershell
.\.venv\Scripts\python scripts\extract_tmdb_catalog.py --max-movies 5000 --run-name balanced-5000
```

### Construir el catálogo de contenido

Tras una extracción completa, instala las dependencias y transforma los JSON
crudos en Parquet:

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python scripts\build_content_catalog.py --run-name balanced-5000 --output-name balanced-5000
```

Después abre `notebooks/01_exploracion_catalogo.ipynb` con el intérprete de
`.venv` para revisar la calidad y distribución del catálogo.
