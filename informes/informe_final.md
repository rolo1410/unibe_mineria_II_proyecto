# Informe final — Minería de las emergencias del MSP, 2021–2024

UNIB.E · Maestría en Big Data y Ciencia de Datos · Minería de Datos Avanzada · Proyecto final

Integrante: Rolando Casigña

## 1. Problemática

El Ministerio de Salud Pública del Ecuador atiende unas 4,6 millones de emergencias al año en más de 700 establecimientos muy distintos entre sí, desde puestos pequeños hasta hospitales de especialidad. Asignar personal, insumos y turnos con una regla única es ineficiente, y no existe una lectura integrada de cuatro preguntas que condicionan esa asignación:

1. ¿Qué tipos de establecimiento existen según la demanda que reciben?
2. ¿Cómo evoluciona el diagnóstico cuando un paciente regresa, y dónde se atasca?
3. ¿Cuándo sube y baja la demanda, y se puede anticipar?
4. ¿Dónde se concentra cada problema de salud?

**Objetivo.** Integrar cuatro técnicas de minería de datos sobre datos abiertos del Ecuador para generar conocimiento que apoye la asignación de recursos en la red de emergencias.

## 2. Datos

| Aspecto | Detalle |
|---|---|
| Fuente | Ministerio de Salud Pública, base de emergencias: <https://almacenamiento.msp.gob.ec/index.php/s/yDCA3vZfSgZZpJk> |
| Volumen | 18.353.819 atenciones en 4 archivos CSV (2021 a 2024), 3,5 GB |
| Cobertura | 741 establecimientos, 24 provincias, 183 cantones |
| Variables | 16: establecimiento y su ubicación, fecha, sexo, edad, nacionalidad, provincia de residencia, código y descripción CIE-10, condición del diagnóstico |

El conjunto supera con holgura el mínimo de 10.000 registros y tiene dimensión temporal (fecha), espacial (provincia y cantón) y de estado (condición del diagnóstico). Su principal límite es que no trae identificador de paciente.

## 3. Metodología

### 3.1 Arquitectura

Datos abiertos → capa bronze (ingesta incremental con dlt) → capa silver (limpieza) → capa golden (agregados y resultados) → PostgreSQL → Streamlit con Plotly. PostgreSQL es el almacenamiento y la consulta del tablero; DuckDB se usa como apoyo para procesar los 18,3 millones de filas en segundos.

### 3.2 Preparación y calidad de los datos

Se aplicaron 11 limpiezas sin perder filas: marcado de duplicados, edad convertida a años y grupo etario, tratamiento de edades fuera de rango, etiquetado de nulos, categoría y capítulo CIE-10, normalización de textos, columnas de fecha y tipos compactos. Hallazgos de calidad:

- 1.045.342 filas duplicadas exactas (5,7 %).
- Cuatro fechas con cargas masivas de registros (de 5 a 10 veces el volumen normal y 20 % de duplicados).
- Edad expresada en cuatro unidades y 17.290 valores fuera de rango.
- Códigos CIE en dos formatos (`A09` y `A09X`).
- En 2023, unas 600 mil atenciones codificadas como `Z00`, lo que distorsiona las series por causa de ese año.

### 3.3 Técnicas

| Técnica | Unidad y variables | Método | Indicadores de evaluación |
|---|---|---|---|
| Clustering | 265 establecimientos (99,7 % de las atenciones); 15 variables: volumen, estructura de edad, sexo, peso de seis grupos de causas, diagnósticos presuntivos, pacientes de otra provincia, atención en fin de semana y diversidad diagnóstica | K-Means con variables estandarizadas | Codo, silueta, Calinski-Harabasz, Davies-Bouldin, estabilidad entre semillas (ARI), contraste con Ward |
| Minería de procesos | Caso: episodio de un paciente aproximado (reingresos en 7 días o menos); actividad: condición del diagnóstico; tiempo: fecha de atención | Grafo de seguimiento directo, variantes, Inductive Miner (pm4py), conformidad | Aptitud, precisión, conformidad con el flujo esperado, validez del caso |
| Minería temporal | Atenciones por día y por semana: total, respiratorias, traumatismos e infecciosas | Descomposición STL, anomalías con puntuación z robusta, Holt-Winters frente a modelos de referencia | MAE, RMSE, MAPE, MASE, validación con origen móvil |
| Minería espacial | Provincias y 162 cantones; composición de la demanda por causa, diagnósticos presuntivos y edad; provincia de residencia frente a provincia de atención | Cociente de localización, matriz origen-destino, Moran global y LISA con 5 vecinos más cercanos | *I* de Moran, puntuación z, valor p con 999 permutaciones, sensibilidad al número de vecinos |

## 4. Resultados

### 4.1 Clustering: cinco tipos de establecimiento

Con 2 a 4 grupos la silueta es alta (0,44 a 0,47), pero más del 84 % de los establecimientos queda en un solo grupo. Se eligió *k* = 5, el primer valor que divide ese bloque, aceptando una silueta global de 0,20.

| Grupo | Establecimientos | % de las atenciones | Rasgo distintivo |
|---|---|---|---|
| 1. Emergencia general de alto volumen | 133 | 71,5 % | 34,7 % de diagnósticos presuntivos |
| 2. Hospitales de trauma y adultos | 93 | 25,0 % | 19,7 % de traumatismos; 3,9 % de pacientes de otra provincia |
| 3. Puestos pequeños de perfil respiratorio | 32 | 1,2 % | 77 % de causas respiratorias |
| 4. Maternidades | 5 | 2,2 % | 95 % mujeres; 78 % embarazo y parto |
| 5. Geriátricos | 2 | 0,1 % | 94 % de pacientes de 65 años o más |

Los tres grupos especializados son nítidos (silueta de 0,40 a 0,82). La división entre los grupos 1 y 2 es gradual.

### 4.2 Minería de procesos: el cuello de botella es definir el diagnóstico

- Se reconstruyeron 8,6 millones de episodios; el 95,2 % tiene una sola atención.
- Hay 412.693 episodios con reingreso y 383 variantes; cuatro variantes concentran el 85,9 %.
- De los episodios que empiezan como presuntivos y reingresan, solo el 37,9 % termina con diagnóstico definido. Cuando se define, ocurre en 2,2 días en promedio.
- El 9,9 % de los reingresos retrocede a un estado menos avanzado.
- Quedan sin resolución sobre todo los trastornos mentales (40,7 %) y los síntomas mal definidos (28,0 %).
- En el grupo 1 del clustering, el reingreso sin resolución (26,4 %) duplica al del grupo 2 (12,9 %).
- El modelo descubierto tiene aptitud 1,00 y precisión 0,98, pero es permisivo; la conformidad con el flujo esperado es del 90,2 %.

### 4.3 Minería temporal: ritmo semanal, estacionalidad y pronóstico

- El lunes es el día más cargado (índice 112) y el fin de semana baja a 88–89. Los traumatismos hacen lo contrario: su máximo es el domingo (111).
- Las respiratorias tienen picos en junio (115), diciembre (113) y enero (107).
- Los feriados reducen la demanda entre 23 % y 38 %, con rebote los días siguientes.
- Holt-Winters pronostica el total semanal con un MAPE de 3,1 % en 26 semanas de prueba (4,0 % el ingenuo estacional) y las respiratorias con 8,4 %. Con origen móvil la ventaja en el total es pequeña (5,7 % frente a 5,8 %).
- Para el primer semestre de 2025 se esperan unas 93.800 atenciones por semana.

### 4.4 Minería espacial: zonas de especialización y flujos

- Respiratorias en la Sierra centro (Tungurahua, cociente de localización 1,60), traumatismos en la Amazonía y el sur (Sucumbíos 1,71; Zamora Chinchipe 1,52), infecciosas en la Amazonía norte y la Costa.
- Los seis indicadores por cantón tienen autocorrelación espacial significativa (p ≤ 0,004). El patrón más fuerte es el de traumatismos (*I* = 0,43): 13 cantones contiguos con 26,1 % frente al 15,2 % general.
- Solo el 2,1 % de las atenciones ocurre fuera de la provincia de residencia. Santo Domingo (9,7 %) y Bolívar (9,4 %) son las excepciones; el flujo Santo Domingo → Pichincha (48.163) es el mayor del país.

### 4.5 Tablero

La aplicación `presentacion.py` integra las cuatro técnicas en 6 pestañas con 20 visualizaciones de Plotly, filtros por año, provincia, grupo, capítulo CIE-10 y serie, la interpretación de cada hallazgo y las recomendaciones. Lee de PostgreSQL.

## 5. Conclusiones

1. Las técnicas se refuerzan entre sí: el grupo de establecimientos que concentra el 71,5 % de la carga es también el que menos resuelve el diagnóstico, y ese patrón se agrupa territorialmente en la Costa.
2. El foco respiratorio de la Sierra centro aparece en tres técnicas: el clustering (puestos de la Zona 3), la minería espacial (cociente de localización y LISA) y la temporal (estacionalidad).
3. La demanda total es estable y predecible con un error cercano al 3 %; las causas específicas lo son menos.
4. La calidad del dato condiciona el análisis: sin detectar las cargas masivas y el cambio de codificación de 2023, las conclusiones temporales serían distintas.

## 6. Recomendaciones

| # | Recomendación | Evidencia |
|---|---|---|
| 1 | Reforzar laboratorio, imagen y triaje en la emergencia general de alto volumen, empezando por Guayas, Manabí y Santa Elena | 71,5 % de las atenciones y 34,7 % de presuntivos; foco espacial de 36,6 %; los presuntivos subieron a 35,7 % en 2024 |
| 2 | Agendar un control a las 72 horas para los diagnósticos presuntivos, con prioridad en salud mental y síntomas mal definidos | Solo el 37,9 % de los que reingresan termina definido; el reingreso ocurre a los 3 días |
| 3 | Programar los turnos según el día: más atención clínica de lunes a miércoles y capacidad de trauma el fin de semana | Lunes 112; fin de semana 88–89; traumatismos 111 el domingo |
| 4 | Abastecer insumos respiratorios en mayo y noviembre, con prioridad en la Zona 3 y en los puestos pequeños | Picos en junio, diciembre y enero; Tungurahua 1,60; 32 puestos con 77 % de casuística respiratoria |
| 5 | Fortalecer la capacidad de trauma en Zamora Chinchipe, Sucumbíos y Morona Santiago | *I* de Moran 0,43; 13 cantones contiguos con 26,1 % de traumatismos |
| 6 | Revisar la red de referencia de Santo Domingo y Bolívar | Salida de 9,7 % y 9,4 % frente al 2,1 % nacional |
| 7 | Incorporar el pronóstico semanal a la programación trimestral | MAPE de 3,1 % en el total y 8,4 % en respiratorias |
| 8 | Validar fechas en el registro, evitar cargas en bloque, estandarizar el código CIE y publicar un identificador anónimo de episodio | 4 fechas con cargas masivas; 5,7 % de duplicados; 600 mil atenciones `Z00` en 2023 |

## 7. Limitaciones

- **Sin identificador de paciente.** El episodio se aproxima con establecimiento, sexo, edad, nacionalidad, provincia de residencia y categoría CIE, solo en combinaciones poco frecuentes. Se estima que el 62 % de los vínculos son reingresos reales; los resultados describen patrones agregados y no se inventan eventos.
- **Sin población por territorio.** El análisis espacial mide la composición de la demanda, no la incidencia por habitante.
- **Periodo corto.** Cuatro años, con 2021 atípico por la pandemia.
- **Prácticas de registro.** Parte de los patrones puede reflejar cómo registra cada zona de salud.

## 8. Fuentes

- Ministerio de Salud Pública del Ecuador. Base de emergencias 2021–2024. <https://almacenamiento.msp.gob.ec/index.php/s/yDCA3vZfSgZZpJk>
- Runfola, D. et al. (2020). geoBoundaries: A global database of political administrative boundaries. *PLoS ONE* 15(4): e0231866. Provincias: Wikimedia Commons, CC0. Cantones: INEC y OCHA ROLAC, CC BY 3.0 IGO.
