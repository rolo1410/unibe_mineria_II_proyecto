"""Capa silver: limpieza y enriquecimiento de las emergencias del MSP.

Lee la tabla cruda de la base bronze (cargada por ``ingest.py``) y crea en
``silver_msp_emergencias.duckdb`` la tabla limpia (``TABLA_LIMPIA`` en ``.env``)
con las 11 limpiezas del informe de ingesta. La base bronze no se modifica.

 1. Duplicados exactos: se conservan y se marcan con ``es_duplicado``.
 2. Edad en una sola unidad: ``edad_anios`` y ``grupo_etario``.
 3. Edades fuera de rango: se marcan con ``edad_fuera_de_rango``; las de más de
    ``EDAD_MAXIMA_ANIOS`` años quedan nulas y el resto se convierte a años.
 4. Nulos: las categorías sin dato pasan a ``SIN DATO``; ``edad`` queda nula.
 5. CIE-10: ``cie_categoria`` (3 caracteres), ``cie_capitulo`` y su nombre.
 6. Diagnóstico: en mayúsculas, sin punto final ni espacios raros.
 7. Espacios dobles en los textos.
 8. Tildes en ``establecimiento`` (se conserva la Ñ) y ``Nº`` -> ``N.``.
 9. Etiquetas: ``AÑO/S`` -> ``ANIOS``, ``ECUATORIANO/A`` -> ``ECUATORIANA``...
10. Columnas de fecha: ``mes``, ``trimestre`` y ``dia_semana`` (1 = lunes).
11. Tipos compactos: enteros pequeños y categorías como ENUM.

Uso:
    uv run clean_and_rich.py
"""

from __future__ import annotations

import time

import duckdb

import config

SIN_DATO = "SIN DATO"

# Columnas originales: dos filas son duplicadas si coinciden en todas.
COLUMNAS_ORIGINALES = [
    "unicodigo", "establecimiento", "zona", "distrito", "provincia", "canton", "parroquia",
    "fecha_de_atencion", "sexo", "edad", "condicion_edad", "nacionalidad", "provincia_dom",
    "cie", "diagnostico", "condicion_diagnostico",
]  # fmt: skip

UNIDADES_EDAD = {"AÑO/S": "ANIOS", "MES/ES": "MESES", "DIA/S": "DIAS", "HORA/S": "HORAS"}
NACIONALIDADES = {"ECUATORIANO/A": "ECUATORIANA", "EXTRANJERO": "EXTRANJERA"}

# (límite superior exclusivo en años, etiqueta)
GRUPOS_ETARIOS = [
    (1, "MENOR DE 1"), (5, "1 A 4"), (10, "5 A 9"), (15, "10 A 14"), (20, "15 A 19"),
    (40, "20 A 39"), (65, "40 A 64"), (None, "65 Y MAS"),
]  # fmt: skip

# Capítulos de la CIE-10 según el rango de la categoría de 3 caracteres.
CAPITULOS_CIE = [
    ("A00", "B99", "I", "Ciertas enfermedades infecciosas y parasitarias"),
    ("C00", "D48", "II", "Tumores (neoplasias)"),
    ("D50", "D89", "III", "Enfermedades de la sangre y de los órganos hematopoyéticos"),
    ("E00", "E90", "IV", "Enfermedades endocrinas, nutricionales y metabólicas"),
    ("F00", "F99", "V", "Trastornos mentales y del comportamiento"),
    ("G00", "G99", "VI", "Enfermedades del sistema nervioso"),
    ("H00", "H59", "VII", "Enfermedades del ojo y sus anexos"),
    ("H60", "H95", "VIII", "Enfermedades del oído y de la apófisis mastoides"),
    ("I00", "I99", "IX", "Enfermedades del sistema circulatorio"),
    ("J00", "J99", "X", "Enfermedades del sistema respiratorio"),
    ("K00", "K93", "XI", "Enfermedades del sistema digestivo"),
    ("L00", "L99", "XII", "Enfermedades de la piel y del tejido subcutáneo"),
    ("M00", "M99", "XIII", "Enfermedades del sistema osteomuscular y del tejido conjuntivo"),
    ("N00", "N99", "XIV", "Enfermedades del sistema genitourinario"),
    ("O00", "O99", "XV", "Embarazo, parto y puerperio"),
    ("P00", "P96", "XVI", "Ciertas afecciones originadas en el período perinatal"),
    ("Q00", "Q99", "XVII", "Malformaciones congénitas y anomalías cromosómicas"),
    ("R00", "R99", "XVIII", "Síntomas, signos y hallazgos anormales no clasificados en otra parte"),
    ("S00", "T98", "XIX", "Traumatismos, envenenamientos y otras consecuencias de causas externas"),
    ("V01", "Y98", "XX", "Causas externas de morbilidad y de mortalidad"),
    ("Z00", "Z99", "XXI", "Factores que influyen en el estado de salud y contacto con los servicios"),
    ("U00", "U99", "XXII", "Códigos para propósitos especiales"),
]  # fmt: skip


def sql_str(valor: str) -> str:
    return "'" + valor.replace("'", "''") + "'"


def limpiar_texto(columna: str) -> str:
    """Quita guiones invisibles, espacios duros, espacios repetidos y de los bordes."""
    sin_invisibles = f"replace(replace({columna}, chr(173), ''), chr(160), ' ')"
    return f"trim(regexp_replace({sin_invisibles}, '\\s+', ' ', 'g'))"


def mapear(columna: str, equivalencias: dict[str, str]) -> str:
    """CASE que reemplaza etiquetas, deja ``SIN DATO`` en los nulos y conserva el resto."""
    sin_nulos = f"coalesce({columna}, {sql_str(SIN_DATO)})"
    if not equivalencias:
        return sin_nulos
    casos = " ".join(f"WHEN {sql_str(k)} THEN {sql_str(v)}" for k, v in equivalencias.items())
    return f"CASE {columna} {casos} ELSE {sin_nulos} END"


def como_enum(con: duckdb.DuckDBPyConnection, expresion: str, origen: str) -> str:
    """Convierte la expresión a ENUM con los valores presentes en los datos."""
    valores = con.execute(f"SELECT DISTINCT {expresion} AS v FROM {origen} ORDER BY v").fetchall()
    lista = ", ".join(sql_str(v[0]) for v in valores if v[0] is not None)
    return f"({expresion})::ENUM({lista})"


def construir_sql(con: duckdb.DuckDBPyConnection, origen: str, destino: str) -> str:
    maximo = config.EDAD_MAXIMA_ANIOS

    # 3. Edad fuera de rango para su unidad
    fuera_de_rango = f"""coalesce(
            (condicion_edad = 'AÑO/S' AND edad > {maximo}) OR (condicion_edad = 'MES/ES' AND edad >= 12)
            OR (condicion_edad = 'DIA/S' AND edad >= 31) OR (condicion_edad = 'HORA/S' AND edad >= 24),
            false)"""
    edad_valida = f"CASE WHEN condicion_edad = 'AÑO/S' AND edad > {maximo} THEN NULL ELSE edad END"
    # 2. Edad en años
    edad_anios = f"""CASE condicion_edad
            WHEN 'AÑO/S' THEN ({edad_valida})::DOUBLE
            WHEN 'MES/ES' THEN edad / 12.0
            WHEN 'DIA/S' THEN edad / 365.25
            WHEN 'HORA/S' THEN edad / 8766.0
        END"""
    casos_grupo = " ".join(
        f"WHEN edad_anios < {limite} THEN {sql_str(etiqueta)}" if limite else f"ELSE {sql_str(etiqueta)}"
        for limite, etiqueta in GRUPOS_ETARIOS
    )
    etiquetas_grupo = ", ".join(sql_str(e) for _, e in GRUPOS_ETARIOS) + f", {sql_str(SIN_DATO)}"
    grupo_etario = (
        f"(CASE WHEN edad_anios IS NULL THEN {sql_str(SIN_DATO)} {casos_grupo} END)"
        f"::ENUM({etiquetas_grupo})"
    )

    # 6. Diagnóstico
    diagnostico = limpiar_texto("upper(diagnostico)")
    diagnostico = (
        f"CASE WHEN {diagnostico} LIKE '%ETC.' THEN {diagnostico} ELSE rtrim({diagnostico}, '.') END"
    )
    # 7 y 8. Establecimiento
    establecimiento = (
        f"replace(translate({limpiar_texto('establecimiento')}, 'ÁÉÍÓÚÜ', 'AEIOUU'), 'Nº', 'N.')"
    )
    # 4, 9 y 11. Categorías
    sexo = como_enum(con, "sexo", origen)
    zona = como_enum(con, "zona", origen)
    condicion_edad = como_enum(con, mapear("condicion_edad", UNIDADES_EDAD), origen)
    nacionalidad = como_enum(con, mapear("nacionalidad", NACIONALIDADES), origen)
    condicion_diagnostico = como_enum(con, mapear("condicion_diagnostico", {}), origen)
    # 5. Capítulos CIE-10
    capitulos = ", ".join(
        f"({sql_str(a)}, {sql_str(b)}, {sql_str(c)}, {sql_str(d)})" for a, b, c, d in CAPITULOS_CIE
    )
    numeros = ", ".join(sql_str(c[2]) for c in CAPITULOS_CIE)
    particion = ", ".join(COLUMNAS_ORIGINALES)

    return f"""
    CREATE OR REPLACE TABLE {destino} AS
    WITH capitulos(desde, hasta, capitulo, nombre) AS (VALUES {capitulos}),
    categorias AS (
        SELECT c.categoria, k.capitulo, k.nombre
        FROM (SELECT DISTINCT left(cie, 3) AS categoria FROM {origen}) c
        LEFT JOIN capitulos k ON c.categoria BETWEEN k.desde AND k.hasta
    ),
    base AS (
        SELECT
            *,
            {edad_anios} AS edad_anios,
            -- 1. Las copias de una fila (no la primera) quedan marcadas
            row_number() OVER (PARTITION BY {particion}) > 1 AS es_duplicado
        FROM {origen}
    )
    SELECT
        unicodigo::INTEGER AS unicodigo,
        {establecimiento} AS establecimiento,
        {zona} AS zona,
        distrito,
        {limpiar_texto('provincia')} AS provincia,
        {limpiar_texto('canton')} AS canton,
        {limpiar_texto('parroquia')} AS parroquia,
        fecha_de_atencion,
        anio::SMALLINT AS anio,
        month(fecha_de_atencion)::TINYINT AS mes,
        quarter(fecha_de_atencion)::TINYINT AS trimestre,
        isodow(fecha_de_atencion)::TINYINT AS dia_semana,
        {sexo} AS sexo,
        ({edad_valida})::SMALLINT AS edad,
        {condicion_edad} AS condicion_edad,
        round(edad_anios, 4) AS edad_anios,
        {grupo_etario} AS grupo_etario,
        {fuera_de_rango} AS edad_fuera_de_rango,
        {nacionalidad} AS nacionalidad,
        coalesce({limpiar_texto('provincia_dom')}, {sql_str(SIN_DATO)}) AS provincia_dom,
        cie,
        left(cie, 3) AS cie_categoria,
        k.capitulo::ENUM({numeros}) AS cie_capitulo,
        k.nombre AS cie_capitulo_nombre,
        {diagnostico} AS diagnostico,
        {condicion_diagnostico} AS condicion_diagnostico,
        es_duplicado,
        archivo_origen
    FROM base
    LEFT JOIN categorias k ON left(base.cie, 3) = k.categoria
    """


def resumen(con: duckdb.DuckDBPyConnection, origen: str, destino: str) -> None:
    """Muestra el efecto de cada limpieza comparando la tabla original y la limpia."""
    antes, despues = (
        con.execute(f"SELECT count(*) FROM {t}").fetchall()[0][0] for t in (origen, destino)
    )
    print(f"\nFilas: {antes:,} en '{origen}' -> {despues:,} en '{destino}'")
    if antes != despues:
        raise SystemExit("ERROR: la limpieza cambió el número de filas")

    print("\nEfecto de las limpiezas (filas):")
    con.sql(
        f"""
        WITH l AS (SELECT * FROM {destino}), o AS (SELECT * FROM {origen})
        SELECT * FROM (VALUES
            ('01 duplicados marcados', (SELECT count(*) FROM l WHERE es_duplicado)),
            ('02 con edad_anios', (SELECT count(edad_anios) FROM l)),
            ('03 edad fuera de rango (marcadas)', (SELECT count(*) FROM l WHERE edad_fuera_de_rango)),
            ('03 edad anulada por superar el máximo',
                (SELECT count(*) FROM l WHERE edad IS NULL) - (SELECT count(*) FROM o WHERE edad IS NULL)),
            ('04 provincia_dom -> SIN DATO', (SELECT count(*) FROM l WHERE provincia_dom = '{SIN_DATO}')),
            ('04 condicion_diagnostico -> SIN DATO',
                (SELECT count(*) FROM l WHERE condicion_diagnostico = '{SIN_DATO}')),
            ('04 nacionalidad -> SIN DATO', (SELECT count(*) FROM l WHERE nacionalidad = '{SIN_DATO}')),
            ('04 condicion_edad -> SIN DATO', (SELECT count(*) FROM l WHERE condicion_edad = '{SIN_DATO}')),
            ('05 sin capítulo CIE asignado', (SELECT count(*) FROM l WHERE cie_capitulo IS NULL)),
            ('06 diagnósticos corregidos', (SELECT count(*) FROM o WHERE diagnostico <> upper(diagnostico)
                OR diagnostico LIKE '%.' OR diagnostico LIKE '%' || chr(160) || '%')),
            ('07 textos con espacios dobles', (SELECT count(*) FROM o WHERE establecimiento LIKE '%  %'
                OR parroquia LIKE '%  %')),
            ('08 establecimientos con tilde o Nº', (SELECT count(*) FROM o
                WHERE regexp_matches(establecimiento, '[ÁÉÍÓÚÜº]')))
        ) AS t(limpieza, filas)
        """
    ).show()

    print("Nulos que quedan por columna (solo columnas con nulos):")
    columnas = [fila[0] for fila in con.execute(f"DESCRIBE {destino}").fetchall()]
    nulos = con.execute(
        "SELECT " + ", ".join(f"count(*) - count({c})" for c in columnas) + f" FROM {destino}"
    ).fetchall()[0]
    for columna, cantidad in zip(columnas, nulos):
        if cantidad:
            print(f"  {columna}: {cantidad:,}")

    print("\nEsquema final:")
    con.sql(f"SELECT column_name, column_type FROM (DESCRIBE {destino})").show(max_rows=50)


def main() -> None:
    origen, destino = f"bronze.main.{config.TABLA_RAW}", config.TABLA_LIMPIA
    if not config.BRONZE_DUCKDB_PATH.exists():
        raise SystemExit(f"No existe {config.BRONZE_DUCKDB_PATH}: ejecuta primero 'uv run ingest.py'")

    with duckdb.connect(str(config.SILVER_DUCKDB_PATH)) as con:
        con.execute(f"ATTACH '{config.BRONZE_DUCKDB_PATH}' AS bronze (READ_ONLY)")
        inicio = time.perf_counter()
        print(f"Limpiando {config.BRONZE_DUCKDB_PATH.name}:{config.TABLA_RAW} -> "
              f"{config.SILVER_DUCKDB_PATH.name}:{destino} ...")
        con.execute(construir_sql(con, origen, destino))
        print(f"Listo en {time.perf_counter() - inicio:.1f} s")
        resumen(con, origen, destino)


if __name__ == "__main__":
    main()
