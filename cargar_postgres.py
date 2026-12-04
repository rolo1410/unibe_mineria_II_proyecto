"""Creación y carga de PostgreSQL a partir de las bases DuckDB.

PostgreSQL es el almacén de consulta del proyecto. Este script:

1. Genera ``postgres/01_crear_tablas.sql`` (esquemas y tablas) a partir de la
   estructura real de las bases silver y golden.
2. Crea la base de datos si no existe y ejecuta ese script.
3. Carga los datos con la extensión ``postgres`` de DuckDB.
4. Ejecuta ``postgres/02_indices.sql`` y verifica el número de filas.

Esquemas en PostgreSQL:
    silver      -> emergencias_cleaned (18,3 millones de atenciones limpias)
    general, clustering, procesos, temporal, espacial -> tablas del tablero

Uso:
    uv run cargar_postgres.py                # crea y carga todo
    uv run cargar_postgres.py --solo-golden  # solo las tablas del tablero (rápido)
    uv run cargar_postgres.py --solo-ddl     # solo genera postgres/01_crear_tablas.sql

La conexión se configura en ``.env`` (variables PG_*).
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import duckdb
import psycopg

import config

DIR_SQL = config.BASE_DIR / "postgres"
ARCHIVO_DDL = DIR_SQL / "01_crear_tablas.sql"
ARCHIVO_INDICES = DIR_SQL / "02_indices.sql"

# Tipos de DuckDB que no existen igual en PostgreSQL (los ENUM se guardan como texto)
TIPOS = {"DOUBLE": "DOUBLE PRECISION", "FLOAT": "REAL", "TINYINT": "SMALLINT", "VARCHAR": "TEXT",
         "HUGEINT": "NUMERIC", "UBIGINT": "NUMERIC", "TIMESTAMP_NS": "TIMESTAMP"}


def tipo_postgres(tipo: str) -> str:
    return "TEXT" if tipo.startswith("ENUM") else TIPOS.get(tipo, tipo)


def conectar_duckdb() -> duckdb.DuckDBPyConnection:
    """DuckDB en memoria con las bases silver y golden adjuntas en modo lectura."""
    con = duckdb.connect()
    con.execute(f"ATTACH '{config.SILVER_DUCKDB_PATH}' AS silver (READ_ONLY)")
    con.execute(f"ATTACH '{config.GOLD_DUCKDB_PATH}' AS golden (READ_ONLY)")
    return con


def listar_tablas(con: duckdb.DuckDBPyConnection, solo_golden: bool) -> list[dict]:
    """Tablas a llevar a PostgreSQL: (base y esquema de origen, esquema de destino, columnas)."""
    tablas = []
    if not solo_golden:
        tablas.append(("silver", "main", config.TABLA_LIMPIA, "silver"))
    for esquema, tabla in con.execute(
        "SELECT schema_name, table_name FROM duckdb_tables() WHERE database_name = 'golden' ORDER BY 1, 2"
    ).fetchall():
        tablas.append(("golden", esquema, tabla, esquema))
    resultado = []
    for base, esquema, tabla, destino in tablas:
        columnas = con.execute(
            "SELECT column_name, data_type FROM duckdb_columns() "
            "WHERE database_name = ? AND schema_name = ? AND table_name = ? ORDER BY column_index",
            [base, esquema, tabla],
        ).fetchall()
        resultado.append({"origen": f"{base}.{esquema}.{tabla}", "esquema": destino, "tabla": tabla,
                          "columnas": columnas})
    return resultado


def generar_ddl(tablas: list[dict]) -> str:
    lineas = [
        "-- Esquemas y tablas del proyecto en PostgreSQL.",
        "-- Archivo generado por cargar_postgres.py a partir de las bases DuckDB; no editar a mano.",
        "",
    ]
    for esquema in sorted({t["esquema"] for t in tablas}):
        lineas.append(f"CREATE SCHEMA IF NOT EXISTS {esquema};")
    for t in tablas:
        columnas = ",\n".join(f"    {nombre:<34}{tipo_postgres(tipo)}" for nombre, tipo in t["columnas"])
        lineas += ["", f"DROP TABLE IF EXISTS {t['esquema']}.{t['tabla']} CASCADE;",
                   f"CREATE TABLE {t['esquema']}.{t['tabla']} (\n{columnas}\n);"]
    return "\n".join(lineas) + "\n"


def crear_base_si_falta() -> None:
    with psycopg.connect(config.pg_dsn("postgres"), autocommit=True) as pg:
        existe = pg.execute("SELECT 1 FROM pg_database WHERE datname = %s", [config.PG_DATABASE]).fetchone()
        if not existe:
            pg.execute(f'CREATE DATABASE "{config.PG_DATABASE}"')
            print(f"Base de datos '{config.PG_DATABASE}' creada")


def cargar(con: duckdb.DuckDBPyConnection, tablas: list[dict]) -> None:
    con.execute("INSTALL postgres")
    con.execute("LOAD postgres")
    con.execute(f"ATTACH '{config.pg_dsn()}' AS pg (TYPE postgres)")
    for t in tablas:
        inicio = time.perf_counter()
        seleccion = ", ".join(f"{n}::VARCHAR AS {n}" if tipo.startswith("ENUM") else n for n, tipo in t["columnas"])
        con.execute(f"INSERT INTO pg.{t['esquema']}.{t['tabla']} SELECT {seleccion} FROM {t['origen']}")
        filas = con.execute(f"SELECT count(*) FROM {t['origen']}").fetchall()[0][0]
        print(f"  {t['esquema']}.{t['tabla']:<28}{filas:>12,} filas  ({time.perf_counter() - inicio:.1f} s)")


def verificar(con: duckdb.DuckDBPyConnection, tablas: list[dict]) -> None:
    diferencias = 0
    with psycopg.connect(config.pg_dsn()) as pg:
        for t in tablas:
            en_duckdb = con.execute(f"SELECT count(*) FROM {t['origen']}").fetchall()[0][0]
            en_pg = pg.execute(f"SELECT count(*) FROM {t['esquema']}.{t['tabla']}").fetchone()[0]
            if en_duckdb != en_pg:
                diferencias += 1
                print(f"  DIFERENCIA en {t['esquema']}.{t['tabla']}: DuckDB {en_duckdb:,} / PostgreSQL {en_pg:,}")
    if diferencias:
        raise SystemExit(f"ERROR: {diferencias} tabla(s) con distinto número de filas")
    print(f"Verificación correcta: {len(tablas)} tablas con el mismo número de filas en DuckDB y PostgreSQL")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--solo-golden", action="store_true", help="no carga la tabla silver de 18 millones de filas")
    parser.add_argument("--solo-ddl", action="store_true", help="solo genera el script SQL, sin conectarse a PostgreSQL")
    args = parser.parse_args()

    for ruta in (config.SILVER_DUCKDB_PATH, config.GOLD_DUCKDB_PATH):
        if not ruta.exists():
            raise SystemExit(f"No existe {ruta}: ejecuta antes ingest.py, clean_and_rich.py, golden.py y los notebooks")

    con = conectar_duckdb()
    # El script SQL siempre describe todas las tablas, aunque luego se cargue solo una parte
    DIR_SQL.mkdir(exist_ok=True)
    ARCHIVO_DDL.write_text(generar_ddl(listar_tablas(con, solo_golden=False)), encoding="utf-8")
    print(f"Script de creación generado: {ARCHIVO_DDL.relative_to(config.BASE_DIR)}")
    if args.solo_ddl:
        return

    tablas = listar_tablas(con, args.solo_golden)
    inicio = time.perf_counter()
    crear_base_si_falta()
    with psycopg.connect(config.pg_dsn(), autocommit=True) as pg:
        pg.execute(generar_ddl(tablas))
    print(f"Tablas creadas en PostgreSQL ({config.PG_HOST}:{config.PG_PORT}/{config.PG_DATABASE}). Cargando datos:")
    cargar(con, tablas)
    con.execute("DETACH pg")

    with psycopg.connect(config.pg_dsn(), autocommit=True) as pg:
        for sentencia in ARCHIVO_INDICES.read_text(encoding="utf-8").split(";"):
            sql = "\n".join(l for l in sentencia.splitlines() if not l.strip().startswith("--")).strip()
            # Los índices de la tabla silver solo se crean si esa tabla se cargó
            if sql and not (args.solo_golden and "silver." in sql):
                pg.execute(sql)
        pg.execute("ANALYZE")
    print("Índices creados")
    verificar(con, tablas)
    print(f"PostgreSQL listo en {time.perf_counter() - inicio:.1f} s")


if __name__ == "__main__":
    main()
