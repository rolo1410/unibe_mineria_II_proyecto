# Informe de ingesta — `MSP_Emergencias_2021.csv`

Atenciones de emergencia del Ministerio de Salud Pública (MSP) del Ecuador, año 2021.
Las cifras se calcularon sobre la tabla `emergencias_raw` de `bronze_msp_emergencias.duckdb` después de ejecutar `ingest.py`.
El análisis exploratorio con gráficos está en [`notebooks/01_eda_emergencias_2021.ipynb`](../notebooks/01_eda_emergencias_2021.ipynb).

## Resumen

| Dato | Valor |
|---|---|
| Archivo | `MSP_Emergencias_2021.csv` |
| Tamaño | 715 MB |
| Formato | CSV, separador `;`, UTF-8, con encabezado |
| Filas cargadas | 3.795.775 |
| Columnas | 16 |
| Periodo | 2021-01-01 a 2021-12-31 (365 días con atenciones) |

## Columnas y tipos de datos

| Columna | Tipo | Descripción | Nulos | Valores distintos |
|---|---|---|---|---|
| `unicodigo` | BIGINT | Código del establecimiento | 0 | 618 |
| `establecimiento` | VARCHAR | Establecimiento de salud | 0 | 592 |
| `zona` | VARCHAR | Zona de coordinación de salud | 0 | 9 |
| `distrito` | VARCHAR | Distrito de salud | 0 | 136 |
| `provincia` | VARCHAR | Provincia del establecimiento | 0 | 24 |
| `canton` | VARCHAR | Cantón del establecimiento | 0 | 177 |
| `parroquia` | VARCHAR | Parroquia del establecimiento | 0 | 427 |
| `fecha_de_atencion` | DATE | Fecha de atención | 0 | 365 |
| `sexo` | VARCHAR | Sexo del paciente | 0 | 3 |
| `edad` | BIGINT | Edad del paciente | 0 | 116 |
| `condicion_edad` | VARCHAR | Unidad de la edad (años, meses, días, horas) | 0 | 4 |
| `nacionalidad` | VARCHAR | Nacionalidad del paciente | 0 | 2 |
| `provincia_dom` | VARCHAR | Provincia de residencia del paciente | 18 | 24 |
| `cie` | VARCHAR | Código CIE-10 | 0 | 10.454 |
| `diagnostico` | VARCHAR | Diagnóstico CIE-10 | 0 | 10.439 |
| `condicion_diagnostico` | VARCHAR | Condición del diagnóstico | 2.594 | 5 |

La ingesta agrega además `anio` y `archivo_origen`. Los nombres originales venían en mayúsculas y dos con tilde (`CONDICIÓN_EDAD`, `CONDICIÓN_DIAGNÓSTICO`).

## Observaciones de calidad

1. **Tipo de `edad`:** todos los valores son numéricos; la columna se lee como entera sin tratamiento.
2. **Faltantes (vacío o `NA`):** `provincia_dom` 18 (0,000 %); `condicion_diagnostico` 2.594 (0,068 %). El resto de columnas está completo.
3. **Filas duplicadas exactas:** 170.014 (4,48 %). No existe un identificador de atención, así que no se puede distinguir un error de dos pacientes con los mismos datos.
4. **Edades fuera de rango:** 13 con más de 110 años, 34 con 12 o más meses, 8 con 31 o más días y 50 con 24 o más horas.
5. **Formato del código CIE:** 483.620 filas (12,7 %) usan código de 3 caracteres y 602.178 (15,9 %) llevan `X` de relleno; un mismo diagnóstico puede aparecer con varios códigos (por ejemplo `A09` y `A09X`).
6. **Texto:** 50.570 filas con espacios dobles en `establecimiento` o `parroquia` y 131.240 con el diagnóstico en minúsculas (COVID-19).
7. **Establecimientos:** 618 códigos frente a 592 nombres; 21 nombres se repiten en códigos distintos, por lo que conviene agrupar por `unicodigo`.
8. **`NO APLICA`:** las 335.658 filas con `condicion_diagnostico = NO APLICA` son exactamente las del capítulo Z de la CIE-10 (contactos con servicios de salud).

## Perfil de los datos

### Edad

| Unidad | Filas | % | Mínimo | Máximo |
|---|---|---|---|---|
| AÑO/S | 3.650.371 | 96,17 % | 0 | 120 |
| MES/ES | 114.642 | 3,02 % | 0 | 12 |
| DIA/S | 24.986 | 0,66 % | 0 | 31 |
| HORA/S | 5.776 | 0,15 % | 0 | 24 |

Entre los pacientes con edad en años, la media es 30,5, la mediana 27 y el 50 % central está entre 17 y 42 años.

### Sexo y nacionalidad

| Sexo | Filas | % |
|---|---|---|
| MUJER | 2.284.779 | 60,19 % |
| HOMBRE | 1.510.912 | 39,81 % |
| INTERSEXUAL | 84 | 0,00 % |

| Nacionalidad | Filas | % |
|---|---|---|
| ECUATORIANO/A | 3.647.474 | 96,09 % |
| EXTRANJERO | 148.301 | 3,91 % |

### Condición del diagnóstico

| Condición | Filas | % |
|---|---|---|
| DEFINITIVO INICIAL | 2.310.133 | 60,86 % |
| PRESUNTIVO | 1.065.690 | 28,08 % |
| NO APLICA | 335.658 | 8,84 % |
| DEFINITIVO INICIAL CONFIRMADO POR LABORATORIO | 81.653 | 2,15 % |
| (sin dato) | 2.594 | 0,07 % |
| DEFINITIVO CONTROL | 47 | 0,00 % |

### Diagnósticos más frecuentes

| CIE | Diagnóstico | Filas | % |
|---|---|---|---|
| `J00X` | RINOFARINGITIS AGUDA [RESFRIADO COMUN] | 222.140 | 5,85 % |
| `J039` | AMIGDALITIS AGUDA, NO ESPECIFICADA | 124.254 | 3,27 % |
| `N390` | INFECCION DE VIAS URINARIAS, SITIO NO ESPECIFICADO | 123.364 | 3,25 % |
| `U072` | COVID-19, virus no identificado | 88.071 | 2,32 % |
| `J029` | FARINGITIS AGUDA, NO ESPECIFICADA | 79.145 | 2,09 % |
| `A09` | OTRAS GASTROENTERITIS Y COLITIS DE ORIGEN INFECCIOSO Y NO ESPECIFICADO | 67.999 | 1,79 % |
| `A09X` | DIARREA Y GASTROENTERITIS DE PRESUNTO ORIGEN INFECCIOSO | 66.257 | 1,75 % |
| `R51X` | CEFALEA | 55.568 | 1,46 % |
| `I10X` | HIPERTENSION ESENCIAL (PRIMARIA) | 55.320 | 1,46 % |
| `R104` | OTROS DOLORES ABDOMINALES Y LOS NO ESPECIFICADOS | 48.338 | 1,27 % |

Por letra inicial del código CIE-10: J 16,2 %, R 13,1 %, O 9,4 %, Z 8,8 %, S 8,8 %, N 7,5 %, A 6,4 %, K 5,8 %. Los códigos `U07` (COVID-19) suman 132.538 atenciones.

### Provincias y establecimientos con más atenciones

| Provincia | Filas | % |
|---|---|---|
| GUAYAS | 1.018.492 | 26,83 % |
| MANABI | 551.591 | 14,53 % |
| PICHINCHA | 442.362 | 11,65 % |
| EL ORO | 249.742 | 6,58 % |
| LOS RIOS | 248.934 | 6,56 % |
| ESMERALDAS | 178.487 | 4,70 % |
| TUNGURAHUA | 131.686 | 3,47 % |
| AZUAY | 128.390 | 3,38 % |
| SANTO DOMINGO DE LOS TSACHILAS | 112.320 | 2,96 % |
| COTOPAXI | 108.954 | 2,87 % |

| Código | Establecimiento | Provincia | Filas |
|---|---|---|---|
| 761 | CENTRO DE SALUD CISNE II | GUAYAS | 87.392 |
| 1232 | HOSPITAL GENERAL MARTIN ICAZA | LOS RIOS | 76.748 |
| 1417 | HOSPITAL GENERAL DR. VERDI CEVALLOS BALDA | MANABI | 66.620 |
| 1251 | MANTA | MANABI | 66.128 |
| 805 | MATERNO INFANTIL FRANCISCO JACOME [24H] | GUAYAS | 65.336 |
| 20848 | HOSPITAL GENERAL CALDERON | PICHINCHA | 59.497 |
| 789 | MATERNO MARTHA DE ROLDOS - 24 HD | GUAYAS | 58.689 |
| 911 | HOSPITAL PEDIATRICO FRANCISCO DE ICAZA BUSTAMANTE | GUAYAS | 55.532 |
| 495 | CENTRO DE SALUD TIPO C VELASCO IBARRA | EL ORO | 51.773 |
| 812 | MATERNO INFANTIL BASTION POPULAR [24H] | GUAYAS | 50.129 |

### Atenciones por mes

| Mes | Filas | % |
|---|---|---|
| Ene | 301.371 | 7,9 % |
| Feb | 298.507 | 7,9 % |
| Mar | 335.216 | 8,8 % |
| Abr | 293.071 | 7,7 % |
| May | 299.363 | 7,9 % |
| Jun | 316.994 | 8,4 % |
| Jul | 330.973 | 8,7 % |
| Ago | 315.822 | 8,3 % |
| Sep | 313.565 | 8,3 % |
| Oct | 318.477 | 8,4 % |
| Nov | 339.690 | 8,9 % |
| Dic | 332.726 | 8,8 % |

El mes con más atenciones es Nov (339.690) y el de menos Abr (293.071).
