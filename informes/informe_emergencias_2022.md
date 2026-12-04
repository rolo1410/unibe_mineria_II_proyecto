# Informe de ingesta — `MSP_Emergencias_2022.csv`

Atenciones de emergencia del Ministerio de Salud Pública (MSP) del Ecuador, año 2022.
Las cifras se calcularon sobre la tabla `emergencias_raw` de `bronze_msp_emergencias.duckdb` después de ejecutar `ingest.py`.
El análisis exploratorio con gráficos está en [`notebooks/02_eda_emergencias_2022.ipynb`](../notebooks/02_eda_emergencias_2022.ipynb).

## Resumen

| Dato | Valor |
|---|---|
| Archivo | `MSP_Emergencias_2022.csv` |
| Tamaño | 910 MB |
| Formato | CSV, separador `;`, UTF-8, con encabezado |
| Filas cargadas | 4.825.135 |
| Columnas | 16 |
| Periodo | 2022-01-01 a 2022-12-31 (365 días con atenciones) |

## Columnas y tipos de datos

| Columna | Tipo | Descripción | Nulos | Valores distintos |
|---|---|---|---|---|
| `unicodigo` | BIGINT | Código del establecimiento | 0 | 573 |
| `establecimiento` | VARCHAR | Establecimiento de salud | 0 | 553 |
| `zona` | VARCHAR | Zona de coordinación de salud | 0 | 9 |
| `distrito` | VARCHAR | Distrito de salud | 0 | 135 |
| `provincia` | VARCHAR | Provincia del establecimiento | 0 | 24 |
| `canton` | VARCHAR | Cantón del establecimiento | 0 | 174 |
| `parroquia` | VARCHAR | Parroquia del establecimiento | 0 | 397 |
| `fecha_de_atencion` | DATE | Fecha de atención | 0 | 365 |
| `sexo` | VARCHAR | Sexo del paciente | 0 | 3 |
| `edad` | BIGINT | Edad del paciente | 8 | 118 |
| `condicion_edad` | VARCHAR | Unidad de la edad (años, meses, días, horas) | 4 | 4 |
| `nacionalidad` | VARCHAR | Nacionalidad del paciente | 0 | 2 |
| `provincia_dom` | VARCHAR | Provincia de residencia del paciente | 10.128 | 24 |
| `cie` | VARCHAR | Código CIE-10 | 0 | 10.800 |
| `diagnostico` | VARCHAR | Diagnóstico CIE-10 | 0 | 10.786 |
| `condicion_diagnostico` | VARCHAR | Condición del diagnóstico | 336 | 5 |

La ingesta agrega además `anio` y `archivo_origen`. Los nombres originales venían en mayúsculas y dos con tilde (`CONDICIÓN_EDAD`, `CONDICIÓN_DIAGNÓSTICO`).

## Observaciones de calidad

1. **Tipo de `edad`:** el CSV trae el texto `NA` en 8 filas, por lo que sin tratamiento la columna se lee como texto. La ingesta lo carga como nulo y la columna queda entera.
2. **Faltantes (vacío o `NA`):** `edad` 8 (0,000 %); `condicion_edad` 4 (0,000 %); `provincia_dom` 10.128 (0,210 %); `condicion_diagnostico` 336 (0,007 %). El resto de columnas está completo.
3. **Filas duplicadas exactas:** 275.443 (5,71 %). No existe un identificador de atención, así que no se puede distinguir un error de dos pacientes con los mismos datos.
4. **Edades fuera de rango:** 1.383 con más de 110 años, 197 con 12 o más meses, 160 con 31 o más días y 53 con 24 o más horas.
5. **Formato del código CIE:** 481.051 filas (10,0 %) usan código de 3 caracteres y 897.647 (18,6 %) llevan `X` de relleno; un mismo diagnóstico puede aparecer con varios códigos (por ejemplo `A09` y `A09X`).
6. **Texto:** 40.860 filas con espacios dobles en `establecimiento` o `parroquia` y 90.980 con el diagnóstico en minúsculas (COVID-19).
7. **Establecimientos:** 573 códigos frente a 553 nombres; 16 nombres se repiten en códigos distintos, por lo que conviene agrupar por `unicodigo`.
8. **`NO APLICA`:** las 335.136 filas con `condicion_diagnostico = NO APLICA` son exactamente las del capítulo Z de la CIE-10 (contactos con servicios de salud).

## Perfil de los datos

### Edad

| Unidad | Filas | % | Mínimo | Máximo |
|---|---|---|---|---|
| AÑO/S | 4.632.105 | 96,00 % | 0 | 120 |
| MES/ES | 162.680 | 3,37 % | 0 | 88 |
| DIA/S | 25.288 | 0,52 % | 0 | 69 |
| HORA/S | 5.058 | 0,10 % | 0 | 60 |
| (sin dato) | 4 | 0,00 % |  |  |

Entre los pacientes con edad en años, la media es 28,5, la mediana 25 y el 50 % central está entre 12 y 40 años.

### Sexo y nacionalidad

| Sexo | Filas | % |
|---|---|---|
| MUJER | 2.873.171 | 59,55 % |
| HOMBRE | 1.951.895 | 40,45 % |
| INTERSEXUAL | 69 | 0,00 % |

| Nacionalidad | Filas | % |
|---|---|---|
| ECUATORIANO/A | 4.678.199 | 96,95 % |
| EXTRANJERO | 146.936 | 3,05 % |

### Condición del diagnóstico

| Condición | Filas | % |
|---|---|---|
| DEFINITIVO INICIAL | 3.043.183 | 63,07 % |
| PRESUNTIVO | 1.386.766 | 28,74 % |
| NO APLICA | 335.136 | 6,95 % |
| DEFINITIVO INICIAL CONFIRMADO POR LABORATORIO | 56.113 | 1,16 % |
| DEFINITIVO CONTROL | 3.601 | 0,07 % |
| (sin dato) | 336 | 0,01 % |

### Diagnósticos más frecuentes

| CIE | Diagnóstico | Filas | % |
|---|---|---|---|
| `J00X` | RINOFARINGITIS AGUDA [RESFRIADO COMUN] | 464.443 | 9,63 % |
| `J039` | AMIGDALITIS AGUDA, NO ESPECIFICADA | 251.163 | 5,21 % |
| `J029` | FARINGITIS AGUDA, NO ESPECIFICADA | 173.118 | 3,59 % |
| `N390` | INFECCION DE VIAS URINARIAS, SITIO NO ESPECIFICADO | 149.440 | 3,10 % |
| `A09` | OTRAS GASTROENTERITIS Y COLITIS DE ORIGEN INFECCIOSO Y NO ESPECIFICADO | 83.392 | 1,73 % |
| `R104` | OTROS DOLORES ABDOMINALES Y LOS NO ESPECIFICADOS | 73.974 | 1,53 % |
| `A09X` | DIARREA Y GASTROENTERITIS DE PRESUNTO ORIGEN INFECCIOSO | 68.086 | 1,41 % |
| `R51X` | CEFALEA | 62.924 | 1,30 % |
| `A090` | OTRAS GASTROENTERITIS Y COLITIS DE ORIGEN INFECCIOSO | 60.192 | 1,25 % |
| `I10X` | HIPERTENSION ESENCIAL (PRIMARIA) | 59.516 | 1,23 % |

Por letra inicial del código CIE-10: J 25,3 %, R 12,4 %, O 8,2 %, S 8,1 %, Z 6,9 %, N 6,6 %, A 6,4 %, K 5,1 %. Los códigos `U07` (COVID-19) suman 92.900 atenciones.

### Provincias y establecimientos con más atenciones

| Provincia | Filas | % |
|---|---|---|
| GUAYAS | 1.125.770 | 23,33 % |
| MANABI | 696.438 | 14,43 % |
| PICHINCHA | 653.139 | 13,54 % |
| LOS RIOS | 331.126 | 6,86 % |
| EL ORO | 320.747 | 6,65 % |
| ESMERALDAS | 189.839 | 3,93 % |
| TUNGURAHUA | 180.891 | 3,75 % |
| AZUAY | 164.243 | 3,40 % |
| COTOPAXI | 154.791 | 3,21 % |
| SANTA ELENA | 140.454 | 2,91 % |

| Código | Establecimiento | Provincia | Filas |
|---|---|---|---|
| 1232 | HOSPITAL GENERAL MARTIN ICAZA | LOS RIOS | 96.905 |
| 761 | CENTRO DE SALUD CISNE II | GUAYAS | 87.007 |
| 20848 | HOSPITAL GENERAL CALDERON | PICHINCHA | 83.665 |
| 1417 | HOSPITAL GENERAL DR. VERDI CEVALLOS BALDA | MANABI | 71.124 |
| 911 | HOSPITAL PEDIATRICO FRANCISCO DE ICAZA BUSTAMANTE | GUAYAS | 66.715 |
| 1251 | MANTA | MANABI | 65.215 |
| 588 | HOSPITAL BASICO SAN VICENTE DE PAUL - PASAJE | EL ORO | 61.190 |
| 1890 | HOSPITAL PROVINCIAL GENERAL DOCENTE AMBATO | TUNGURAHUA | 59.784 |
| 812 | MATERNO INFANTIL BASTION POPULAR [24H] | GUAYAS | 59.529 |
| 495 | CENTRO DE SALUD TIPO C VELASCO IBARRA | EL ORO | 53.684 |

### Atenciones por mes

| Mes | Filas | % |
|---|---|---|
| Ene | 420.225 | 8,7 % |
| Feb | 296.422 | 6,1 % |
| Mar | 415.858 | 8,6 % |
| Abr | 389.958 | 8,1 % |
| May | 422.640 | 8,8 % |
| Jun | 410.268 | 8,5 % |
| Jul | 429.658 | 8,9 % |
| Ago | 409.302 | 8,5 % |
| Sep | 393.536 | 8,2 % |
| Oct | 406.113 | 8,4 % |
| Nov | 407.903 | 8,5 % |
| Dic | 423.252 | 8,8 % |

El mes con más atenciones es Jul (429.658) y el de menos Feb (296.422).
