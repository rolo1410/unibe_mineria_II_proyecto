# Informe de ingesta — `MSP_Emergencias_2024.csv`

Atenciones de emergencia del Ministerio de Salud Pública (MSP) del Ecuador, año 2024.
Las cifras se calcularon sobre la tabla `emergencias_raw` de `bronze_msp_emergencias.duckdb` después de ejecutar `ingest.py`.
El análisis exploratorio con gráficos está en [`notebooks/04_eda_emergencias_2024.ipynb`](../notebooks/04_eda_emergencias_2024.ipynb).

## Resumen

| Dato | Valor |
|---|---|
| Archivo | `MSP_Emergencias_2024.csv` |
| Tamaño | 905 MB |
| Formato | CSV, separador `;`, UTF-8, con encabezado |
| Filas cargadas | 4.776.012 |
| Columnas | 16 |
| Periodo | 2024-01-01 a 2024-12-31 (366 días con atenciones) |

## Columnas y tipos de datos

| Columna | Tipo | Descripción | Nulos | Valores distintos |
|---|---|---|---|---|
| `unicodigo` | BIGINT | Código del establecimiento | 0 | 544 |
| `establecimiento` | VARCHAR | Establecimiento de salud | 0 | 526 |
| `zona` | VARCHAR | Zona de coordinación de salud | 0 | 9 |
| `distrito` | VARCHAR | Distrito de salud | 0 | 135 |
| `provincia` | VARCHAR | Provincia del establecimiento | 0 | 24 |
| `canton` | VARCHAR | Cantón del establecimiento | 0 | 172 |
| `parroquia` | VARCHAR | Parroquia del establecimiento | 0 | 381 |
| `fecha_de_atencion` | DATE | Fecha de atención | 0 | 366 |
| `sexo` | VARCHAR | Sexo del paciente | 0 | 3 |
| `edad` | BIGINT | Edad del paciente | 0 | 120 |
| `condicion_edad` | VARCHAR | Unidad de la edad (años, meses, días, horas) | 0 | 4 |
| `nacionalidad` | VARCHAR | Nacionalidad del paciente | 30 | 2 |
| `provincia_dom` | VARCHAR | Provincia de residencia del paciente | 2.824 | 24 |
| `cie` | VARCHAR | Código CIE-10 | 0 | 8.704 |
| `diagnostico` | VARCHAR | Diagnóstico CIE-10 | 0 | 8.692 |
| `condicion_diagnostico` | VARCHAR | Condición del diagnóstico | 20.542 | 4 |

La ingesta agrega además `anio` y `archivo_origen`. Los nombres originales venían en mayúsculas y dos con tilde (`CONDICIÓN_EDAD`, `CONDICIÓN_DIAGNÓSTICO`).

## Observaciones de calidad

1. **Tipo de `edad`:** todos los valores son numéricos; la columna se lee como entera sin tratamiento.
2. **Faltantes (vacío o `NA`):** `nacionalidad` 30 (0,001 %); `provincia_dom` 2.824 (0,059 %); `condicion_diagnostico` 20.542 (0,430 %). El resto de columnas está completo.
3. **Filas duplicadas exactas:** 172.494 (3,61 %). No existe un identificador de atención, así que no se puede distinguir un error de dos pacientes con los mismos datos.
4. **Edades fuera de rango:** 37 con más de 110 años, 7 con 12 o más meses, 9 con 31 o más días y 18 con 24 o más horas.
5. **Formato del código CIE:** 290.761 filas (6,1 %) usan código de 3 caracteres y 883.923 (18,5 %) llevan `X` de relleno; un mismo diagnóstico puede aparecer con varios códigos (por ejemplo `A09` y `A09X`).
6. **Texto:** 40.090 filas con espacios dobles en `establecimiento` o `parroquia` y 2.037 con el diagnóstico en minúsculas (COVID-19).
7. **Establecimientos:** 544 códigos frente a 526 nombres; 16 nombres se repiten en códigos distintos, por lo que conviene agrupar por `unicodigo`.
8. **`NO APLICA`:** las 168.803 filas con `condicion_diagnostico = NO APLICA` son exactamente las del capítulo Z de la CIE-10 (contactos con servicios de salud).

## Perfil de los datos

### Edad

| Unidad | Filas | % | Mínimo | Máximo |
|---|---|---|---|---|
| AÑO/S | 4.598.619 | 96,29 % | 0 | 120 |
| MES/ES | 153.889 | 3,22 % | 0 | 12 |
| DIA/S | 19.467 | 0,41 % | 0 | 48 |
| HORA/S | 4.037 | 0,08 % | 0 | 24 |

Entre los pacientes con edad en años, la media es 30,0, la mediana 26 y el 50 % central está entre 14 y 43 años.

### Sexo y nacionalidad

| Sexo | Filas | % |
|---|---|---|
| MUJER | 2.827.130 | 59,19 % |
| HOMBRE | 1.948.785 | 40,80 % |
| INTERSEXUAL | 97 | 0,00 % |

| Nacionalidad | Filas | % |
|---|---|---|
| ECUATORIANO/A | 4.599.663 | 96,31 % |
| EXTRANJERO | 176.319 | 3,69 % |
| (sin dato) | 30 | 0,00 % |

### Condición del diagnóstico

| Condición | Filas | % |
|---|---|---|
| DEFINITIVO INICIAL | 2.797.738 | 58,58 % |
| PRESUNTIVO | 1.706.090 | 35,72 % |
| NO APLICA | 168.803 | 3,53 % |
| DEFINITIVO INICIAL CONFIRMADO POR LABORATORIO | 82.839 | 1,73 % |
| (sin dato) | 20.542 | 0,43 % |

### Diagnósticos más frecuentes

| CIE | Diagnóstico | Filas | % |
|---|---|---|---|
| `J00X` | RINOFARINGITIS AGUDA [RESFRIADO COMUN] | 372.513 | 7,80 % |
| `J039` | AMIGDALITIS AGUDA, NO ESPECIFICADA | 225.156 | 4,71 % |
| `N390` | INFECCION DE VIAS URINARIAS, SITIO NO ESPECIFICADO | 162.239 | 3,40 % |
| `J029` | FARINGITIS AGUDA, NO ESPECIFICADA | 142.549 | 2,98 % |
| `R104` | OTROS DOLORES ABDOMINALES Y LOS NO ESPECIFICADOS | 101.214 | 2,12 % |
| `A099` | GASTROENTERITIS Y COLITIS DE ORIGEN NO ESPECIFICADO | 99.581 | 2,09 % |
| `R509` | FIEBRE, NO ESPECIFICADA | 94.062 | 1,97 % |
| `A090` | OTRAS GASTROENTERITIS Y COLITIS DE ORIGEN INFECCIOSO | 91.387 | 1,91 % |
| `A09X` | DIARREA Y GASTROENTERITIS DE PRESUNTO ORIGEN INFECCIOSO | 89.311 | 1,87 % |
| `R51X` | CEFALEA | 72.501 | 1,52 % |

Por letra inicial del código CIE-10: J 21,1 %, R 15,1 %, O 9,5 %, S 9,2 %, A 8,8 %, N 7,1 %, K 5,4 %, M 3,8 %. Los códigos `U07` (COVID-19) suman 2.039 atenciones.

### Provincias y establecimientos con más atenciones

| Provincia | Filas | % |
|---|---|---|
| GUAYAS | 1.082.927 | 22,67 % |
| MANABI | 701.202 | 14,68 % |
| PICHINCHA | 578.413 | 12,11 % |
| EL ORO | 386.071 | 8,08 % |
| LOS RIOS | 312.557 | 6,54 % |
| AZUAY | 178.862 | 3,75 % |
| ESMERALDAS | 167.473 | 3,51 % |
| COTOPAXI | 161.655 | 3,38 % |
| TUNGURAHUA | 157.825 | 3,30 % |
| SANTO DOMINGO DE LOS TSACHILAS | 138.168 | 2,89 % |

| Código | Establecimiento | Provincia | Filas |
|---|---|---|---|
| 20848 | HOSPITAL GENERAL CALDERON | PICHINCHA | 84.146 |
| 761 | CENTRO DE SALUD CISNE II | GUAYAS | 80.440 |
| 812 | MATERNO INFANTIL BASTION POPULAR [24H] | GUAYAS | 77.941 |
| 588 | HOSPITAL BASICO SAN VICENTE DE PAUL - PASAJE | EL ORO | 68.115 |
| 101 | HOSPITAL GENERAL VICENTE CORRAL MOSCOSO | AZUAY | 67.324 |
| 1890 | HOSPITAL PROVINCIAL GENERAL DOCENTE AMBATO | TUNGURAHUA | 66.077 |
| 1417 | HOSPITAL GENERAL DR. VERDI CEVALLOS BALDA | MANABI | 64.061 |
| 1232 | HOSPITAL GENERAL MARTIN ICAZA | LOS RIOS | 62.044 |
| 49073 | HOSPITAL GENERAL MONTE SINAI | GUAYAS | 60.830 |
| 1251 | MANTA | MANABI | 55.717 |

### Atenciones por mes

| Mes | Filas | % |
|---|---|---|
| Ene | 395.237 | 8,3 % |
| Feb | 397.282 | 8,3 % |
| Mar | 413.205 | 8,7 % |
| Abr | 393.461 | 8,2 % |
| May | 424.395 | 8,9 % |
| Jun | 414.642 | 8,7 % |
| Jul | 410.010 | 8,6 % |
| Ago | 397.340 | 8,3 % |
| Sep | 383.202 | 8,0 % |
| Oct | 389.185 | 8,1 % |
| Nov | 381.057 | 8,0 % |
| Dic | 376.996 | 7,9 % |

El mes con más atenciones es May (424.395) y el de menos Dic (376.996).
