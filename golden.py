"""Capa golden: construye ``golden_msp_emergencias.duckdb`` para los tableros.

La base gold contiene tablas pequeñas y ya agregadas, listas para graficar en
Streamlit, organizadas en un esquema por tema:

- ``general``:    indicadores y cubos agregados (los crea este script).
- ``clustering``: resultados de ``mineria/01_clustering.ipynb``.
- ``procesos``:   resultados de ``mineria/02_mineria_procesos.ipynb``.
- ``temporal``:   resultados de ``mineria/03_mineria_temporal.ipynb``.
- ``espacial``:   resultados de ``mineria/04_mineria_espacial.ipynb``.

Este script crea los esquemas y reconstruye solo ``general`` a partir de la
tabla limpia; no toca los resultados que escriben los notebooks.

Uso:
    uv run golden.py
"""

from __future__ import annotations

import time

import duckdb

import config

ESQUEMAS = ["general", "clustering", "procesos", "temporal", "espacial"]


def conectar_gold() -> duckdb.DuckDBPyConnection:
    """Abre la base gold con la base silver adjunta en modo lectura como ``silver``."""
    con = duckdb.connect(str(config.GOLD_DUCKDB_PATH))
    con.execute(f"ATTACH '{config.SILVER_DUCKDB_PATH}' AS silver (READ_ONLY)")
    for esquema in ESQUEMAS:
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {esquema}")
    return con


def construir_general(con: duckdb.DuckDBPyConnection) -> None:
    limpia = f"silver.main.{config.TABLA_LIMPIA}"

    # Indicadores por año para las tarjetas de resumen
    con.execute(
        f"""
        CREATE OR REPLACE TABLE general.kpis_anuales AS
        SELECT
            anio,
            count(*) AS atenciones,
            count(DISTINCT unicodigo) AS establecimientos,
            count(DISTINCT cie_categoria) AS categorias_cie,
            round(100 * avg((sexo = 'MUJER')::INT), 2) AS pct_mujeres,
            median(edad_anios) AS edad_mediana,
            round(100 * avg((edad_anios < 5)::INT), 2) AS pct_menores_5,
            round(100 * avg((edad_anios >= 65)::INT), 2) AS pct_65_mas,
            round(100 * avg((condicion_diagnostico = 'PRESUNTIVO')::INT), 2) AS pct_presuntivo,
            round(100 * avg(es_duplicado::INT), 2) AS pct_duplicados,
            round(100 * avg((provincia_dom <> provincia AND provincia_dom <> 'SIN DATO')::INT), 2)
                AS pct_otra_provincia
        FROM {limpia} GROUP BY anio ORDER BY anio
        """
    )

    # Cubo mensual: base de los gráficos con filtros de año, provincia, capítulo, sexo y edad
    con.execute(
        f"""
        CREATE OR REPLACE TABLE general.cubo_mensual AS
        SELECT
            anio, mes, make_date(anio, mes, 1) AS periodo,
            provincia, cie_capitulo::VARCHAR AS cie_capitulo,
            sexo::VARCHAR AS sexo, grupo_etario::VARCHAR AS grupo_etario,
            count(*) AS atenciones
        FROM {limpia} GROUP BY ALL
        """
    )

    # Diagnósticos por año y provincia (categoría CIE de 3 caracteres)
    con.execute(
        f"""
        CREATE OR REPLACE TABLE general.diagnosticos AS
        WITH nombres AS (
            SELECT cie_categoria, mode(diagnostico) AS diagnostico
            FROM {limpia} GROUP BY cie_categoria
        )
        SELECT d.anio, d.provincia, d.cie_capitulo::VARCHAR AS cie_capitulo,
               d.cie_categoria, n.diagnostico, count(*) AS atenciones
        FROM {limpia} d JOIN nombres n USING (cie_categoria)
        GROUP BY ALL
        """
    )

    con.execute(
        f"""
        CREATE OR REPLACE TABLE general.capitulos_cie AS
        SELECT DISTINCT cie_capitulo::VARCHAR AS cie_capitulo, cie_capitulo_nombre AS nombre
        FROM {limpia} ORDER BY cie_capitulo
        """
    )


def main() -> None:
    if not config.SILVER_DUCKDB_PATH.exists():
        raise SystemExit(f"No existe {config.SILVER_DUCKDB_PATH}: ejecuta primero ingest.py y clean_and_rich.py")
    inicio = time.perf_counter()
    con = conectar_gold()
    try:
        construir_general(con)
        print(f"Base gold lista en {time.perf_counter() - inicio:.1f} s -> {config.GOLD_DUCKDB_PATH}\n")
        con.sql(
            """
            SELECT schema_name AS esquema, table_name AS tabla, estimated_size AS filas, column_count AS columnas
            FROM duckdb_tables() WHERE database_name = current_database()
            ORDER BY 1, 2
            """
        ).show()
    finally:
        con.close()


if __name__ == "__main__":
    main()
