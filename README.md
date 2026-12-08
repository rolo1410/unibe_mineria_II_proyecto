# Emergencias del MSP 2021–2024 — Proyecto final de Minería de Datos Avanzada

Minería de 18,3 millones de atenciones de emergencia del Ministerio de Salud Pública del Ecuador para apoyar la asignación de recursos en la red de emergencias. Aplica cuatro técnicas (clustering, minería de procesos, minería temporal y minería espacial) e integra los resultados en un tablero de Streamlit con Plotly sobre PostgreSQL.

UNIB.E · Maestría en Big Data y Ciencia de Datos · Minería de Datos Avanzada.

Integrantes: Rolando Casigña, Kevin Motoche

## Arquitectura

```
4 CSV del MSP ──► BRONZE ──► SILVER ──► GOLDEN ──► PostgreSQL ──► Streamlit + Plotly
                 ingest.py  clean_and_   golden.py   cargar_       presentacion.py
                 (dlt)      rich.py      + notebooks postgres.py
```

| Capa | Archivo | Contenido |
|---|---|---|
| Bronze | `bronze_msp_emergencias.duckdb` | `emergencias_raw`: los CSV tal como llegan (18.353.819 filas) |
| Silver | `silver_msp_emergencias.duckdb` | `emergencias_cleaned`: datos limpios y enriquecidos (28 columnas) |
| Golden | `golden_msp_emergencias.duckdb` | 34 tablas agregadas y de resultados, en los esquemas `general`, `clustering`, `procesos`, `temporal` y `espacial` |
| Almacén | PostgreSQL | Las mismas tablas golden más `silver.emergencias_cleaned`; es la fuente del tablero |

DuckDB se usa como apoyo para el procesamiento analítico; PostgreSQL es el almacenamiento y la consulta del tablero.

## Requisitos

- Python 3.12 o superior.
- [uv](https://docs.astral.sh/uv/) (recomendado) o `pip`.
- PostgreSQL 14 o superior. Con Docker basta `docker compose up -d`.
- Graphviz (`dot`) para dibujar el grafo y la red de Petri del notebook de procesos. Es opcional: sin él el notebook corre igual y solo omite esas dos figuras.

## Instalación

```bash
# con uv
uv sync

# o con pip
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Datos

Fuente: Ministerio de Salud Pública del Ecuador, base de emergencias.
<https://almacenamiento.msp.gob.ec/index.php/s/yDCA3vZfSgZZpJk>

Descargar los cuatro archivos y dejarlos en la carpeta `data/`:

```
data/MSP_Emergencias_2021.csv
data/MSP_Emergencias_2022.csv
data/MSP_Emergencias_2023.csv
data/MSP_Emergencias_2024.csv
```

Son CSV con separador `;`, codificación UTF-8 y encabezado. No se incluyen en el repositorio por su tamaño (3,5 GB).

### Variables originales

| Variable | Descripción |
|---|---|
| `UNICODIGO` | Código del establecimiento de salud |
| `ESTABLECIMIENTO` | Nombre del establecimiento |
| `ZONA` | Zona de coordinación de salud |
| `DISTRITO` | Distrito de salud |
| `PROVINCIA`, `CANTON`, `PARROQUIA` | Ubicación del establecimiento |
| `FECHA_DE_ATENCION` | Fecha de la atención |
| `SEXO` | Sexo del paciente |
| `EDAD`, `CONDICIÓN_EDAD` | Edad y su unidad (años, meses, días u horas) |
| `NACIONALIDAD` | Nacionalidad del paciente |
| `PROVINCIA_DOM` | Provincia de residencia del paciente |
| `CIE`, `DIAGNOSTICO` | Código CIE-10 y su descripción |
| `CONDICIÓN_DIAGNÓSTICO` | Presuntivo, definitivo inicial, confirmado por laboratorio, definitivo control o no aplica |

### Variables que agrega la limpieza

`anio`, `mes`, `trimestre`, `dia_semana`, `edad_anios`, `grupo_etario`, `edad_fuera_de_rango`, `cie_categoria`, `cie_capitulo`, `cie_capitulo_nombre`, `es_duplicado` y `archivo_origen`.

## Ejecución

Todos los comandos se ejecutan desde la carpeta del proyecto. Con `pip`, reemplazar `uv run` por `python` (o quitarlo en el caso de `jupyter` y `streamlit`).

```bash
# 1. Bronze: ingesta incremental de los CSV (unos 25 s)
uv run ingest.py

# 2. Silver: limpieza y enriquecimiento (unos 25 s)
uv run clean_and_rich.py

# 3. Golden: agregados generales para el tablero
uv run golden.py

# 4. Minería: los cuatro notebooks, en este orden (el segundo usa los grupos del primero)
cd mineria
uv run jupyter nbconvert --to notebook --execute --inplace 01_clustering.ipynb
uv run jupyter nbconvert --to notebook --execute --inplace 02_mineria_procesos.ipynb
uv run jupyter nbconvert --to notebook --execute --inplace 03_mineria_temporal.ipynb
uv run jupyter nbconvert --to notebook --execute --inplace 04_mineria_espacial.ipynb
cd ..

# 5. PostgreSQL: levantar el servidor, crear las tablas y cargar los datos
docker compose up -d
uv run cargar_postgres.py              # todo (unos 4 minutos)
uv run cargar_postgres.py --solo-golden  # solo las tablas del tablero (10 s)

# 6. Tablero
uv run streamlit run presentacion.py

# 7. Presentación HTML (opcional: ya está generada en presentacion.html)
uv run generar_presentacion.py
```

Los notebooks también se pueden abrir y ejecutar desde VS Code o Jupyter.

### Carga incremental

`ingest.py` usa dlt (data load tool) y recuerda qué archivos ya cargó (nombre, tamaño y fecha de modificación). Al volver a ejecutarlo omite los archivos sin cambios, agrega los nuevos y recarga los modificados. `uv run ingest.py --full-refresh` vuelve a cargar todo.

### PostgreSQL

`cargar_postgres.py` genera `postgres/01_crear_tablas.sql` a partir de la estructura real de las bases, crea la base de datos si no existe, carga los datos, ejecuta `postgres/02_indices.sql` y verifica que cada tabla tenga el mismo número de filas que en el origen.

Si PostgreSQL no está disponible, el tablero lee la base golden de DuckDB y lo indica en la barra lateral.

## Configuración

Copia `.env.example` como `.env` (`cp .env.example .env`); ese archivo no se sube al repositorio. Todos los parámetros están en `.env`: carpeta de datos, rutas de las tres bases DuckDB, nombres de tablas, formato de los CSV y conexión a PostgreSQL (`PG_HOST`, `PG_PORT`, `PG_DATABASE`, `PG_USER`, `PG_PASSWORD`). Los valores de PostgreSQL que vienen por defecto coinciden con los de `docker-compose.yml` y son solo para uso local; cámbialos si usas otro servidor.

## Estructura del proyecto

| Ruta | Contenido |
|---|---|
| `ingest.py` | Capa bronze: ingesta incremental con dlt |
| `clean_and_rich.py` | Capa silver: 11 limpiezas y columnas derivadas |
| `golden.py` | Capa golden: esquemas y agregados generales |
| `cargar_postgres.py`, `postgres/` | Scripts de creación y carga de PostgreSQL |
| `presentacion.py` | Tablero de Streamlit con Plotly |
| `generar_presentacion.py`, `presentacion.html` | Presentación de 15 minutos |
| `config.py`, `.env.example` | Configuración (copiar a `.env`) |
| `notebooks/` | Análisis exploratorio de cada archivo de origen |
| `mineria/` | Un notebook por técnica, límites geográficos (`geo/`) y figuras |
| `informes/` | Informes de ingesta por archivo, informe total e informe final |
| `requirements.txt`, `pyproject.toml`, `uv.lock` | Dependencias |

## Técnicas aplicadas

| Técnica | Notebook | Método | Evaluación |
|---|---|---|---|
| Clustering | `mineria/01_clustering.ipynb` | K-Means sobre 15 variables de 265 establecimientos | Codo, silueta, Calinski-Harabasz, Davies-Bouldin, estabilidad (ARI), contraste con Ward |
| Minería de procesos | `mineria/02_mineria_procesos.ipynb` | Registro de eventos, DFG, variantes, Inductive Miner (pm4py) | Aptitud, precisión, conformidad con el flujo esperado, validez del caso |
| Minería temporal | `mineria/03_mineria_temporal.ipynb` | STL, anomalías con z robusta, Holt-Winters | MAE, RMSE, MAPE, MASE, validación con origen móvil |
| Minería espacial | `mineria/04_mineria_espacial.ipynb` | Cociente de localización, matriz origen-destino, Moran global y LISA | *I* de Moran, z, valor p por permutaciones, sensibilidad al número de vecinos |

El detalle de resultados, conclusiones y recomendaciones está en `informes/informe_final.md`.

## Limitaciones

- Los datos no traen identificador de paciente. En la minería de procesos el caso se aproxima con una combinación de atributos y se valida; se estima que el 62 % de los vínculos son reingresos reales.
- No se usa población por territorio, por lo que el análisis espacial mide la composición de la demanda y no la incidencia por habitante.
- La fecha de atención no incluye la hora.

## Fuentes y licencias

- **Datos:** Ministerio de Salud Pública del Ecuador, base de emergencias 2021–2024. <https://almacenamiento.msp.gob.ec/index.php/s/yDCA3vZfSgZZpJk>
- **Límites geográficos:** geoBoundaries (Runfola et al., 2020). Provincias: Wikimedia Commons, CC0. Cantones: INEC y OCHA ROLAC, CC BY 3.0 IGO. Detalle en `mineria/geo/FUENTE.md`.
- **pm4py** se distribuye con licencia AGPL v3.
