# Runbook: datos y despliegue

## 1. Generar los datos (en tu ordenador)

Requisitos: Python 3.11 o superior, un token de TMDB y una clave del AI Gateway de Vercel.

```bash
cp .env.example .env     # rellena TMDB_API_TOKEN y AI_GATEWAY_API_KEY
./scripts/build_data.sh
```

El script crea `.venv`, instala dependencias, descarga el catálogo de TMDB (el paso
lento; se puede interrumpir y relanzar, continúa donde lo dejó), vectoriza con el
modelo del AI Gateway y escribe `data/package/`.

- Prueba rápida sin claves de API: `SKIP_INGEST=1 EMBEDDER=hashing ./scripts/build_data.sh`
  (necesita `data/raw/tmdb_movie_details.jsonl`).
- Coste aproximado de vectorizar 10.000 películas con `text-embedding-3-small`: unos 0,05 $.
- Para actualizar los datos más adelante, borra `data/raw/` y vuelve a ejecutar el script.

## 2. Probar la web con los datos reales

```bash
cd web
npm install
PACKAGE_DIR=../data/package AI_GATEWAY_API_KEY=... npm run dev
```

## 3. Publicar el paquete

Sube los cinco ficheros de `data/package/` a un almacén de Vercel Blob (público, solo
lectura) bajo una carpeta con la versión del paquete, por ejemplo
`packages/20261219-215044/`. La URL base de esa carpeta es el valor de `PACKAGE_URL`.

## 4. Desplegar la web en Vercel

1. Importa el repositorio en Vercel y fija **Root Directory** en `web`.
2. Variables de entorno del proyecto: `PACKAGE_URL` (paso 3) y `AI_GATEWAY_API_KEY`.
3. Despliega. Cada actualización de datos es: ejecutar el script, subir el nuevo paquete
   a Blob y cambiar `PACKAGE_URL` (vuelta atrás: poner la URL anterior).

El modelo de `manifest.json` debe ser el mismo que usa la web para las consultas; la web
solo vectoriza texto libre si ese modelo es de la forma `proveedor/modelo`.
