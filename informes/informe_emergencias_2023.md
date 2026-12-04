# Informe de ingesta — `MSP_Emergencias_2023.csv`

Atenciones de emergencia del Ministerio de Salud Pública (MSP) del Ecuador, año 2023.
Las cifras se calcularon sobre la tabla `emergencias_raw` de `bronze_msp_emergencias.duckdb` después de ejecutar `ingest.py`.
El análisis exploratorio con gráficos está en [`notebooks/03_eda_emergencias_2023.ipynb`](../notebooks/03_eda_emergencias_2023.ipynb).

## Resumen

| Dato | Valor |
|---|---|
| Archivo | `MSP_Emergencias_2023.csv` |
| Tamaño | 971 MB |
| Formato | CSV, separador `;`, UTF-8, con encabezado |
| Filas cargadas | 4.956.897 |
| Columnas | 16 |
| Periodo | 2023-01-01 a 2023-12-31 (365 días con atenciones) |

## Columnas y tipos de datos

| Columna | Tipo | Descripción | Nulos | Valores distintos |
|---|---|---|---|---|
| `unicodigo` | BIGINT | Código del establecimiento | 0 | 528 |
| `establecimiento` | VARCHAR | Establecimiento de salud | 0 | 513 |
| `zona` | VARCHAR | Zona de coordinación de salud | 0 | 9 |
| `distrito` | VARCHAR | Distrito de salud | 0 | 135 |
| `provincia` | VARCHAR | Provincia del establecimiento | 0 | 24 |
| `canton` | VARCHAR | Cantón del establecimiento | 0 | 173 |
| `parroquia` | VARCHAR | Parroquia del establecimiento | 0 | 370 |
| `fecha_de_atencion` | DATE | Fecha de atención | 0 | 365 |
| `sexo` | VARCHAR | Sexo del paciente | 0 | 3 |
| `edad` | BIGINT | Edad del paciente | 6 | 117 |
| `condicion_edad` | VARCHAR | Unidad de la edad (años, meses, días, horas) | 0 | 4 |
| `nacionalidad` | VARCHAR | Nacionalidad del paciente | 0 | 2 |
| `provincia_dom` | VARCHAR | Provincia de residencia del paciente | 3.086 | 24 |
| `cie` | VARCHAR | Código CIE-10 | 0 | 9.151 |
| `diagnostico` | VARCHAR | Diagnóstico CIE-10 | 0 | 9.137 |
| `condicion_diagnostico` | VARCHAR | Condición del diagnóstico | 3.080 | 5 |

La ingesta agrega además `anio` y `archivo_origen`. Los nombres originales venían en mayúsculas y dos con tilde (`CONDICIÓN_EDAD`, `CONDICIÓN_DIAGNÓSTICO`).

## Observaciones de calidad

1. **Tipo de `edad`:** el CSV trae el texto `NA` en 6 filas, por lo que sin tratamiento la columna se lee como texto. La ingesta lo carga como nulo y la columna queda entera.
2. **Faltantes (vacío o `NA`):** `edad` 6 (0,000 %); `provincia_dom` 3.086 (0,062 %); `condicion_diagnostico` 3.080 (0,062 %). El resto de columnas está completo.
3. **Filas duplicadas exactas:** 427.391 (8,62 %). No existe un identificador de atención, así que no se puede distinguir un error de dos pacientes con los mismos datos.
4. **Edades fuera de rango:** 29 con más de 110 años, 559 con 12 o más meses, 14.085 con 31 o más días y 648 con 24 o más horas.
5. **Formato del código CIE:** 1.117.655 filas (22,5 %) usan código de 3 caracteres y 783.020 (15,8 %) llevan `X` de relleno; un mismo diagnóstico puede aparecer con varios códigos (por ejemplo `A09` y `A09X`).
6. **Texto:** 40.628 filas con espacios dobles en `establecimiento` o `parroquia` y 5.483 con el diagnóstico en minúsculas (COVID-19).
7. **Establecimientos:** 528 códigos frente a 513 nombres; 12 nombres se repiten en códigos distintos, por lo que conviene agrupar por `unicodigo`.
8. **`NO APLICA`:** las 923.516 filas con `condicion_diagnostico = NO APLICA` son exactamente las del capítulo Z de la CIE-10 (contactos con servicios de salud).

## Perfil de los datos

### Edad

| Unidad | Filas | % | Mínimo | Máximo |
|---|---|---|---|---|
| AÑO/S | 4.697.674 | 94,77 % | 0 | 120 |
| MES/ES | 182.114 | 3,67 % | 0 | 84 |
| DIA/S | 66.159 | 1,33 % | 0 | 120 |
| HORA/S | 10.950 | 0,22 % | 0 | 55 |

Entre los pacientes con edad en años, la media es 28,7, la mediana 25 y el 50 % central está entre 12 y 41 años.

### Sexo y nacionalidad

| Sexo | Filas | % |
|---|---|---|
| MUJER | 2.941.029 | 59,33 % |
| HOMBRE | 2.015.753 | 40,67 % |
| INTERSEXUAL | 115 | 0,00 % |

| Nacionalidad | Filas | % |
|---|---|---|
| ECUATORIANO/A | 4.754.544 | 95,92 % |
| EXTRANJERO | 202.353 | 4,08 % |

### Condición del diagnóstico

| Condición | Filas | % |
|---|---|---|
| DEFINITIVO INICIAL | 2.659.855 | 53,66 % |
| PRESUNTIVO | 1.288.793 | 26,00 % |
| NO APLICA | 923.516 | 18,63 % |
| DEFINITIVO INICIAL CONFIRMADO POR LABORATORIO | 81.218 | 1,64 % |
| (sin dato) | 3.080 | 0,06 % |
| DEFINITIVO CONTROL | 435 | 0,01 % |

### Diagnósticos más frecuentes

| CIE | Diagnóstico | Filas | % |
|---|---|---|---|
| `Z00` | EXAMEN GENERAL E INVESTIGACION DE PERSONAS SIN QUEJAS O SIN DIAGNOSTICO INFORMADO | 826.215 | 16,67 % |
| `J00X` | RINOFARINGITIS AGUDA [RESFRIADO COMUN] | 381.476 | 7,70 % |
| `J039` | AMIGDALITIS AGUDA, NO ESPECIFICADA | 216.051 | 4,36 % |
| `J029` | FARINGITIS AGUDA, NO ESPECIFICADA | 145.816 | 2,94 % |
| `N390` | INFECCION DE VIAS URINARIAS, SITIO NO ESPECIFICADO | 136.908 | 2,76 % |
| `A09X` | DIARREA Y GASTROENTERITIS DE PRESUNTO ORIGEN INFECCIOSO | 80.775 | 1,63 % |
| `A090` | OTRAS GASTROENTERITIS Y COLITIS DE ORIGEN INFECCIOSO | 77.407 | 1,56 % |
| `R104` | OTROS DOLORES ABDOMINALES Y LOS NO ESPECIFICADOS | 73.220 | 1,48 % |
| `R509` | FIEBRE, NO ESPECIFICADA | 66.257 | 1,34 % |
| `A099` | GASTROENTERITIS Y COLITIS DE ORIGEN NO ESPECIFICADO | 65.380 | 1,32 % |

Por letra inicial del código CIE-10: J 20,5 %, Z 18,6 %, R 10,8 %, O 8,4 %, S 7,4 %, A 6,9 %, N 5,8 %, K 4,5 %. Los códigos `U07` (COVID-19) suman 5.516 atenciones.

### Provincias y establecimientos con más atenciones

| Provincia | Filas | % |
|---|---|---|
| GUAYAS | 1.129.728 | 22,79 % |
| MANABI | 746.405 | 15,06 % |
| PICHINCHA | 639.752 | 12,91 % |
| EL ORO | 359.445 | 7,25 % |
| LOS RIOS | 350.556 | 7,07 % |
| AZUAY | 176.760 | 3,57 % |
| TUNGURAHUA | 170.765 | 3,44 % |
| ESMERALDAS | 168.247 | 3,39 % |
| COTOPAXI | 158.012 | 3,19 % |
| SANTA ELENA | 147.942 | 2,98 % |

| Código | Establecimiento | Provincia | Filas |
|---|---|---|---|
| 1232 | HOSPITAL GENERAL MARTIN ICAZA | LOS RIOS | 99.434 |
| 20848 | HOSPITAL GENERAL CALDERON | PICHINCHA | 89.855 |
| 761 | CENTRO DE SALUD CISNE II | GUAYAS | 85.975 |
| 812 | MATERNO INFANTIL BASTION POPULAR [24H] | GUAYAS | 73.516 |
| 49073 | HOSPITAL GENERAL MONTE SINAI | GUAYAS | 71.666 |
| 1769 | CONOCOTO | PICHINCHA | 67.269 |
| 1890 | HOSPITAL PROVINCIAL GENERAL DOCENTE AMBATO | TUNGURAHUA | 67.175 |
| 1417 | HOSPITAL GENERAL DR. VERDI CEVALLOS BALDA | MANABI | 66.209 |
| 588 | HOSPITAL BASICO SAN VICENTE DE PAUL - PASAJE | EL ORO | 62.167 |
| 1251 | MANTA | MANABI | 61.463 |

### Atenciones por mes

| Mes | Filas | % |
|---|---|---|
| Ene | 434.997 | 8,8 % |
| Feb | 391.634 | 7,9 % |
| Mar | 433.798 | 8,8 % |
| Abr | 407.219 | 8,2 % |
| May | 448.121 | 9,0 % |
| Jun | 428.736 | 8,6 % |
| Jul | 406.049 | 8,2 % |
| Ago | 392.618 | 7,9 % |
| Sep | 402.656 | 8,1 % |
| Oct | 409.249 | 8,3 % |
| Nov | 401.495 | 8,1 % |
| Dic | 400.325 | 8,1 % |

El mes con más atenciones es May (448.121) y el de menos Feb (391.634).
