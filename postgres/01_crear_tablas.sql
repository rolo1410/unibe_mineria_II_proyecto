-- Esquemas y tablas del proyecto en PostgreSQL.
-- Archivo generado por cargar_postgres.py a partir de las bases DuckDB; no editar a mano.

CREATE SCHEMA IF NOT EXISTS clustering;
CREATE SCHEMA IF NOT EXISTS espacial;
CREATE SCHEMA IF NOT EXISTS general;
CREATE SCHEMA IF NOT EXISTS procesos;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS temporal;

DROP TABLE IF EXISTS silver.emergencias_cleaned CASCADE;
CREATE TABLE silver.emergencias_cleaned (
    unicodigo                         INTEGER,
    establecimiento                   TEXT,
    zona                              TEXT,
    distrito                          TEXT,
    provincia                         TEXT,
    canton                            TEXT,
    parroquia                         TEXT,
    fecha_de_atencion                 DATE,
    anio                              SMALLINT,
    mes                               SMALLINT,
    trimestre                         SMALLINT,
    dia_semana                        SMALLINT,
    sexo                              TEXT,
    edad                              SMALLINT,
    condicion_edad                    TEXT,
    edad_anios                        DOUBLE PRECISION,
    grupo_etario                      TEXT,
    edad_fuera_de_rango               BOOLEAN,
    nacionalidad                      TEXT,
    provincia_dom                     TEXT,
    cie                               TEXT,
    cie_categoria                     TEXT,
    cie_capitulo                      TEXT,
    cie_capitulo_nombre               TEXT,
    diagnostico                       TEXT,
    condicion_diagnostico             TEXT,
    es_duplicado                      BOOLEAN,
    archivo_origen                    TEXT
);

DROP TABLE IF EXISTS clustering.establecimientos CASCADE;
CREATE TABLE clustering.establecimientos (
    unicodigo                         INTEGER,
    establecimiento                   TEXT,
    provincia                         TEXT,
    canton                            TEXT,
    zona                              TEXT,
    cluster                           BIGINT,
    nombre_cluster                    TEXT,
    atenciones                        BIGINT,
    atenciones_anuales                DOUBLE PRECISION,
    log_atenciones                    DOUBLE PRECISION,
    edad_mediana                      DOUBLE PRECISION,
    pct_menores_5                     DOUBLE PRECISION,
    pct_65_mas                        DOUBLE PRECISION,
    pct_mujeres                       DOUBLE PRECISION,
    pct_respiratorio                  DOUBLE PRECISION,
    pct_embarazo                      DOUBLE PRECISION,
    pct_traumatismos                  DOUBLE PRECISION,
    pct_infecciosas                   DOUBLE PRECISION,
    pct_sintomas                      DOUBLE PRECISION,
    pct_cronicas                      DOUBLE PRECISION,
    pct_presuntivo                    DOUBLE PRECISION,
    pct_otra_provincia                DOUBLE PRECISION,
    pct_fin_de_semana                 DOUBLE PRECISION,
    diversidad_dx                     DOUBLE PRECISION,
    silueta                           DOUBLE PRECISION,
    pc1                               DOUBLE PRECISION,
    pc2                               DOUBLE PRECISION
);

DROP TABLE IF EXISTS clustering.metricas_k CASCADE;
CREATE TABLE clustering.metricas_k (
    k                                 BIGINT,
    inercia                           DOUBLE PRECISION,
    silueta                           DOUBLE PRECISION,
    calinski_harabasz                 DOUBLE PRECISION,
    davies_bouldin                    DOUBLE PRECISION,
    estabilidad_ari                   DOUBLE PRECISION,
    grupo_mas_grande_pct              DOUBLE PRECISION,
    grupo_mas_pequeno                 BIGINT,
    caida_inercia_pct                 DOUBLE PRECISION
);

DROP TABLE IF EXISTS clustering.perfiles CASCADE;
CREATE TABLE clustering.perfiles (
    cluster                           BIGINT,
    nombre_cluster                    TEXT,
    variable                          TEXT,
    media                             DOUBLE PRECISION,
    z                                 DOUBLE PRECISION
);

DROP TABLE IF EXISTS clustering.resumen CASCADE;
CREATE TABLE clustering.resumen (
    cluster                           BIGINT,
    nombre_cluster                    TEXT,
    establecimientos                  BIGINT,
    atenciones                        BIGINT,
    atenciones_anuales_media          DOUBLE PRECISION,
    pct_establecimientos              DOUBLE PRECISION,
    pct_atenciones                    DOUBLE PRECISION,
    ejemplos                          TEXT
);

DROP TABLE IF EXISTS espacial.cantones CASCADE;
CREATE TABLE espacial.cantones (
    shapeid                           TEXT,
    provincia                         TEXT,
    canton                            TEXT,
    atenciones                        BIGINT,
    pct_respiratorias                 DOUBLE PRECISION,
    pct_traumatismos                  DOUBLE PRECISION,
    pct_infecciosas                   DOUBLE PRECISION,
    pct_presuntivo                    DOUBLE PRECISION,
    pct_menores_5                     DOUBLE PRECISION,
    pct_65_mas                        DOUBLE PRECISION,
    lisa_pct_respiratorias            TEXT,
    lisa_pct_traumatismos             TEXT,
    lisa_pct_infecciosas              TEXT,
    lisa_pct_presuntivo               TEXT,
    lisa_pct_menores_5                TEXT,
    lisa_pct_65_mas                   TEXT
);

DROP TABLE IF EXISTS espacial.flujos CASCADE;
CREATE TABLE espacial.flujos (
    anio                              SMALLINT,
    origen                            TEXT,
    destino                           TEXT,
    atenciones                        BIGINT
);

DROP TABLE IF EXISTS espacial.focos CASCADE;
CREATE TABLE espacial.focos (
    variable                          TEXT,
    tipo                              TEXT,
    cantones                          BIGINT,
    media_del_grupo                   DOUBLE PRECISION,
    media_general                     DOUBLE PRECISION,
    provincias                        TEXT
);

DROP TABLE IF EXISTS espacial.lq CASCADE;
CREATE TABLE espacial.lq (
    provincia                         TEXT,
    cie_capitulo                      TEXT,
    causa                             TEXT,
    atenciones                        BIGINT,
    pct                               DOUBLE PRECISION,
    lq                                DOUBLE PRECISION
);

DROP TABLE IF EXISTS espacial.moran CASCADE;
CREATE TABLE espacial.moran (
    variable                          TEXT,
    columna                           TEXT,
    i                                 DOUBLE PRECISION,
    i_esperado                        DOUBLE PRECISION,
    z                                 DOUBLE PRECISION,
    p                                 DOUBLE PRECISION,
    significativo                     BOOLEAN
);

DROP TABLE IF EXISTS espacial.moran_sensibilidad CASCADE;
CREATE TABLE espacial.moran_sensibilidad (
    variable                          TEXT,
    k                                 BIGINT,
    i                                 DOUBLE PRECISION
);

DROP TABLE IF EXISTS espacial.provincias CASCADE;
CREATE TABLE espacial.provincias (
    shapeid                           TEXT,
    provincia                         TEXT,
    residentes_atendidos              DOUBLE PRECISION,
    atenciones_en_la_provincia        DOUBLE PRECISION,
    pct_salida                        DOUBLE PRECISION,
    pct_atraccion                     DOUBLE PRECISION,
    saldo_neto                        DOUBLE PRECISION,
    lq_respiratorias                  DOUBLE PRECISION,
    lq_traumatismos                   DOUBLE PRECISION,
    lq_infecciosas                    DOUBLE PRECISION,
    lq_embarazo_y_parto               DOUBLE PRECISION,
    lq_sintomas_mal_definidos         DOUBLE PRECISION,
    lq_genitourinarias                DOUBLE PRECISION,
    lq_digestivas                     DOUBLE PRECISION,
    lq_circulatorias                  DOUBLE PRECISION
);

DROP TABLE IF EXISTS general.capitulos_cie CASCADE;
CREATE TABLE general.capitulos_cie (
    cie_capitulo                      TEXT,
    nombre                            TEXT
);

DROP TABLE IF EXISTS general.cubo_mensual CASCADE;
CREATE TABLE general.cubo_mensual (
    anio                              SMALLINT,
    mes                               SMALLINT,
    periodo                           DATE,
    provincia                         TEXT,
    cie_capitulo                      TEXT,
    sexo                              TEXT,
    grupo_etario                      TEXT,
    atenciones                        BIGINT
);

DROP TABLE IF EXISTS general.diagnosticos CASCADE;
CREATE TABLE general.diagnosticos (
    anio                              SMALLINT,
    provincia                         TEXT,
    cie_capitulo                      TEXT,
    cie_categoria                     TEXT,
    diagnostico                       TEXT,
    atenciones                        BIGINT
);

DROP TABLE IF EXISTS general.kpis_anuales CASCADE;
CREATE TABLE general.kpis_anuales (
    anio                              SMALLINT,
    atenciones                        BIGINT,
    establecimientos                  BIGINT,
    categorias_cie                    BIGINT,
    pct_mujeres                       DOUBLE PRECISION,
    edad_mediana                      DOUBLE PRECISION,
    pct_menores_5                     DOUBLE PRECISION,
    pct_65_mas                        DOUBLE PRECISION,
    pct_presuntivo                    DOUBLE PRECISION,
    pct_duplicados                    DOUBLE PRECISION,
    pct_otra_provincia                DOUBLE PRECISION
);

DROP TABLE IF EXISTS procesos.casos_resumen CASCADE;
CREATE TABLE procesos.casos_resumen (
    anio                              SMALLINT,
    cie_capitulo                      TEXT,
    episodios                         BIGINT,
    con_reingreso                     DOUBLE PRECISION,
    inicia_presuntivo                 DOUBLE PRECISION,
    reingreso_inicia_presuntivo       DOUBLE PRECISION,
    sin_resolucion                    DOUBLE PRECISION,
    con_retroceso                     DOUBLE PRECISION,
    duracion_suma                     DOUBLE PRECISION
);

DROP TABLE IF EXISTS procesos.embudo CASCADE;
CREATE TABLE procesos.embudo (
    etapa                             TEXT,
    registros                         BIGINT,
    pct_del_total                     DOUBLE PRECISION
);

DROP TABLE IF EXISTS procesos.indicadores CASCADE;
CREATE TABLE procesos.indicadores (
    indicador                         TEXT,
    valor                             DOUBLE PRECISION
);

DROP TABLE IF EXISTS procesos.intervalos CASCADE;
CREATE TABLE procesos.intervalos (
    intervalo                         BIGINT,
    pares                             BIGINT
);

DROP TABLE IF EXISTS procesos.por_capitulo CASCADE;
CREATE TABLE procesos.por_capitulo (
    cie_capitulo                      TEXT,
    casos                             BIGINT,
    eventos_por_caso                  DOUBLE PRECISION,
    duracion_media_dias               DOUBLE PRECISION,
    pct_con_retroceso                 DOUBLE PRECISION,
    pct_sin_resolucion                DOUBLE PRECISION,
    pct_termina_confirmado_o_control  DOUBLE PRECISION,
    cie_capitulo_nombre               TEXT
);

DROP TABLE IF EXISTS procesos.por_cluster CASCADE;
CREATE TABLE procesos.por_cluster (
    cluster                           BIGINT,
    nombre_cluster                    TEXT,
    episodios                         BIGINT,
    pct_con_reingreso                 DOUBLE PRECISION,
    pct_inicia_presuntivo             DOUBLE PRECISION,
    pct_sin_resolucion                DOUBLE PRECISION,
    pct_con_retroceso                 DOUBLE PRECISION,
    duracion_media_dias               DOUBLE PRECISION
);

DROP TABLE IF EXISTS procesos.transiciones CASCADE;
CREATE TABLE procesos.transiciones (
    anio                              SMALLINT,
    cie_capitulo                      TEXT,
    origen                            TEXT,
    destino                           TEXT,
    frecuencia                        BIGINT,
    dias_suma                         DOUBLE PRECISION,
    mismo_dia                         DOUBLE PRECISION
);

DROP TABLE IF EXISTS procesos.variantes CASCADE;
CREATE TABLE procesos.variantes (
    anio                              SMALLINT,
    cie_capitulo                      TEXT,
    variante                          TEXT,
    casos                             BIGINT,
    duracion_suma                     DOUBLE PRECISION
);

DROP TABLE IF EXISTS temporal.anomalias CASCADE;
CREATE TABLE temporal.anomalias (
    fecha                             TIMESTAMP,
    atenciones                        BIGINT,
    esperado                          DOUBLE PRECISION,
    z                                 DOUBLE PRECISION,
    razon                             DOUBLE PRECISION,
    tipo                              TEXT
);

DROP TABLE IF EXISTS temporal.descomposicion CASCADE;
CREATE TABLE temporal.descomposicion (
    semana                            TIMESTAMP,
    serie                             TEXT,
    observado                         BIGINT,
    tendencia                         DOUBLE PRECISION,
    estacionalidad                    DOUBLE PRECISION,
    residuo                           DOUBLE PRECISION
);

DROP TABLE IF EXISTS temporal.estacionalidad_mensual CASCADE;
CREATE TABLE temporal.estacionalidad_mensual (
    mes                               TEXT,
    serie                             TEXT,
    indice                            DOUBLE PRECISION
);

DROP TABLE IF EXISTS temporal.fuerza_componentes CASCADE;
CREATE TABLE temporal.fuerza_componentes (
    serie                             TEXT,
    fuerza_tendencia                  DOUBLE PRECISION,
    fuerza_estacionalidad             DOUBLE PRECISION
);

DROP TABLE IF EXISTS temporal.metricas CASCADE;
CREATE TABLE temporal.metricas (
    serie                             TEXT,
    modelo                            TEXT,
    mae                               DOUBLE PRECISION,
    rmse                              DOUBLE PRECISION,
    mape                              DOUBLE PRECISION,
    mase                              DOUBLE PRECISION
);

DROP TABLE IF EXISTS temporal.patron_semanal CASCADE;
CREATE TABLE temporal.patron_semanal (
    dia                               TEXT,
    serie                             TEXT,
    indice                            DOUBLE PRECISION
);

DROP TABLE IF EXISTS temporal.pronostico CASCADE;
CREATE TABLE temporal.pronostico (
    semana                            TIMESTAMP,
    serie                             TEXT,
    pronostico                        DOUBLE PRECISION,
    limite_inferior                   DOUBLE PRECISION,
    limite_superior                   DOUBLE PRECISION
);

DROP TABLE IF EXISTS temporal.prueba CASCADE;
CREATE TABLE temporal.prueba (
    semana                            TIMESTAMP,
    serie                             TEXT,
    real                              DOUBLE PRECISION,
    modelo                            TEXT,
    pronostico                        DOUBLE PRECISION
);

DROP TABLE IF EXISTS temporal.serie_diaria CASCADE;
CREATE TABLE temporal.serie_diaria (
    fecha                             TIMESTAMP,
    serie                             TEXT,
    atenciones                        BIGINT,
    atenciones_original               BIGINT,
    tipo                              TEXT,
    z                                 DOUBLE PRECISION,
    anio                              INTEGER,
    dia_semana                        INTEGER
);

DROP TABLE IF EXISTS temporal.series CASCADE;
CREATE TABLE temporal.series (
    serie                             TEXT,
    nombre                            TEXT
);

DROP TABLE IF EXISTS temporal.validacion_movil CASCADE;
CREATE TABLE temporal.validacion_movil (
    serie                             TEXT,
    modelo                            TEXT,
    inicio_prueba                     DATE,
    mape                              DOUBLE PRECISION
);
