"""Capa bronze: ingesta incremental de los CSV de emergencias del MSP con dlt.

Lee todos los CSV de la carpeta de datos y los consolida, tal como llegan, en
una sola tabla de ``bronze_msp_emergencias.duckdb``.
Los parámetros (carpeta, base de datos, tabla, formato del CSV) están en ``.env``.

dlt (data load tool) guarda en su estado qué archivos ya se cargaron (nombre,
tamaño y fecha de modificación), así que al volver a ejecutar:

- los archivos ya cargados y sin cambios se omiten;
- los archivos nuevos se agregan;
- los archivos modificados se vuelven a cargar (antes se borran sus filas).

Uso:
    uv run ingest.py                 # carga solo lo nuevo o modificado
    uv run ingest.py --full-refresh  # borra la tabla y vuelve a cargar todo
"""

from __future__ import annotations

import argparse
import re
import time
import unicodedata
from collections.abc import Iterator
from pathlib import Path

import dlt
import duckdb
import pyarrow as pa

import config

ESQUEMA = "main"

# Tipos fijos para que todos los años produzcan el mismo esquema.
# Las columnas que no están aquí se leen como texto.
TIPOS = {"UNICODIGO": "BIGINT", "FECHA_DE_ATENCION": "DATE", "EDAD": "BIGINT"}


def normalizar(nombre: str) -> str:
    """CONDICIÓN_EDAD -> condicion_edad (minúsculas, sin tildes ni símbolos)."""
    sin_tildes = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"[^0-9a-zA-Z]+", "_", sin_tildes).strip("_").lower()


def sql_str(valor: str) -> str:
    return "'" + valor.replace("'", "''") + "'"


def huella(archivo: Path) -> dict[str, int]:
    """Identifica una versión del archivo: cambia si el archivo se reemplaza."""
    info = archivo.stat()
    return {"tamano": info.st_size, "modificado": int(info.st_mtime)}


def leer_csv(archivo: Path) -> Iterator[pa.Table]:
    """Lee un CSV con DuckDB y lo entrega por lotes en formato Arrow."""
    ruta, delim = sql_str(str(archivo)), sql_str(config.CSV_DELIMITADOR)
    con = duckdb.connect()
    try:
        encabezado = con.execute(
            f"DESCRIBE SELECT * FROM read_csv({ruta}, delim={delim}, header=true, all_varchar=true)"
        ).fetchall()
        columnas = [fila[0] for fila in encabezado]
        tipos = {c: TIPOS.get(c, "VARCHAR") for c in columnas}
        seleccion = ", ".join(f'"{c}" AS {normalizar(c)}' for c in columnas)
        lector = con.sql(
            f"""
            SELECT {seleccion},
                   year("FECHA_DE_ATENCION")::INTEGER AS anio,
                   {sql_str(archivo.name)} AS archivo_origen
            FROM read_csv({ruta}, delim={delim}, header=true,
                          nullstr={config.CSV_NULOS}, types={tipos})
            """
        ).to_arrow_reader(config.FILAS_POR_LOTE)
        for lote in lector:
            yield pa.Table.from_batches([lote])
    finally:
        con.close()


@dlt.resource(name=config.TABLA_RAW, write_disposition="append")
def emergencias(archivos: list[Path]) -> Iterator[pa.Table]:
    """Entrega las filas de los archivos pendientes y los anota en el estado de dlt."""
    cargados = dlt.current.resource_state().setdefault("archivos", {})
    for archivo in archivos:
        print(f"  - {archivo.name} ({archivo.stat().st_size / 1e6:,.0f} MB)", flush=True)
        yield from leer_csv(archivo)
        cargados[archivo.name] = huella(archivo)


def archivos_cargados(pipeline: dlt.Pipeline) -> dict[str, dict[str, int]]:
    """Archivos que dlt ya registró como cargados en ejecuciones anteriores."""
    for fuente in pipeline.state.get("sources", {}).values():
        recurso = fuente.get("resources", {}).get(config.TABLA_RAW)
        if recurso:
            return dict(recurso.get("archivos", {}))
    return {}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--full-refresh", action="store_true", help="borra la tabla y procesa todo de nuevo"
    )
    args = parser.parse_args()
    tabla = config.TABLA_RAW

    csvs = sorted(config.DATA_DIR.glob("*.csv"))
    if not csvs:
        raise SystemExit(f"No se encontraron archivos CSV en {config.DATA_DIR}")

    pipeline = dlt.pipeline(
        pipeline_name=config.PIPELINE_NAME,
        destination=dlt.destinations.duckdb(str(config.BRONZE_DUCKDB_PATH)),
        dataset_name=ESQUEMA,
        pipelines_dir=str(config.BASE_DIR / ".dlt" / "pipelines"),
    )
    pipeline.sync_destination()

    cargados = {} if args.full_refresh else archivos_cargados(pipeline)
    nuevos = [a for a in csvs if a.name not in cargados]
    modificados = [a for a in csvs if a.name in cargados and cargados[a.name] != huella(a)]
    pendientes = nuevos + modificados

    for archivo in csvs:
        if archivo not in pendientes:
            print(f"Sin cambios, se omite: {archivo.name}")

    if not pendientes:
        print("\nNo hay archivos nuevos ni modificados: no se procesó nada.")
    else:
        inicio = time.perf_counter()
        if modificados:
            with pipeline.sql_client() as cliente:
                for archivo in modificados:
                    print(f"Modificado, se vuelve a cargar: {archivo.name}")
                    cliente.execute_sql(
                        f"DELETE FROM {tabla} WHERE archivo_origen = %s", archivo.name
                    )
        print(f"Cargando {len(pendientes)} archivo(s) en '{tabla}':")
        info = pipeline.run(
            emergencias(pendientes), refresh="drop_sources" if args.full_refresh else None
        )
        info.raise_on_failed_jobs()
        print(f"Listo en {time.perf_counter() - inicio:.1f} s -> {config.BRONZE_DUCKDB_PATH}")

    with duckdb.connect(str(config.BRONZE_DUCKDB_PATH), read_only=True) as con:
        print(f"\nContenido de '{tabla}':")
        con.sql(
            f"""
            SELECT archivo_origen, anio, count(*) AS filas,
                   min(fecha_de_atencion) AS desde, max(fecha_de_atencion) AS hasta
            FROM {tabla} GROUP BY ALL ORDER BY ALL
            """
        ).show()


if __name__ == "__main__":
    main()
