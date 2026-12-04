"""Configuración compartida: lee los parámetros del archivo ``.env``."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _ruta(variable: str, por_defecto: str) -> Path:
    ruta = Path(os.getenv(variable, por_defecto)).expanduser()
    return ruta if ruta.is_absolute() else BASE_DIR / ruta


DATA_DIR = _ruta("DATA_DIR", "data")

# Capa bronze
BRONZE_DUCKDB_PATH = _ruta("BRONZE_DUCKDB_PATH", "bronze_msp_emergencias.duckdb")
TABLA_RAW = os.getenv("TABLA_RAW", "emergencias_raw")
PIPELINE_NAME = os.getenv("PIPELINE_NAME", "msp_emergencias")

# Capa silver
SILVER_DUCKDB_PATH = _ruta("SILVER_DUCKDB_PATH", "silver_msp_emergencias.duckdb")
TABLA_LIMPIA = os.getenv("TABLA_LIMPIA", "emergencias_cleaned")
EDAD_MAXIMA_ANIOS = int(os.getenv("EDAD_MAXIMA_ANIOS", "110"))

# Capa golden
GOLD_DUCKDB_PATH = _ruta("GOLD_DUCKDB_PATH", "golden_msp_emergencias.duckdb")

# Formato de los CSV
CSV_DELIMITADOR = os.getenv("CSV_DELIMITADOR", ";")
CSV_NULOS = [""] + [v.strip() for v in os.getenv("CSV_NULOS", "NA").split(",") if v.strip()]
FILAS_POR_LOTE = int(os.getenv("FILAS_POR_LOTE", "500000"))

# PostgreSQL
PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = int(os.getenv("PG_PORT", "5432"))
PG_DATABASE = os.getenv("PG_DATABASE", "msp_emergencias")
PG_USER = os.getenv("PG_USER", "postgres")
PG_PASSWORD = os.getenv("PG_PASSWORD", "postgres")
FUENTE_TABLERO = os.getenv("FUENTE_TABLERO", "postgres").lower()


def pg_dsn(base: str | None = None) -> str:
    """Cadena de conexión de libpq (sirve para psycopg y para la extensión postgres de DuckDB)."""
    return (f"host={PG_HOST} port={PG_PORT} dbname={base or PG_DATABASE} "
            f"user={PG_USER} password={PG_PASSWORD}")
