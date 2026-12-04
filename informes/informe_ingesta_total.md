# Informe de la ingesta total — emergencias MSP 2021–2024

Resultado de consolidar los 4 archivos CSV de `data/` en la tabla `emergencias_raw` de `bronze_msp_emergencias.duckdb` con `ingest.py`.
Cada archivo tiene además su propio informe: [2021](informe_emergencias_2021.md), [2022](informe_emergencias_2022.md), [2023](informe_emergencias_2023.md), [2024](informe_emergencias_2024.md).

## Proceso de ingesta

- **Herramienta:** `dlt` (data load tool) con destino DuckDB. Cada CSV se lee con DuckDB y se entrega a `dlt` por lotes en formato Arrow.
- **Carga incremental:** `dlt` guarda en su estado el nombre, tamaño y fecha de modificación de cada archivo cargado. Al volver a ejecutar se omiten los archivos sin cambios, se agregan los nuevos y se recargan los modificados (borrando antes sus filas). `uv run ingest.py --full-refresh` vuelve a cargar todo.
- **Configuración:** carpeta de datos, bases de datos, tablas, delimitador y textos nulos están en `.env`.
- **Capas:** la ingesta escribe la capa bronze (`bronze_msp_emergencias.duckdb`); la limpieza crea la capa silver (`silver_msp_emergencias.duckdb`) y los agregados y resultados de minería van a la capa golden (`golden_msp_emergencias.duckdb`), que se carga en PostgreSQL.
- **Transformaciones aplicadas en la carga:** nombres de columna en minúsculas y sin tildes; tipos fijos (`unicodigo` y `edad` enteros, `fecha_de_atencion` fecha, el resto texto); el texto `NA` y los vacíos se cargan como nulos; se agregan `anio` y `archivo_origen`.
- **Tiempo:** la carga completa de los 4 archivos tomó unos 23 segundos.

## Resultado

| Archivo | Año | Filas | % del total | Desde | Hasta |
|---|---|---|---|---|---|
| `MSP_Emergencias_2021.csv` | 2021 | 3.795.775 | 20,7 % | 2021-01-01 | 2021-12-31 |
| `MSP_Emergencias_2022.csv` | 2022 | 4.825.135 | 26,3 % | 2022-01-01 | 2022-12-31 |
| `MSP_Emergencias_2023.csv` | 2023 | 4.956.897 | 27,0 % | 2023-01-01 | 2023-12-31 |
| `MSP_Emergencias_2024.csv` | 2024 | 4.776.012 | 26,0 % | 2024-01-01 | 2024-12-31 |
| **Total** |  | **18.353.819** | 100 % |  |  |

Los 4 archivos tienen las mismas 16 columnas, con los mismos nombres y en el mismo orden, por lo que se unieron sin ajustes.
En todo el periodo hay 741 códigos de establecimiento (702 nombres), 24 provincias, 183 cantones, 479 parroquias, 136 distritos y 12.293 códigos CIE-10.

## Esquema de la tabla `emergencias_raw`

| Columna | Tipo | Descripción | Nulos |
|---|---|---|---|
| `unicodigo` | BIGINT | Código del establecimiento | 0 |
| `establecimiento` | VARCHAR | Establecimiento de salud | 0 |
| `zona` | VARCHAR | Zona de coordinación de salud | 0 |
| `distrito` | VARCHAR | Distrito de salud | 0 |
| `provincia` | VARCHAR | Provincia del establecimiento | 0 |
| `canton` | VARCHAR | Cantón del establecimiento | 0 |
| `parroquia` | VARCHAR | Parroquia del establecimiento | 0 |
| `fecha_de_atencion` | DATE | Fecha de atención | 0 |
| `sexo` | VARCHAR | Sexo del paciente | 0 |
| `edad` | BIGINT | Edad del paciente | 14 |
| `condicion_edad` | VARCHAR | Unidad de la edad (años, meses, días, horas) | 4 |
| `nacionalidad` | VARCHAR | Nacionalidad del paciente | 30 |
| `provincia_dom` | VARCHAR | Provincia de residencia del paciente | 16.056 |
| `cie` | VARCHAR | Código CIE-10 | 0 |
| `diagnostico` | VARCHAR | Diagnóstico CIE-10 | 0 |
| `condicion_diagnostico` | VARCHAR | Condición del diagnóstico | 26.552 |
| `anio` | INTEGER | Año de la fecha de atención (agregada) | 0 |
| `archivo_origen` | VARCHAR | Archivo del que proviene la fila (agregada) | 0 |

## Comparación entre años

| Indicador | 2021 | 2022 | 2023 | 2024 |
|---|---|---|---|---|
| Filas | 3.795.775 | 4.825.135 | 4.956.897 | 4.776.012 |
| Establecimientos (`unicodigo`) | 618 | 573 | 528 | 544 |
| Códigos CIE distintos | 10.454 | 10.800 | 9.151 | 8.704 |
| Filas duplicadas exactas | 170.014 (4,5 %) | 275.443 (5,7 %) | 427.391 (8,6 %) | 172.494 (3,6 %) |
| Nulos en `edad` | 0 | 8 | 6 | 0 |
| Nulos en `condicion_edad` | 0 | 4 | 0 | 0 |
| Nulos en `nacionalidad` | 0 | 0 | 0 | 30 |
| Nulos en `provincia_dom` | 18 | 10.128 | 3.086 | 2.824 |
| Nulos en `condicion_diagnostico` | 2.594 | 336 | 3.080 | 20.542 |
| Edad > 110 años | 13 | 1.383 | 29 | 37 |
| Edad ≥ 12 meses | 34 | 197 | 559 | 7 |
| Edad ≥ 31 días | 8 | 160 | 14.085 | 9 |
| Edad ≥ 24 horas | 50 | 53 | 648 | 18 |
| CIE de 3 caracteres | 483.620 (12,7 %) | 481.051 (10,0 %) | 1.117.655 (22,5 %) | 290.761 (6,1 %) |
| Capítulo Z / `NO APLICA` | 335.658 (8,8 %) | 335.136 (6,9 %) | 923.516 (18,6 %) | 168.803 (3,5 %) |
| COVID-19 (`U07`) | 132.538 | 92.900 | 5.516 | 2.039 |
| `DEFINITIVO CONTROL` | 47 | 3.601 | 435 | 0 |
| Mujeres | 60,2 % | 59,5 % | 59,3 % | 59,2 % |
| Mediana de edad (años) | 27 | 25 | 25 | 26 |

## Observaciones

1. **Volumen:** 2021 es el año con menos atenciones (3.795.775); los otros tres rondan entre 4,8 y 5,0 millones.
2. **Estructura estable:** no hubo cambios de columnas ni de formato entre años, y ninguna fecha cae fuera del año de su archivo.
3. **Faltantes escasos:** las columnas de ubicación, fecha, sexo, código y diagnóstico están completas. Los nulos se concentran en `condicion_diagnostico` (26.552) y `provincia_dom` (16.056); en `nacionalidad` hay 30, en `edad` 14 y en `condicion_edad` 4.
4. **`NA` como texto:** los CSV de 2022 y 2023 traen `NA` en `EDAD`, lo que hacía que la columna se leyera como texto. La ingesta lo resuelve al cargar `NA` como nulo.
5. **Duplicados exactos:** 1.045.342 filas (5,7 %) son idénticas a otra. Sin identificador de atención no se puede saber si son errores; el porcentaje varía por año y es mayor en 2023.
6. **Edad en varias unidades:** `edad` solo se interpreta junto con `condicion_edad`. Hay 1.462 registros con más de 110 años (casi todos de 2022), 797 con 12 o más meses, 14.262 con 31 o más días (casi todos de 2023) y 769 con 24 o más horas.
7. **Formato del código CIE:** 2.373.087 filas (12,9 %) usan código de 3 caracteres y 3.166.768 (17,3 %) llevan `X` de relleno. Por eso `A09` y `A09X` cuentan por separado y 15 diagnósticos tienen el mismo nombre con dos códigos.
8. **Salto del capítulo Z en 2023:** el código `Z00` (examen general) pasa a ser el primero ese año y el capítulo Z llega a 18,6 % de las atenciones, frente a 6,9 % en 2022 y 3,5 % en 2024. Parece un cambio en la forma de registrar más que en la demanda, y hay que tenerlo en cuenta al comparar años.
9. **`NO APLICA` equivale al capítulo Z:** en los cuatro años, `condicion_diagnostico = NO APLICA` coincide exactamente con los códigos que empiezan con Z.
10. **Categorías que cambian:** `DEFINITIVO CONTROL` casi no se usa y desaparece en 2024; los nulos de `condicion_diagnostico` suben a 20.542 en 2024.
11. **Texto:** 172.148 filas tienen espacios dobles en `establecimiento` o `parroquia`, 229.740 tienen el diagnóstico de COVID-19 en minúsculas y los nombres de establecimiento usan tildes de forma inconsistente (`BÁSICO` y `BASICO`).
12. **Establecimientos:** cada `unicodigo` tiene un solo nombre y una sola ubicación, pero 30 nombres se repiten en códigos distintos (por ejemplo `SANTA ROSA` en 4 provincias). El número de establecimientos que reportan baja de 618 en 2021 a 544 en 2024.
13. **Perfil estable:** alrededor del 59–60 % de las atenciones son de mujeres, la mediana de edad está entre 25 y 27 años y el capítulo J (respiratorio) es el más frecuente todos los años salvo por el salto del capítulo Z en 2023.
14. **Cargas masivas con fecha por defecto:** el 20 de octubre, el 20 de noviembre y el 20 de diciembre de 2021, y el 25 de mayo de 2024, acumulan entre 55.577 y 77.735 registros, de 5 a 10 veces lo normal y con cerca del 20 % de duplicados. Se detectaron en la minería temporal (`mineria/03_mineria_temporal.ipynb`), que las corrige antes de modelar.

## Verificaciones sin hallazgos

- No hay espacios al inicio o al final de los textos.
- Todos los códigos CIE cumplen el patrón letra + 2 dígitos + dígito o `X` opcional, y todos los distritos el patrón `99D99`.
- No hay edades negativas.
- Ningún código CIE tiene más de un nombre de diagnóstico.

## Limpieza (`clean_and_rich.py`)

Estas observaciones se resuelven en `clean_and_rich.py`, que crea la tabla `emergencias_cleaned` en la base silver: duplicados, edad en una sola unidad, edades fuera de rango, tratamiento de nulos, categoría y capítulo CIE, texto de diagnóstico, espacios dobles y tildes en `establecimiento`.
