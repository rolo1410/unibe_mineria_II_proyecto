-- Índices para las consultas más frecuentes sobre PostgreSQL.
-- Se ejecuta después de la carga (lo hace cargar_postgres.py).

-- Capa silver: tabla de atenciones limpias
CREATE INDEX IF NOT EXISTS idx_cleaned_fecha      ON silver.emergencias_cleaned (fecha_de_atencion);
CREATE INDEX IF NOT EXISTS idx_cleaned_provincia  ON silver.emergencias_cleaned (provincia, anio);
CREATE INDEX IF NOT EXISTS idx_cleaned_unicodigo  ON silver.emergencias_cleaned (unicodigo);
CREATE INDEX IF NOT EXISTS idx_cleaned_capitulo   ON silver.emergencias_cleaned (cie_capitulo, anio);

-- Capa golden: tablas que el tablero filtra
CREATE INDEX IF NOT EXISTS idx_cubo_anio_provincia ON general.cubo_mensual (anio, provincia);
CREATE INDEX IF NOT EXISTS idx_diag_anio_provincia ON general.diagnosticos (anio, provincia);
CREATE INDEX IF NOT EXISTS idx_serie_diaria        ON temporal.serie_diaria (serie, fecha);
CREATE INDEX IF NOT EXISTS idx_flujos_anio         ON espacial.flujos (anio);
CREATE INDEX IF NOT EXISTS idx_transiciones        ON procesos.transiciones (anio, cie_capitulo);
