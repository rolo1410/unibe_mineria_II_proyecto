"""Funciones compartidas por los notebooks de minería."""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402

TABLA = config.TABLA_LIMPIA
GEO_DIR = Path(__file__).resolve().parent / "geo"


def silver() -> duckdb.DuckDBPyConnection:
    """Conexión de solo lectura a la base silver (tabla limpia)."""
    return duckdb.connect(str(config.SILVER_DUCKDB_PATH), read_only=True)


def nombre_columna(nombre: str) -> str:
    """Nombre en minúsculas, sin tildes ni espacios: válido tal cual en DuckDB y PostgreSQL."""
    sin_tildes = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode()
    return re.sub(r"[^0-9a-zA-Z]+", "_", sin_tildes).strip("_").lower()


def guardar_gold(df: pd.DataFrame, tabla: str) -> None:
    """Guarda un DataFrame en la base gold como ``esquema.tabla`` (reemplaza si existe)."""
    esquema = tabla.split(".")[0]
    df = df.rename(columns=nombre_columna)
    with duckdb.connect(str(config.GOLD_DUCKDB_PATH)) as con:
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {esquema}")
        con.register("df_tmp", df)
        con.execute(f"CREATE OR REPLACE TABLE {tabla} AS SELECT * FROM df_tmp")
    print(f"gold <- {tabla}: {len(df):,} filas")
