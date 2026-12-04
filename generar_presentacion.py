"""Genera ``presentacion.html``: diapositivas del proyecto para una exposición de 15 minutos.

El archivo resultante es autónomo (incluye Plotly, el logo y los datos), así que
se abre sin conexión en cualquier navegador. Los gráficos se construyen con los
resultados de la base golden y la figura LISA sale del notebook espacial.

Uso:
    uv run generar_presentacion.py
Navegación: flechas o barra espaciadora; N muestra las notas del expositor; F pantalla completa.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import io

import duckdb
import geopandas as gpd
import matplotlib
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from shapely.geometry import mapping, shape
from shapely.geometry.polygon import orient

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

import config

# Datos de la portada: editar antes de exponer
INTEGRANTES = "Integrante: Rolando Casigña"
FECHA = "Diciembre de 2026"

AZUL, AZUL_OSCURO, AMARILLO = "#00537b", "#003d5c", "#fbbb03"
PALETA = [AZUL, AMARILLO, "#2a9d8f", "#e76f51", "#7b5ea7"]
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
FUENTE_MSP = "https://almacenamiento.msp.gob.ec/index.php/s/yDCA3vZfSgZZpJk"
FUENTE_GEO = "https://www.geoboundaries.org"

con = duckdb.connect(str(config.GOLD_DUCKDB_PATH), read_only=True)


def t(nombre: str) -> pd.DataFrame:
    return con.execute(f"SELECT * FROM {nombre}").df()


def grafico(fig: go.Figure, alto: float, div_id: str | None = None) -> str:
    """Figura de Plotly como bloque HTML que ocupa el ancho disponible y ``alto`` rem."""
    fig.update_layout(template="plotly_white", autosize=True, margin=dict(l=8, r=8, t=44, b=8),
                      font=dict(size=15, family="system-ui, -apple-system, 'Segoe UI', sans-serif"),
                      title_font_size=17, legend_title_text="", paper_bgcolor="rgba(0,0,0,0)")
    html = fig.to_html(full_html=False, include_plotlyjs=False, default_height="100%", default_width="100%", div_id=div_id,
                       config={"displayModeBar": False, "responsive": True})
    return f'<div class="grafico" style="height:{alto}rem">{html}</div>'


def tabla(df: pd.DataFrame, clase: str = "") -> str:
    cabecera = "".join(f"<th>{c}</th>" for c in df.columns)
    filas = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in fila) + "</tr>" for fila in df.values)
    return f'<table class="{clase}"><thead><tr>{cabecera}</tr></thead><tbody>{filas}</tbody></table>'


def n(valor: float, dec: int = 0) -> str:
    return f"{valor:,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")


# ------------------------------------------------------------------ gráficos
# Calidad: serie diaria original con las cargas masivas
diaria = t("temporal.serie_diaria").query("serie == 'total'").sort_values("fecha")
masivas = diaria[diaria["tipo"] == "Carga masiva"]
fig = go.Figure()
fig.add_scatter(x=diaria["fecha"], y=diaria["atenciones_original"], mode="lines", line=dict(color=AZUL, width=1), name="Registros por día")
fig.add_scatter(x=masivas["fecha"], y=masivas["atenciones_original"], mode="markers+text", marker=dict(color="#e76f51", size=10),
                text=[f"{f:%d/%m/%Y}" for f in masivas["fecha"]], textposition="top center", name="Carga masiva")
fig.update_layout(title="Registros por día: cuatro fechas con 5 a 10 veces el volumen normal", showlegend=False, yaxis_title="Registros")
G_CALIDAD = grafico(fig, 27)

# Clustering
metricas = t("clustering.metricas_k").sort_values("k")
fig = go.Figure()
fig.add_bar(x=metricas["k"], y=metricas["grupo_mas_grande_pct"], name="% en el grupo más grande", marker_color="#c9d6de")
fig.add_scatter(x=metricas["k"], y=metricas["silueta"], name="Silueta", mode="lines+markers", line=dict(color=AZUL, width=3), yaxis="y2")
fig.add_vline(x=5, line_dash="dash", line_color=AMARILLO, line_width=3)
fig.update_layout(title="Silueta y concentración según el número de grupos", xaxis_title="k",
                  yaxis=dict(title="% en el grupo más grande"), yaxis2=dict(title="Silueta", overlaying="y", side="right", showgrid=False, range=[0, 0.55]),
                  legend=dict(orientation="h", y=-0.22))
G_K = grafico(fig, 26)

estab = t("clustering.establecimientos")
resumen = t("clustering.resumen")
colores = {nombre: PALETA[i] for i, nombre in enumerate(resumen["nombre_cluster"])}
fig = px.scatter(estab, x="pc1", y="pc2", color="nombre_cluster", size="atenciones_anuales", size_max=24, color_discrete_map=colores,
                 hover_name="establecimiento", hover_data={"provincia": True, "pc1": False, "pc2": False, "atenciones_anuales": ":,.0f"},
                 title="265 establecimientos en dos componentes principales", labels={"pc1": "Componente 1", "pc2": "Componente 2"})
fig.update_layout(legend=dict(orientation="h", y=-0.2, font_size=11))
G_PCA = grafico(fig, 26)

perfiles = t("clustering.perfiles")
variables = {"pct_presuntivo": "% presuntivos", "pct_respiratorio": "% respiratorias", "pct_traumatismos": "% traumatismos",
             "pct_embarazo": "% embarazo", "pct_menores_5": "% menores de 5", "pct_65_mas": "% 65 o más",
             "pct_otra_provincia": "% otra provincia", "pct_fin_de_semana": "% fin de semana"}
perfiles = perfiles[perfiles["variable"].isin(variables)].assign(variable=lambda d: d["variable"].map(variables))
orden = list(resumen["nombre_cluster"])
z = perfiles.pivot(index="nombre_cluster", columns="variable", values="z").loc[orden, list(variables.values())]
medias = perfiles.pivot(index="nombre_cluster", columns="variable", values="media").loc[orden, list(variables.values())]
fig = go.Figure(go.Heatmap(z=z.values, x=z.columns, y=[f"{i + 1}. {g}" for i, g in enumerate(orden)], colorscale="RdBu_r", zmid=0,
                           zmin=-3, zmax=3, text=medias.round(1).values, texttemplate="%{text}", showscale=False))
fig.update_layout(title="Valor medio por grupo (rojo: sobre el promedio general; azul: por debajo)", yaxis_autorange="reversed")
G_PERFIL = grafico(fig, 14)

# Procesos
ESTADOS = ["PRESUNTIVO", "DEFINITIVO INICIAL", "CONFIRMADO LABORATORIO", "DEFINITIVO CONTROL"]
pasos = t("procesos.transiciones").groupby(["origen", "destino"], as_index=False)[["frecuencia", "dias_suma"]].sum()
pasos = pasos[pasos["frecuencia"] >= 1000]
presentes = [e for e in ESTADOS if e in set(pasos["origen"]) | set(pasos["destino"])]
pos = {e: i for i, e in enumerate(presentes)}
fig = go.Figure(go.Sankey(
    node=dict(label=[f"{e} · atención n" for e in presentes] + [f"{e} · atención n+1" for e in presentes],
              color=["#e76f51", AZUL, "#2a9d8f"][: len(presentes)] * 2, pad=20, thickness=16),
    link=dict(source=pasos["origen"].map(pos), target=pasos["destino"].map(pos) + len(presentes), value=pasos["frecuencia"],
              color=["rgba(231,111,81,0.45)" if o == "PRESUNTIVO" else "rgba(0,83,123,0.28)" for o in pasos["origen"]])))
fig.update_layout(title="Flujo entre atenciones consecutivas de un mismo episodio")
G_SANKEY = grafico(fig, 25)

cap = t("procesos.por_capitulo").nlargest(10, "casos").sort_values("pct_sin_resolucion")
cap["capitulo"] = cap["cie_capitulo"] + " · " + cap["cie_capitulo_nombre"].str.slice(0, 30)
fig = px.bar(cap, x="pct_sin_resolucion", y="capitulo", orientation="h", color_discrete_sequence=["#e76f51"], text_auto=".1f",
             title="Reingresos que empiezan y terminan en presuntivo (%)", labels={"pct_sin_resolucion": "", "capitulo": ""})
G_CUELLO = grafico(fig, 25)

# Temporal
series = t("temporal.series").set_index("serie")["nombre"]
patron = t("temporal.patron_semanal")
orden_series = ["total", "respiratorias", "infecciosas", "traumatismos"]
patron["nombre"] = patron["serie"].map(lambda x: series[x].split(" (")[0])
fig = px.bar(patron, x="dia", y="indice", color="nombre", barmode="group",
             category_orders={"dia": DIAS, "nombre": [series[x].split(" (")[0] for x in orden_series]},
             color_discrete_sequence=[AZUL, "#2a9d8f", "#8d99ae", AMARILLO],
             title="Índice por día de la semana (100 = promedio)", labels={"dia": "", "indice": ""})
fig.add_hline(y=100, line_color="gray", line_width=1)
fig.update_yaxes(range=[80, 116]); fig.update_layout(legend=dict(orientation="h", y=-0.15))
G_SEMANA = grafico(fig, 26)

est = t("temporal.estacionalidad_mensual").pivot(index="serie", columns="mes", values="indice")[MESES].rename(index=series)
fig = go.Figure(go.Heatmap(z=est.values, x=MESES, y=[s.split(" (")[0] for s in est.index], colorscale="RdBu_r", zmid=100, zmin=80, zmax=120,
                           text=est.round(0).values, texttemplate="%{text}", showscale=False))
fig.update_layout(title="Índice estacional por mes (100 = promedio del año)<br><sup>Rojo: mes por encima del promedio de su año · Azul: por debajo · Blanco: en el promedio</sup>")
G_MESES = grafico(fig, 26)

desc = t("temporal.descomposicion").query("serie == 'total'").sort_values("semana")
prueba = t("temporal.prueba").query("serie == 'total'").sort_values("semana")
futuro = t("temporal.pronostico").query("serie == 'total'").sort_values("semana")
hw = prueba[prueba["modelo"] == "Holt-Winters"]
visto = desc[(desc["semana"] >= "2023-01-01") & (desc["semana"] < prueba["semana"].min())]
fig = go.Figure()
fig.add_vrect(x0=prueba["semana"].min(), x1=prueba["semana"].max(), fillcolor="rgba(0,83,123,0.08)", line_width=0)
fig.add_vrect(x0=futuro["semana"].min(), x1=futuro["semana"].max(), fillcolor="rgba(251,187,3,0.12)", line_width=0)
fig.add_scatter(x=visto["semana"], y=visto["observado"], mode="lines", name="Atenciones reales", line=dict(color="#8d99ae", width=2))
fig.add_scatter(x=hw["semana"], y=hw["real"], mode="lines", name="Atenciones reales", line=dict(color="#1d2b33", width=3), showlegend=False)
fig.add_scatter(x=hw["semana"], y=hw["pronostico"], mode="lines", name="Lo que predijo el modelo", line=dict(color="#e76f51", width=3, dash="dash"))
fig.add_scatter(x=futuro["semana"], y=futuro["limite_superior"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip")
fig.add_scatter(x=futuro["semana"], y=futuro["limite_inferior"], mode="lines", line=dict(width=0), fill="tonexty",
                fillcolor="rgba(251,187,3,0.30)", name="Margen de error esperado", hoverinfo="skip")
fig.add_scatter(x=futuro["semana"], y=futuro["pronostico"], mode="lines", name="Pronóstico 2025", line=dict(color=AMARILLO, width=4))
tope = max(desc["observado"].max(), futuro["limite_superior"].max()) * 1.04
for x, texto in [(visto["semana"].iloc[len(visto) // 2], "<b>1. Aprende</b><br>hasta junio de 2024"),
                 (hw["semana"].iloc[len(hw) // 2], "<b>2. Prueba</b><br>26 semanas"),
                 (futuro["semana"].iloc[len(futuro) // 2], "<b>3. Pronostica</b><br>ene–jun 2025")]:
    fig.add_annotation(x=x, y=tope, text=texto, showarrow=False, yanchor="top", font=dict(size=13, color=AZUL_OSCURO))
fig.update_yaxes(title="Atenciones por semana", range=[62000, tope])
fig.update_layout(title="Atenciones por semana en todo el país", legend=dict(orientation="h", y=-0.12))
G_PRONOSTICO = grafico(fig, 29)
met = t("temporal.metricas")
met_total = met[met["serie"] == series["total"]].sort_values("mape").set_index("modelo")
MAE_HW = met_total.loc["Holt-Winters", "mae"]
DESCRIPCION = {"Holt-Winters": "Nivel reciente más el patrón que se repite cada año",
               "Ingenuo estacional": "Repite la misma semana del año anterior",
               "STL + ARIMA": "Separa tendencia y estacionalidad",
               "Ingenuo": "Repite la última semana"}
T_METRICAS = tabla(pd.DataFrame({"Modelo": [f"<b>{m}</b>" for m in met_total.index],
                                 "Qué hace": [DESCRIPCION[m] for m in met_total.index],
                                 "Error (MAPE)": [f"{n(v, 1)}&nbsp;%" for v in met_total["mape"]]}), "compacta ajustada")

# Espacial
prov = t("espacial.provincias")
geo = json.loads((config.BASE_DIR / "mineria" / "geo" / "ecuador_ADM1.geojson").read_text(encoding="utf-8"))
for elemento in geo["features"]:  # Plotly necesita los anillos exteriores en sentido horario
    g = shape(elemento["geometry"])
    g = orient(g, -1.0) if g.geom_type == "Polygon" else type(g)([orient(parte, -1.0) for parte in g.geoms])
    elemento["geometry"] = mapping(g)
fig = px.choropleth(prov[prov["provincia"] != "GALAPAGOS"], geojson=geo, locations="shapeid", featureidkey="properties.shapeID", color="pct_salida",
                    color_continuous_scale="Blues", hover_name="provincia", hover_data={"shapeid": False, "pct_salida": ":.1f"},
                    title="% de residentes atendidos en otra provincia (Galápagos: 0,8 %)", labels={"pct_salida": "%"})
fig.update_geos(fitbounds="locations", visible=False)
fig.update_traces(marker_line_color="white", marker_line_width=0.6)
fig.update_layout(coloraxis_colorbar=dict(thickness=12, len=0.6))
G_MAPA = grafico(fig, 25)

fl = t("espacial.flujos").query("origen != destino").groupby(["origen", "destino"], as_index=False)["atenciones"].sum().nlargest(8, "atenciones")
fl["flujo"] = fl["origen"].str.title().str.replace("De Los Tsachilas", "") + " → " + fl["destino"].str.title().str.replace("De Los Tsachilas", "")
fig = px.bar(fl.iloc[::-1], x="atenciones", y="flujo", orientation="h", color_discrete_sequence=[AZUL],
             title="Mayores flujos de pacientes entre provincias, 2021–2024", labels={"atenciones": "Atenciones", "flujo": ""})
G_FLUJOS = grafico(fig, 25)

moran = t("espacial.moran").sort_values("i", ascending=False)
T_MORAN = tabla(pd.DataFrame({"Indicador por cantón": moran["variable"], "I de Moran": [n(v, 2) for v in moran["i"]],
                              "z": [n(v, 1) for v in moran["z"]], "p": [n(v, 3) for v in moran["p"]]}), "compacta ajustada")

# Mapas LISA por cantón (traumatismos y respiratorias)
GEO_DIR = config.BASE_DIR / "mineria" / "geo"
COLORES_LISA = {"Alto-alto": "#d7191c", "Bajo-bajo": "#2c7bb6", "Alto-bajo": "#fdae61", "Bajo-alto": "#abd9e9",
                "No significativo": "#dfe5e8"}
cantones_geo = gpd.read_file(GEO_DIR / "ecuador_ADM2.geojson")[["shapeID", "geometry"]].rename(columns={"shapeID": "shapeid"})
provincias_geo = gpd.read_file(GEO_DIR / "ecuador_ADM1.geojson")
provincias_geo = provincias_geo[provincias_geo["shapeName"] != "Galápagos"]
lisa = cantones_geo.merge(t("espacial.cantones"), on="shapeid")
continente = cantones_geo[cantones_geo.intersects(provincias_geo.union_all())]
figura, ejes = plt.subplots(1, 2, figsize=(11, 6.2))
for eje, (columna, titulo) in zip(ejes, [("lisa_pct_traumatismos", "% traumatismos"), ("lisa_pct_respiratorias", "% respiratorias")]):
    continente.plot(ax=eje, color="white", edgecolor="#c9d1d6", linewidth=0.3)
    for tipo, color in COLORES_LISA.items():
        seleccion = lisa[lisa[columna] == tipo]
        if len(seleccion):
            seleccion.plot(ax=eje, color=color, edgecolor="white", linewidth=0.3)
    provincias_geo.boundary.plot(ax=eje, color="#3d4d57", linewidth=0.6)
    eje.set_title(titulo, fontsize=15, color=AZUL_OSCURO, fontweight="bold")
    eje.axis("off")
    eje.legend(handles=[Patch(color=c, label=f"{k} ({(lisa[columna] == k).sum()})") for k, c in COLORES_LISA.items()],
               fontsize=10, loc="lower left", frameon=False)
figura.tight_layout()
memoria = io.BytesIO()
figura.savefig(memoria, format="png", dpi=150, bbox_inches="tight", facecolor="white")
IMG_LISA = base64.b64encode(memoria.getvalue()).decode()

T_GRUPOS = tabla(pd.DataFrame({
    "Grupo": [f"{int(c)}. {g}" for c, g in zip(resumen["cluster"], resumen["nombre_cluster"])],
    "Establ.": resumen["establecimientos"].astype(int),
    "% atenc.": [n(v, 1) for v in resumen["pct_atenciones"]],
    "Qué lo distingue": ["34,7 % de diagnósticos presuntivos; unas 22.800 atenciones al año",
                         "19,7 % de traumatismos; 3,9 % de pacientes de otra provincia",
                         "77 % respiratorias; 24 % menores de 5 años; casi sin fin de semana",
                         "95 % mujeres; 78 % embarazo y parto",
                         "94 % de 65 años o más"],
    "Qué implica": ["Prioridad para triaje y apoyo diagnóstico", "Capacidad de trauma e imagen; papel de referencia",
                    "Abastecer antes de la temporada respiratoria", "Planificación obstétrica propia",
                    "Atención geriátrica especializada"]}), "compacta ajustada")

LOGO = base64.b64encode((config.BASE_DIR / "assets" / "logo_unibe_blanco.png").read_bytes()).decode()


# ------------------------------------------------------------------ gráficos añadidos
# Arquitectura interactiva: cada etapa es un nodo; al hacer clic se muestra su detalle
ETAPAS = [
    dict(capa="Origen", nombre="4 CSV del MSP", color="#6b7c86", texto="#ffffff", script="data/",
         entrada="Portal de datos abiertos del Ministerio de Salud Pública.",
         proceso=["Un archivo por año, de 2021 a 2024", "Separador punto y coma, UTF-8, con encabezado", "16 columnas iguales en los cuatro archivos"],
         salida="3,5 GB en texto plano: 18.353.819 filas."),
    dict(capa="Bronze", nombre="Ingesta", color="#b0763c", texto="#ffffff", script="ingest.py",
         entrada="Los cuatro CSV de la carpeta data/.",
         proceso=["Carga con dlt (data load tool) sobre DuckDB", "Incremental: recuerda nombre, tamaño y fecha de cada archivo y no lo reprocesa",
                  "Fija los tipos de datos y trata el texto NA como nulo"],
         salida="bronze_msp_emergencias.duckdb · tabla emergencias_raw. 25 segundos."),
    dict(capa="Silver", nombre="Limpieza", color="#8d99ae", texto="#ffffff", script="clean_and_rich.py",
         entrada="La tabla cruda de la capa bronze, sin modificarla.",
         proceso=["11 limpiezas: duplicados, edad en años, nulos, textos, códigos CIE", "Agrega 12 columnas derivadas (capítulo CIE, grupo etario, mes…)",
                  "No pierde filas: 18.353.819 de entrada y de salida"],
         salida="silver_msp_emergencias.duckdb · tabla emergencias_cleaned, 28 columnas. 25 segundos."),
    dict(capa="Golden", nombre="Minería", color="#fbbb03", texto="#003d5c", script="golden.py + 4 notebooks",
         entrada="La tabla limpia de la capa silver.",
         proceso=["Clustering con scikit-learn", "Minería de procesos con pm4py", "Minería temporal con statsmodels y espacial con geopandas"],
         salida="golden_msp_emergencias.duckdb · 34 tablas en 5 esquemas: general, clustering, procesos, temporal y espacial."),
    dict(capa="Almacén", nombre="PostgreSQL", color="#00537b", texto="#ffffff", script="cargar_postgres.py",
         entrada="Las bases silver y golden.",
         proceso=["Genera el script de creación de tablas", "Carga los datos y crea los índices", "Verifica que cada tabla tenga las mismas filas que el origen"],
         salida="Base msp_emergencias: 6 esquemas y 35 tablas, incluida la de 18,3 millones de atenciones."),
    dict(capa="Decisión", nombre="Tablero", color="#003d5c", texto="#ffffff", script="presentacion.py",
         entrada="Las tablas del tablero en PostgreSQL (DuckDB como respaldo).",
         proceso=["Streamlit con Plotly", "6 pestañas y 20 visualizaciones", "Filtros por año, provincia, grupo, capítulo CIE-10 y serie"],
         salida="Hallazgos interpretados y 8 recomendaciones con su evidencia."),
]
fig = go.Figure()
fig.add_scatter(x=list(range(len(ETAPAS))), y=[0] * len(ETAPAS), mode="markers+text",
                marker=dict(symbol="square", size=120, color=[e["color"] for e in ETAPAS],
                            line=dict(color="#e76f51", width=[6] + [0] * (len(ETAPAS) - 1))),
                text=[f"<b>{e['capa'].upper()}</b><br>{e['nombre']}" for e in ETAPAS],
                textfont=dict(color=[e["texto"] for e in ETAPAS], size=15),
                hovertext=[f"<b>{e['capa']}</b> · {e['script']}<br>Clic para ver el detalle" for e in ETAPAS], hoverinfo="text")
for i in range(len(ETAPAS) - 1):
    fig.add_annotation(x=i + 0.66, y=0, ax=i + 0.36, ay=0, xref="x", yref="y", axref="x", ayref="y",
                       showarrow=True, arrowhead=2, arrowsize=1.3, arrowwidth=3, arrowcolor=AZUL)
fig.update_xaxes(visible=False, range=[-0.55, len(ETAPAS) - 0.45], fixedrange=True)
fig.update_yaxes(visible=False, range=[-1, 1], fixedrange=True)
fig.update_layout(showlegend=False, dragmode=False, hovermode="closest", plot_bgcolor="rgba(0,0,0,0)")
G_FLUJO = grafico(fig, 11, div_id="flujo").replace("'t': 44", "'t': 4")

# Análisis descriptivo: registros y tamaño por archivo, valores únicos por columna
bronze = duckdb.connect(str(config.BRONZE_DUCKDB_PATH), read_only=True)
COLUMNAS = ["unicodigo", "establecimiento", "zona", "distrito", "provincia", "canton", "parroquia", "fecha_de_atencion", "sexo",
            "edad", "condicion_edad", "nacionalidad", "provincia_dom", "cie", "diagnostico", "condicion_diagnostico"]
fila = bronze.execute("SELECT " + ", ".join(f"count(DISTINCT {c})" for c in COLUMNAS) + ", "
                      + ", ".join(f"count(*) - count({c})" for c in COLUMNAS) + f" FROM {config.TABLA_RAW}").fetchall()[0]
UNICOS = dict(zip(COLUMNAS, fila[:16])); NULOS = dict(zip(COLUMNAS, fila[16:]))
archivos = bronze.execute(f"SELECT archivo_origen, anio, count(*) FROM {config.TABLA_RAW} GROUP BY ALL ORDER BY 1").fetchall()
TOTAL = sum(a[2] for a in archivos)
tam = {a[0]: (config.DATA_DIR / a[0]).stat().st_size / 1e6 if (config.DATA_DIR / a[0]).exists() else float("nan") for a in archivos}
T_ARCHIVOS = tabla(pd.DataFrame({
    "Archivo": [str(a[1]) for a in archivos] + ["Total"],
    "Registros": [n(a[2]) for a in archivos] + [n(TOTAL)],
    "% del total": [f"{n(100 * a[2] / TOTAL, 1)} %" for a in archivos] + ["100 %"],
    "Tamaño (MB)": [n(tam[a[0]]) for a in archivos] + [n(sum(tam.values()))]}), "compacta total")
MB_BRONZE = config.BRONZE_DUCKDB_PATH.stat().st_size / 1e6
u = pd.Series(UNICOS).sort_values()
fig = go.Figure(go.Bar(x=u.values, y=u.index, orientation="h", marker_color=AZUL, text=[n(v) for v in u.values],
                       textposition="outside", cliponaxis=False))
fig.update_xaxes(type="log", title="Valores únicos (escala logarítmica)", range=[0, 4.6])
fig.update_layout(title=f"Valores únicos por columna en los {n(TOTAL)} registros")
G_UNICOS = grafico(fig, 31)
MAX_NULOS = max(NULOS, key=NULOS.get)

# Minería de procesos: ejemplo ilustrativo de cómo se arma un episodio
fig = go.Figure()
ejemplo = pd.DataFrame({"fecha": pd.to_datetime(["2023-03-03", "2023-03-05", "2023-04-20"]),
                        "estado": ["PRESUNTIVO", "DEFINITIVO INICIAL", "PRESUNTIVO"], "color": ["#e76f51", AZUL, "#e76f51"]})
fig.add_shape(type="rect", x0="2023-02-28", x1="2023-03-10", y0=-0.6, y1=0.6, fillcolor="rgba(0,83,123,0.10)", line_width=0)
fig.add_shape(type="rect", x0="2023-04-15", x1="2023-04-25", y0=-0.6, y1=0.6, fillcolor="rgba(0,83,123,0.10)", line_width=0)
fig.add_scatter(x=ejemplo["fecha"], y=[0, 0, 0], mode="markers+text", marker=dict(size=20, color=ejemplo["color"]),
                text=ejemplo["estado"], textposition=["bottom center", "top center", "bottom center"], textfont_size=12, hoverinfo="skip")
fig.add_annotation(x="2023-03-05", y=0.82, text="<b>Episodio 1</b>: 2 atenciones, 2 días", showarrow=False, font_size=13)
fig.add_annotation(x="2023-04-20", y=0.82, text="<b>Episodio 2</b>: 1 atención", showarrow=False, font_size=13)
fig.add_annotation(x="2023-03-28", y=0, text="46 días: más de 7,<br>es otro episodio", showarrow=False, font=dict(size=12, color="#5a6b75"))
fig.update_yaxes(visible=False, range=[-1, 1.05], fixedrange=True)
fig.update_xaxes(range=["2023-02-24", "2023-04-30"], tickformat="%d %b", fixedrange=True)
fig.update_layout(title="Ejemplo ilustrativo: tres atenciones de un mismo «paciente aproximado»", showlegend=False)
G_EJEMPLO = grafico(fig, 12.5)

inter = t("procesos.intervalos").sort_values("intervalo")
fondo = inter.loc[inter["intervalo"] > 30, "pares"].mean()
fig = go.Figure(go.Bar(x=inter["intervalo"], y=inter["pares"], marker_color=[AZUL if d <= 7 else "#c9d6de" for d in inter["intervalo"]]))
fig.add_hline(y=fondo, line_dash="dash", line_color="#e76f51",
              annotation_text="Nivel de coincidencias al azar", annotation_position="top right", annotation_font_color="#e76f51")
fig.update_layout(title="Datos reales: días entre dos atenciones de la misma combinación", xaxis_title="Días", yaxis_title="Pares")
G_INTERVALOS = grafico(fig, 14)

# Grafo de seguimiento directo real, generado por pm4py en el notebook de procesos
ruta_dfg = config.BASE_DIR / "mineria" / "figuras" / "dfg_frecuencia.png"
IMG_DFG = (f'<img class="figura dfg" src="data:image/png;base64,{base64.b64encode(ruta_dfg.read_bytes()).decode()}" alt="Grafo de seguimiento directo">'
           if ruta_dfg.exists() else '<p class="chico">(El grafo requiere Graphviz; ejecutar el notebook de procesos para generarlo.)</p>')
MAX_ANUAL = estab["atenciones_anuales"].max()


# Sexo y edad: pirámide de atenciones y causas por grupo de edad (tabla limpia de la capa silver)
silver = duckdb.connect(str(config.SILVER_DUCKDB_PATH), read_only=True)
LIMPIA = config.TABLA_LIMPIA
GRUPOS_EDAD = ["MENOR DE 1", "1 A 4", "5 A 9", "10 A 14", "15 A 19", "20 A 39", "40 A 64", "65 Y MAS"]
ETIQ_EDAD = ["Menor de 1", "1 a 4", "5 a 9", "10 a 14", "15 a 19", "20 a 39", "40 a 64", "65 o más"]
se = silver.execute(f"""SELECT grupo_etario::VARCHAR AS grupo, sexo::VARCHAR AS sexo, count(*) AS atenciones FROM {LIMPIA}
                        WHERE sexo IN ('MUJER', 'HOMBRE') AND grupo_etario <> 'SIN DATO' GROUP BY ALL""").df()
piramide = se.pivot(index="grupo", columns="sexo", values="atenciones").loc[GRUPOS_EDAD]
PCT_MUJER_GRUPO = 100 * piramide["MUJER"] / piramide.sum(axis=1)
PCT_GRUPO = 100 * piramide.sum(axis=1) / piramide.values.sum()
fig = go.Figure()
fig.add_bar(y=ETIQ_EDAD, x=-piramide["HOMBRE"].values, orientation="h", name="Hombres", marker_color=AMARILLO,
            customdata=piramide["HOMBRE"].values, hovertemplate="%{y}: %{customdata:,} hombres<extra></extra>")
fig.add_bar(y=ETIQ_EDAD, x=piramide["MUJER"].values, orientation="h", name="Mujeres", marker_color=AZUL,
            text=[f"{v:.0f} % mujeres" for v in PCT_MUJER_GRUPO], textposition="outside", cliponaxis=False,
            hovertemplate="%{y}: %{x:,} mujeres<extra></extra>")
marcas = [-2_000_000, -1_000_000, 0, 1_000_000, 2_000_000, 3_000_000, 4_000_000]
fig.update_xaxes(tickvals=marcas, ticktext=[f"{abs(v) / 1e6:.0f} M" for v in marcas], range=[-2_400_000, 5_900_000], title="Atenciones")
fig.update_layout(title="Atenciones por grupo de edad y sexo, 2021–2024", barmode="relative", bargap=0.18,
                  legend=dict(orientation="h", y=-0.16))
G_PIRAMIDE = grafico(fig, 25)

CAUSAS_EDAD = {"X": "Respiratorias", "I": "Infecciosas", "XVIII": "Síntomas", "XIX": "Traumatismos", "XV": "Embarazo",
               "XIV": "Genitourinarias", "XI": "Digestivas", "IX": "Circulatorias"}
ce = silver.execute(f"""SELECT grupo_etario::VARCHAR AS grupo, cie_capitulo::VARCHAR AS capitulo, count(*) AS atenciones FROM {LIMPIA}
                        WHERE cie_capitulo <> 'XXI' AND grupo_etario <> 'SIN DATO' GROUP BY ALL""").df()
ce["pct"] = 100 * ce["atenciones"] / ce.groupby("grupo")["atenciones"].transform("sum")
calor = (ce[ce["capitulo"].isin(CAUSAS_EDAD)].pivot(index="grupo", columns="capitulo", values="pct")
         .loc[GRUPOS_EDAD, list(CAUSAS_EDAD)].fillna(0))
fig = go.Figure(go.Heatmap(z=calor.values, x=list(CAUSAS_EDAD.values()), y=ETIQ_EDAD, colorscale="Blues", zmin=0, zmax=50,
                           text=calor.round(0).values, texttemplate="%{text:.0f}", showscale=False))
fig.update_layout(title="Qué causa pesa más en cada edad (% de las atenciones del grupo)<br><sup>Azul más oscuro: mayor peso · sin códigos Z</sup>",
                  yaxis_autorange="reversed")
G_CAUSA_EDAD = grafico(fig, 25)

sx = silver.execute(f"""
    SELECT 100 * avg((sexo = 'MUJER')::INT) AS mujeres,
           median(edad_anios) FILTER (WHERE sexo = 'MUJER') AS mediana_mujer,
           median(edad_anios) FILTER (WHERE sexo = 'HOMBRE') AS mediana_hombre,
           100 * avg((sexo = 'MUJER')::INT) FILTER (WHERE cie_capitulo NOT IN ('XV', 'XXI')) AS mujeres_sin_embarazo,
           100 * avg((cie_capitulo = 'XV')::INT) FILTER (WHERE sexo = 'MUJER' AND edad_anios >= 15 AND edad_anios < 40 AND cie_capitulo <> 'XXI') AS embarazo_15_39,
           100 * avg((cie_capitulo = 'XIX')::INT) FILTER (WHERE sexo = 'HOMBRE' AND cie_capitulo <> 'XXI') AS trauma_hombre,
           100 * avg((cie_capitulo = 'XIX')::INT) FILTER (WHERE sexo = 'MUJER' AND cie_capitulo <> 'XXI') AS trauma_mujer
    FROM {LIMPIA}""").df().iloc[0]

# ------------------------------------------------------------------ diapositivas
# Cada diapositiva: (sección, título, contenido HTML, notas del expositor, minutos)
D = []

D.append(("portada", "", f"""
<div class="portada">
  <img class="logo-portada" src="data:image/png;base64,{LOGO}" alt="UNIB.E">
  <div class="sobre">Maestría en Big Data y Ciencia de Datos · Minería de Datos Avanzada</div>
  <h1>Emergencias del Ministerio de Salud Pública del Ecuador</h1>
  <div class="bajada">Qué llega, dónde, cuándo y cómo se resuelve: minería de 18,3 millones de atenciones, 2021–2024</div>
  <div class="pie-portada">Proyecto final · Advanced Data Mining Challenge<br>{INTEGRANTES}<br>{FECHA}</div>
</div>""", "Presentar al grupo y el tema. Adelantar que se aplican cuatro técnicas y un tablero.", 0.4))

D.append(("1 · Problemática", "Planificar la emergencia con una regla única no funciona", """
<div class="dos">
  <div>
    <p class="grande">El MSP atiende unas <b>4,6 millones de emergencias al año</b> en más de 700 establecimientos muy distintos entre sí.</p>
    <p>Hoy no hay una lectura integrada de cuatro preguntas que deciden cómo se asignan personal, insumos y turnos:</p>
    <ul class="preguntas">
      <li><b>¿Qué tipos de establecimiento existen</b> según la demanda que reciben?</li>
      <li><b>¿Cómo evoluciona el diagnóstico</b> cuando un paciente regresa?</li>
      <li><b>¿Cuándo sube y baja la demanda</b>, y se puede anticipar?</li>
      <li><b>¿Dónde se concentra</b> cada problema de salud?</li>
    </ul>
  </div>
  <div class="tarjeta-azul">
    <div class="etiqueta">Objetivo</div>
    <p>Integrar cuatro técnicas de minería de datos sobre datos abiertos del Ecuador para generar conocimiento que apoye la asignación de recursos en la red de emergencias.</p>
    <div class="etiqueta">A quién le sirve</div>
    <p>Coordinaciones zonales y direcciones de hospitales del MSP.</p>
  </div>
</div>""", "Una frase por pregunta: cada una se responde con una técnica.", 0.6))

D.append(("2 · Datos", "Fuente pública, 18,3 millones de registros", f"""
<div class="cifras">
  <div><b>18.353.819</b><span>atenciones de emergencia</span></div>
  <div><b>4</b><span>años: 2021 a 2024</span></div>
  <div><b>741</b><span>establecimientos</span></div>
  <div><b>16</b><span>variables originales</span></div>
</div>
<div class="dos estrecha">
  <div>
    <h3>Variables disponibles</h3>
    <table class="compacta">
      <tr><td><b>Establecimiento</b></td><td>código, nombre, zona, distrito, provincia, cantón, parroquia</td></tr>
      <tr><td><b>Atención</b></td><td>fecha de atención</td></tr>
      <tr><td><b>Paciente</b></td><td>sexo, edad y unidad de edad, nacionalidad, provincia de residencia</td></tr>
      <tr><td><b>Diagnóstico</b></td><td>código CIE-10, descripción, condición (presuntivo, definitivo…)</td></tr>
    </table>
  </div>
  <div>
    <h3>Por qué este conjunto</h3>
    <ul>
      <li>Tiene dimensión <b>temporal</b> (fecha), <b>espacial</b> (provincia y cantón) y de <b>estado</b> (condición del diagnóstico).</li>
      <li><b>Límite:</b> no trae identificador de paciente; el caso de la minería de procesos se aproxima y se valida.</li>
    </ul>
    <p class="fuente">Fuente: Ministerio de Salud Pública, base de emergencias.<br><a href="{FUENTE_MSP}">{FUENTE_MSP}</a></p>
  </div>
</div>""", "Mencionar el límite del identificador desde ya: se retoma en procesos.", 0.6))

D.append(("3 · Arquitectura", "De los datos abiertos a la decisión", f"""
<p class="pista">Haz clic en cada etapa para ver qué entra, qué se hace y qué sale.</p>
{G_FLUJO}
<div id="detalle-etapa" class="detalle"></div>""", "Recorrer las etapas con clic. Recalcar: PostgreSQL es el almacén de consulta; DuckDB solo acelera el procesamiento.", 0.7))

D.append(("3 · Proceso KDD", "El proyecto como proceso de descubrimiento de conocimiento (KDD)", """
<p class="intro"><b>KDD</b> (<i>Knowledge Discovery in Databases</i>) es el proceso completo para convertir datos en conocimiento útil.
La minería de datos es solo una de sus cinco etapas.</p>
<div class="kdd">
  <div><span>1</span><b>Selección</b><i>Elegir los datos relevantes para el problema</i>
    <p>4 CSV de emergencias del MSP, 2021–2024</p><code>ingest.py</code></div>
  <div><span>2</span><b>Preprocesamiento</b><i>Limpiar nulos, duplicados y errores</i>
    <p>11 limpiezas; corrección de las cargas masivas</p><code>clean_and_rich.py</code></div>
  <div><span>3</span><b>Transformación</b><i>Dar a los datos la forma que pide cada técnica</i>
    <p>Edad en años, capítulo CIE-10, perfil por establecimiento, registro de eventos, series semanales</p><code>golden.py + notebooks</code></div>
  <div class="central"><span>4</span><b>Minería de datos</b><i>Aplicar algoritmos para encontrar patrones</i>
    <p>K-Means, minería de procesos, Holt-Winters, Moran y LISA</p><code>mineria/</code></div>
  <div><span>5</span><b>Interpretación y evaluación</b><i>Validar los patrones y volverlos conocimiento</i>
    <p>Silueta, aptitud, MAPE, valor p; tablero y 8 recomendaciones</p><code>presentacion.py</code></div>
</div>
<div class="dos lecturas">
  <div class="nota-pie"><b>Es iterativo, no lineal.</b> La minería temporal (etapa 4) descubrió cuatro fechas con cargas masivas de registros;
  hubo que volver a corregir los datos (etapa 2) antes de modelar.</div>
  <div class="nota-pie"><b>El esfuerzo está antes de modelar.</b> De las etapas 1 a 3 depende que los patrones sean reales y no artefactos del dato:
  por eso el proyecto separa las capas bronze, silver y golden.</div>
</div>
<p class="referencia">Fayyad, U., Piatetsky-Shapiro, G. y Smyth, P. (1996). From data mining to knowledge discovery in databases. <i>AI Magazine</i>, 17(3), 37–54.</p>""",
          "Una frase por etapa. Subrayar que la minería es la etapa 4 y que el proceso obligó a volver atrás una vez.", 0.6))

D.append(("4 · Análisis descriptivo", "Qué contienen los datos antes de modelar", f"""
<div class="dos">
  <div>
    <h3>Registros y tamaño por archivo</h3>
    {T_ARCHIVOS}
    <p class="chico">El tamaño es solo una referencia: los {n(sum(tam.values()))} MB en CSV ocupan {n(MB_BRONZE)} MB una vez cargados en DuckDB.</p>
    <h3>Observaciones</h3>
    <ul class="apretada">
      <li>Los cuatro archivos tienen las <b>mismas 16 columnas</b>; 2021 es el año con menos registros.</li>
      <li><b>Pocas categorías</b> en las variables del paciente: sexo ({UNICOS["sexo"]}), nacionalidad ({UNICOS["nacionalidad"]}), unidad de edad ({UNICOS["condicion_edad"]}) y condición del diagnóstico ({UNICOS["condicion_diagnostico"]}).</li>
      <li><b>Mucha variedad</b> en el diagnóstico ({n(UNICOS["cie"])} códigos CIE) y en el lugar: {n(UNICOS["unicodigo"])} establecimientos con {n(UNICOS["establecimiento"])} nombres (hay nombres repetidos).</li>
      <li>La fecha cubre <b>{n(UNICOS["fecha_de_atencion"])} días</b>: todos los del periodo, sin vacíos.</li>
      <li><b>Casi sin nulos</b>: solo 5 columnas los tienen y el máximo es {n(100 * NULOS[MAX_NULOS] / TOTAL, 2)} % (condición del diagnóstico).</li>
    </ul>
  </div>
  <div>{G_UNICOS}</div>
</div>""", "Mensaje: los registros son atenciones con pocas variables y casi todas categóricas; la variedad está en el diagnóstico y el establecimiento.", 0.7))

D.append(("4 · Análisis descriptivo", "Quién llega a emergencias: sexo y edad", f"""
<div class="dos">
  <div>{G_PIRAMIDE}</div>
  <div>{G_CAUSA_EDAD}</div>
</div>
<div class="dos lecturas">
  <div class="nota-pie"><b>Sexo.</b> El {n(sx["mujeres"], 1)} % de las atenciones son de mujeres, pero la diferencia aparece solo desde los 15 años:
  antes, niñas y niños se atienden casi por igual. Entre los 15 y los 39 años el {n(sx["embarazo_15_39"], 0)} % de las atenciones de mujeres es por embarazo y parto;
  sin esas causas, las mujeres son el {n(sx["mujeres_sin_embarazo"], 1)} %. Los traumatismos pesan {n(sx["trauma_hombre"], 1)} % en hombres y {n(sx["trauma_mujer"], 1)} % en mujeres.</div>
  <div class="nota-pie"><b>Edad.</b> El grupo de 20 a 39 años concentra el {n(PCT_GRUPO["20 A 39"], 1)} % de las atenciones y los menores de 5 años, el {n(PCT_GRUPO["MENOR DE 1"] + PCT_GRUPO["1 A 4"], 1)} %.
  La causa cambia con la edad: las respiratorias son la mitad de las atenciones de los menores de 5 años y bajan a cerca del 14 % en adultos;
  las circulatorias casi no existen antes de los 40 y llegan al {n(calor.loc["65 Y MAS", "IX"], 0)} % en los mayores de 65.</div>
</div>""", "Dos ideas: la mayoría femenina se explica por la demanda obstétrica, y cada edad trae un problema distinto. Esto justifica usar edad y sexo como variables del clustering.", 0.6))

D.append(("5 · Calidad de datos", "Limpieza documentada y hallazgos de calidad", f"""
<div class="dos ancho-izq">
  <div>{G_CALIDAD}</div>
  <div>
    <h3>Lo que se encontró</h3>
    <ul>
      <li><b>Cuatro cargas masivas</b> con fecha por defecto y 20 % de duplicados.</li>
      <li><b>1.045.342 filas duplicadas</b> exactas (5,7 %): se marcan, no se borran.</li>
      <li><b>Edad en cuatro unidades</b> y 17.290 valores fuera de rango.</li>
      <li><b>Códigos CIE en dos formatos</b> (<code>A09</code> y <code>A09X</code>).</li>
      <li>En 2023, unas 600 mil atenciones codificadas como <code>Z00</code>.</li>
    </ul>
    <h3>Lo que se hizo</h3>
    <p>11 limpiezas sin perder filas: edad en años y grupo etario, categoría y capítulo CIE-10, textos normalizados, nulos etiquetados, tipos compactos.</p>
  </div>
</div>""", "El gráfico muestra los cuatro picos: sin corregirlos, el análisis temporal sería falso.", 0.6))

D.append(("6 · Clustering", "Por qué agrupar establecimientos y cómo se hizo", f"""
<div class="dos">
  <div>
    <h3>Por qué la unidad es el establecimiento</h3>
    <ul>
      <li>Cada registro es <b>una atención</b> con pocas variables y casi todas categóricas: agrupar atenciones solo reproduciría combinaciones evidentes (sexo, edad, diagnóstico).</li>
      <li>Las decisiones de personal, insumos y horarios <b>se toman por establecimiento</b>.</li>
      <li>El análisis descriptivo mostró {n(UNICOS["unicodigo"])} establecimientos muy desiguales: desde menos de 1.000 atenciones en cuatro años hasta unas {n(round(MAX_ANUAL, -3))} al año.</li>
      <li>Al resumir las atenciones de cada uno se obtiene su <b>perfil de demanda</b>, que sí es comparable.</li>
    </ul>
    <h3>El modelo: K-Means</h3>
    <p>Ubica <i>k</i> centros y asigna cada establecimiento al más cercano, de modo que los miembros de un grupo se parezcan entre sí lo más posible.
    Se eligió porque cada grupo queda descrito por un <b>perfil promedio</b> fácil de interpretar. Se contrastó con el clustering jerárquico de Ward.</p>
  </div>
  <div>
    <h3>Cómo se aplicó</h3>
    <ol class="pasos">
      <li><b>Agregar</b><span>18,3 millones de atenciones → un renglón por establecimiento (sin códigos Z).</span></li>
      <li><b>Filtrar</b><span>Al menos 1.000 atenciones: quedan 265, con el 99,7 % de las atenciones.</span></li>
      <li><b>Describir</b><span>15 variables: volumen, edad, sexo, seis grupos de causas, presuntivos, pacientes de otra provincia, fin de semana y diversidad diagnóstica.</span></li>
      <li><b>Estandarizar</b><span>Media 0 y desviación 1, para que todas las variables pesen igual.</span></li>
      <li><b>Modelar</b><span>K-Means con <i>k</i> de 2 a 10 y 50 inicios distintos por cada valor.</span></li>
      <li><b>Evaluar</b><span>Codo, silueta, Calinski-Harabasz, Davies-Bouldin y estabilidad entre semillas.</span></li>
      <li><b>Interpretar</b><span>Perfil y nombre de cada grupo; relación con las otras técnicas.</span></li>
    </ol>
  </div>
</div>""", "Responder de entrada la pregunta: por qué establecimientos y no atenciones.", 0.8))

D.append(("6 · Clustering", "¿Cuántos grupos? La evidencia para elegir k = 5", f"""
<div class="dos">
  <div>{G_K}</div>
  <div>{G_PCA}</div>
</div>
<div class="dos lecturas">
  <div class="nota-pie"><b>Cómo leerlo.</b> Las barras dicen qué porcentaje de los establecimientos cae en el grupo más grande; la línea es la silueta,
  que mide qué tan separados están los grupos (más alta es mejor). La línea punteada marca el valor elegido.</div>
  <div class="nota-pie"><b>Cómo leerlo.</b> Cada punto es un establecimiento y su tamaño, las atenciones por año. Dos puntos cercanos tienen un perfil de demanda parecido.</div>
</div>
<div class="nota-pie"><b>Decisión: k = 5.</b> Con 2 a 4 grupos la silueta es alta (0,44–0,47), pero más del 84 % de los establecimientos queda en un solo grupo: no sirve para decidir.
k = 5 es el primer valor que divide ese bloque en dos perfiles. El costo es una silueta global de 0,20 y una coincidencia moderada con el método de Ward (ARI 0,68).</div>""",
          "Explicar por qué no se elige el máximo de silueta: no sería accionable.", 0.8))

D.append(("6 · Clustering", "Cinco perfiles con necesidades distintas", f"""
{T_GRUPOS}
{G_PERFIL}
<div class="nota-pie"><b>Cómo leer el mapa de calor.</b> Cada fila es un grupo y cada columna, una variable. El número es el valor medio del grupo (en %);
el color indica cuánto se aleja del promedio de todos los establecimientos: rojo, por encima; azul, por debajo.
<b>Solidez.</b> Los tres grupos especializados son nítidos (silueta de 0,40 a 0,82); la frontera entre los grupos 1 y 2 es gradual.</div>""",
          "Idea central: el grupo 1 concentra el 71,5 % de la carga y resuelve menos el diagnóstico.", 0.8))

D.append(("7 · Minería de procesos", "Cómo se arma el registro de eventos sin identificador de paciente", f"""
<div class="dos">
  <div>
    <p class="intro">Hace falta saber <b>qué pasó</b> (actividad), <b>cuándo</b> (tiempo) y <b>a quién</b> (caso). Los datos traen las dos primeras; el caso se reconstruye.</p>
    <table class="compacta ajustada">
      <tr><td><b>Actividad</b></td><td>Estado del diagnóstico: presuntivo, definitivo inicial, confirmado por laboratorio o definitivo control</td></tr>
      <tr><td><b>Tiempo</b></td><td>Fecha de atención</td></tr>
      <tr><td><b>Caso</b></td><td>Episodio de un «paciente aproximado»</td></tr>
    </table>
    <ol class="pasos chicos">
      <li><b>Eventos</b><span>Atenciones con diagnóstico, sin repetidos del mismo día: 15,8 millones.</span></li>
      <li><b>Paciente aproximado</b><span>Mismo establecimiento, sexo, edad, nacionalidad, provincia de residencia y categoría CIE.</span></li>
      <li><b>Solo combinaciones poco frecuentes</b><span>6 días o menos de atención al año: 9,1 millones de eventos.</span></li>
      <li><b>Episodio</b><span>Atenciones separadas por 7 días o menos: 8,6 millones de episodios, 412.693 con reingreso.</span></li>
    </ol>
    <p class="aviso apretado"><b>No se inventan eventos:</b> cada uno es un registro real; se aproxima a qué episodio pertenece.</p>
  </div>
  <div>
    {G_EJEMPLO}
    {G_INTERVALOS}
    <p class="chico"><b>Validación.</b> Si fueran personas distintas, todos los intervalos serían igual de frecuentes. El exceso de 1 a 7 días sobre la línea roja son reingresos reales: se estima el <b>62 %</b> de los vínculos.</p>
  </div>
</div>""", "Usar el ejemplo de arriba para explicar el episodio y el histograma para mostrar que la aproximación tiene sustento.", 0.9))

D.append(("7 · Minería de procesos", "Qué modelos se usaron y cómo se aplicaron", f"""
<div class="dos ancho-izq grafo">
  <div>{IMG_DFG}
    <p class="chico centro">Grafo real generado con pm4py sobre los 412.693 episodios con reingreso.</p></div>
  <div>
    <h3>Cómo leer el grafo</h3>
    <ul class="lectura">
      <li><b>Círculo</b>: inicio. <b>Cuadrado</b>: fin. <b>Caja</b>: estado. <b>Flecha</b>: cuántas veces un estado sigue a otro.</li>
      <li><b>Inicio.</b> 259.936 episodios empiezan definidos y 145.716 presuntivos (35 %).</li>
      <li><b>Al regresar, se repite el estado.</b> Definitivo → definitivo: 254.988. Presuntivo → presuntivo: <b class="rojo">100.831</b>.</li>
      <li><b>Pocos avanzan.</b> Presuntivo → definitivo: <b class="rojo">57.506</b>; 35.506 retroceden.</li>
      <li><b>Fin.</b> 121.715 episodios terminan presuntivos.</li>
    </ul>
    <p class="aviso apretado"><b>Cuello de botella:</b> quien regresa presuntivo suele seguir presuntivo.</p>
  </div>
</div>
<table class="compacta modelos">
  <thead><tr><th>Modelo o técnica</th><th>Qué hace</th><th>Cómo se aplicó</th><th>Resultado</th></tr></thead>
  <tr><td><b>Grafo de seguimiento directo (DFG)</b></td><td>Cuenta qué estado sigue a cuál dentro de cada episodio</td><td>Sobre los 412.693 episodios con reingreso (880.689 eventos)</td><td>El flujo real, sin suponer un orden</td></tr>
  <tr><td><b>Análisis de variantes</b></td><td>Agrupa los episodios que tienen la misma secuencia</td><td>Se cuentan y ordenan por frecuencia</td><td>383 variantes; 4 explican el 85,9 %</td></tr>
  <tr><td><b>Análisis de tiempos</b></td><td>Mide los días entre atenciones consecutivas</td><td>Media y mediana por cada transición</td><td>Reingreso a los 3 días; definición en 2,2</td></tr>
  <tr><td><b>Inductive Miner</b></td><td>Descubre un modelo (red de Petri) que resume el proceso</td><td>Umbral de ruido 0,2 para descartar lo poco frecuente</td><td>Modelo permisivo: no hay un orden obligatorio</td></tr>
  <tr><td><b>Repetición de fichas</b></td><td>Evalúa cuánto del registro reproduce el modelo</td><td>Muestra aleatoria de 30.000 episodios</td><td>Aptitud 1,00; precisión 0,98</td></tr>
  <tr><td><b>Conformidad</b></td><td>Compara con el flujo esperado: el diagnóstico avanza o se mantiene</td><td>Regla aplicada a cada episodio</td><td>90,2 % conforme; 9,9 % retrocede</td></tr>
</table>""", "Leer el grafo de izquierda a derecha con la guía; el lazo de PRESUNTIVO (100.831) frente a la flecha hacia DEFINITIVO (57.506) es el cuello de botella.", 0.8))

D.append(("7 · Minería de procesos", "El cuello de botella es definir el diagnóstico", f"""
<div class="dos">
  <div>{G_SANKEY}</div>
  <div>{G_CUELLO}</div>
</div>
<div class="nota-pie">De los episodios que empiezan presuntivos y reingresan, <b>solo el 37,9 % termina con diagnóstico definido</b>.
Cuando se define, es rápido (2,2 días; un tercio el mismo día). El 9,9 % de los reingresos retrocede de estado.
Modelo de Inductive Miner: aptitud 1,00 y precisión 0,98, pero permisivo; conformidad con el flujo esperado: 90,2 %.</div>""",
          "Leer el Sankey: la franja naranja de presuntivo a presuntivo es el problema.", 0.8))

D.append(("8 · Minería temporal", "La demanda tiene ritmo semanal y estacional", f"""
<div class="dos">
  <div>{G_SEMANA}</div>
  <div>{G_MESES}</div>
</div>
<div class="nota-pie"><b>Semana:</b> el lunes es el día más cargado (112) y el fin de semana cae a 88–89; respiratorias e infecciosas siguen ese mismo patrón, y solo los traumatismos hacen lo contrario (111 el domingo).
<b>Año:</b> las respiratorias tienen picos en junio, diciembre y enero. <b>Feriados:</b> la demanda cae entre 23 % y 38 % y rebota después.</div>""",
          "Dos mensajes: lunes fuerte, trauma en fin de semana.", 0.7))

D.append(("8 · Minería temporal", "¿Se puede anticipar la demanda? Sí, con 3 % de error", f"""
<div class="dos ancho-izq">
  <div>{G_PRONOSTICO}</div>
  <div>
    <h3>Cómo se sabe si un pronóstico es bueno</h3>
    <p class="intro">Se le oculta al modelo el último semestre de 2024, se le pide predecirlo y se compara con lo que ocurrió (zona azul).</p>
    <div class="cifras chicas dos-cifras">
      <div><b>3,1 %</b><span>de error promedio</span></div>
      <div><b>{n(round(MAE_HW, -2))}</b><span>atenciones de diferencia por semana, sobre unas 88.000</span></div>
    </div>
    <h3>Se compararon cuatro modelos</h3>
    {T_METRICAS}
    <p class="aviso apretado"><b>Para qué sirve.</b> En el primer semestre de 2025 se esperan unas <b>93.800 atenciones por semana</b>, con el pico en la primera semana de enero.</p>
  </div>
</div>""", "Contar los tres pasos del gráfico: aprende, se pone a prueba, pronostica. El error de 3 % es sobre semanas que el modelo no vio.", 0.7))

D.append(("9 · Minería espacial", "Los problemas de salud forman zonas, no puntos aislados", f"""
<div class="dos ancho-izq">
  <div><img class="figura" src="data:image/png;base64,{IMG_LISA}" alt="Mapas LISA por cantón">
    <p class="chico"><b>Cómo leer los mapas.</b> Rojo: valor alto rodeado de vecinos altos (foco). Azul: valor bajo rodeado de bajos (zona fría).
    Gris: sin patrón significativo. Blanco: sin datos suficientes.</p>
    <div class="nota-pie"><b>Resultado.</b> Traumatismos: 13 cantones contiguos de Zamora Chinchipe, Sucumbíos y Morona Santiago con 26,1 % frente al 15,2 % general.
    Respiratorias: foco de 7 cantones en Tungurahua y Cotopaxi (42,5 %).</div></div>
  <div>
    <h3>¿Qué es la autocorrelación espacial?</h3>
    <p class="intro">Es la tendencia de los lugares cercanos a parecerse. Si los cantones con muchos traumatismos están juntos,
    el problema <b>forma una zona</b> y conviene atenderlo como región.</p>
    <p class="intro">Se mide con el <b>índice I de Moran</b>: cerca de 0, valores repartidos al azar; cerca de 1, agrupados.
    Un valor <i>p</i> menor que 0,05 indica que no es casualidad.</p>
    {T_MORAN}
    <p class="chico">162 cantones; cada uno se compara con sus 5 vecinos más cercanos; 999 permutaciones.</p>
  </div>
</div>
<p class="referencia"><b>Límites geográficos (geojson):</b> geoBoundaries, versión gbOpen (Runfola et al., 2020, <i>PLoS ONE</i> 15(4): e0231866).
Provincias: Wikimedia Commons, CC0. Cantones: INEC y OCHA ROLAC, CC BY 3.0 IGO. <a href="{FUENTE_GEO}">{FUENTE_GEO}</a></p>""",
          "Explicar la idea con una frase: los vecinos se parecen. Rojo es foco, azul es zona fría.", 0.8))

D.append(("9 · Minería espacial", "La emergencia se resuelve cerca de casa, con dos excepciones", f"""
<div class="dos">
  <div>{G_MAPA}</div>
  <div>{G_FLUJOS}</div>
</div>
<div class="nota-pie">Solo el <b>2,1 %</b> de las atenciones ocurre fuera de la provincia de residencia. <b>Santo Domingo (9,7 %) y Bolívar (9,4 %)</b>
son las excepciones: el flujo Santo Domingo → Pichincha (48.163) duplica al siguiente.
Cociente de localización: respiratorias en Tungurahua (1,60), traumatismos en Sucumbíos (1,71).</div>""",
          "Pasar el cursor sobre el mapa para ver cada provincia.", 0.6))

D.append(("10 · Tablero", "Un tablero que integra las cuatro técnicas", """
<div class="dos">
  <div>
    <h3>Streamlit + Plotly sobre PostgreSQL</h3>
    <table class="compacta">
      <tr><td><b>Resumen</b></td><td>Demanda por mes y causa, 10 diagnósticos principales, edad y sexo</td></tr>
      <tr><td><b>Clustering</b></td><td>Mapa de establecimientos, elección de k, perfil de los grupos</td></tr>
      <tr><td><b>Procesos</b></td><td>Flujo de estados, tiempos, variantes, cuellos de botella</td></tr>
      <tr><td><b>Temporal</b></td><td>Serie y anomalías, patrón semanal, estacionalidad, pronóstico</td></tr>
      <tr><td><b>Espacial</b></td><td>Mapa provincial, agrupamientos por cantón, flujos</td></tr>
      <tr><td><b>Recomendaciones</b></td><td>8 acciones, cada una con su evidencia</td></tr>
    </table>
  </div>
  <div>
    <div class="cifras chicas">
      <div><b>20</b><span>visualizaciones</span></div>
      <div><b>6</b><span>pestañas</span></div>
      <div><b>5</b><span>filtros</span></div>
    </div>
    <ul>
      <li><b>Filtros:</b> año, provincia, grupo, capítulo CIE-10 y serie.</li>
      <li>Cada pestaña cierra con la <b>interpretación</b> del hallazgo.</li>
      <li>Indica en pantalla de qué fuente lee.</li>
    </ul>
    <div class="comando">uv run streamlit run presentacion.py</div>
    <p class="chico">Demostración en vivo a continuación.</p>
  </div>
</div>""", "Aquí va la demostración: mostrar un filtro por provincia y la pestaña de procesos.", 1.2))

D.append(("11 · Recomendaciones", "Ocho decisiones sustentadas en los resultados", """
<div class="recos">
  <div><b>1 · Apoyo diagnóstico en el grupo de alto volumen</b><span>71,5 % de las atenciones y 34,7 % de presuntivos (el doble que el grupo 2).</span></div>
  <div><b>2 · Control a las 72 horas para presuntivos</b><span>Solo el 37,9 % de los que reingresan termina definido; el reingreso ocurre a los 3 días.</span></div>
  <div><b>3 · Turnos según el día</b><span>Lunes 112 y fin de semana 88; traumatismos 111 el domingo.</span></div>
  <div><b>4 · Plan estacional respiratorio</b><span>Picos en junio, diciembre y enero; prioridad en la Zona 3 (Tungurahua, LQ 1,60).</span></div>
  <div><b>5 · Capacidad de trauma en la Amazonía y el sur</b><span>13 cantones contiguos con 26,1 % de traumatismos (I de Moran 0,43).</span></div>
  <div><b>6 · Red de referencia de Santo Domingo y Bolívar</b><span>9,7 % y 9,4 % de salida frente al 2,1 % nacional.</span></div>
  <div><b>7 · Planificar con el pronóstico semanal</b><span>Error de 3,1 %; unas 93.800 atenciones semanales en el primer semestre de 2025.</span></div>
  <div><b>8 · Mejorar el registro en la fuente</b><span>Validar fechas, evitar cargas en bloque y publicar un identificador anónimo de episodio.</span></div>
</div>""", "Elegir tres para comentar: 1, 2 y 5.", 0.9))

D.append(("12 · Cierre", "Conclusiones y límites", f"""
<div class="dos">
  <div>
    <h3>Conclusiones</h3>
    <ul>
      <li>Las técnicas se refuerzan: el grupo que concentra la carga (clustering) es el que menos resuelve el diagnóstico (procesos), y eso se agrupa en la Costa (espacial).</li>
      <li>El foco respiratorio de la Sierra centro aparece en tres técnicas a la vez.</li>
      <li>La demanda total es estable y predecible; las causas específicas lo son menos.</li>
      <li>La calidad del dato condiciona el análisis: sin detectar las cargas masivas y el cambio de codificación de 2023, las conclusiones serían distintas.</li>
    </ul>
  </div>
  <div>
    <h3>Límites</h3>
    <ul>
      <li>Sin identificador de paciente, los episodios son aproximados.</li>
      <li>Sin población por territorio, se mide composición de la demanda y no incidencia.</li>
      <li>Cuatro años, con 2021 atípico por la pandemia.</li>
    </ul>
    <h3>Fuentes</h3>
    <p class="fuente"><b>Datos:</b> Ministerio de Salud Pública del Ecuador, base de emergencias 2021–2024.<br><a href="{FUENTE_MSP}">{FUENTE_MSP}</a></p>
    <p class="fuente"><b>Límites geográficos:</b> geoBoundaries (Runfola et al., 2020). Provincias: Wikimedia Commons, CC0. Cantones: INEC y OCHA, CC BY 3.0 IGO.<br><a href="{FUENTE_GEO}">{FUENTE_GEO}</a></p>
  </div>
</div>
<div class="gracias">Gracias · ¿Preguntas?</div>""", "Cerrar con la idea de que las cuatro técnicas cuentan una sola historia.", 0.4))
# ------------------------------------------------------------------ plantilla
CSS = """
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:#0b2230;font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;color:#1d2b33}
#escena{position:absolute;inset:0;margin:auto;aspect-ratio:16/9;max-width:100vw;max-height:100vh;height:100vh;background:#fff;overflow:hidden}
@media (max-aspect-ratio:16/9){#escena{height:auto;width:100vw}}
.diapositiva{position:absolute;inset:0;display:flex;flex-direction:column;visibility:hidden;background:#fff}
.diapositiva.activa{visibility:visible}
.barra{background:linear-gradient(90deg,__OSC__,__AZUL__);color:#fff;padding:.9rem 2.2rem .8rem;display:flex;justify-content:space-between;align-items:center;border-bottom:.3rem solid __AMA__}
.barra .seccion{color:__AMA__;font-size:.78rem;letter-spacing:.09em;text-transform:uppercase;font-weight:600}
.barra h2{margin:.1rem 0 0;font-size:1.72rem;font-weight:700;line-height:1.15}
.barra img{height:2.6rem}
.cuerpo{flex:1;padding:1.1rem 2.2rem .4rem;display:flex;flex-direction:column;gap:.8rem;min-height:0;font-size:1.22rem;line-height:1.42;justify-content:center}
.pie{display:flex;justify-content:space-between;padding:.35rem 2.2rem .5rem;font-size:.8rem;color:#6b7c86}
h3{margin:.1rem 0 .45rem;color:__AZUL__;font-size:1.32rem}
p{margin:.2rem 0 .55rem} ul{margin:.2rem 0 .5rem;padding-left:1.15rem} li{margin-bottom:.38rem}
a{color:__AZUL__;word-break:break-all}
code{background:#eef3f6;padding:.05rem .3rem;border-radius:.2rem;font-size:.9em}
.dos{display:grid;grid-template-columns:1fr 1fr;gap:1.6rem;align-items:start;min-height:0}
.dos.ancho-izq{grid-template-columns:1.55fr 1fr}
.tres{display:grid;grid-template-columns:repeat(3,1fr);gap:1.1rem}
.grande{font-size:1.6rem;line-height:1.35}
.preguntas li{font-size:1.3rem;margin-bottom:.7rem}
.tarjeta{background:#f4f8fb;border-top:.25rem solid __AZUL__;border-radius:.4rem;padding:1.2rem 1.3rem}
.tarjeta p{font-size:1.1rem;margin:0}
.tarjeta-azul{background:__AZUL__;color:#fff;border-radius:.6rem;padding:1.5rem 1.7rem;font-size:1.3rem}
.tarjeta-azul .etiqueta{color:__AMA__;font-size:.8rem;letter-spacing:.09em;text-transform:uppercase;font-weight:700;margin-top:.5rem}
.cifras{display:grid;grid-template-columns:repeat(4,1fr);gap:1rem}
.cifras div{background:#f4f8fb;border-left:.35rem solid __AMA__;border-radius:.3rem;padding:.9rem 1.2rem}
.cifras b{display:block;font-size:2.6rem;color:__AZUL__;line-height:1.1}
.cifras span{font-size:1.05rem;color:#4a5b65}
.cifras.chicas{grid-template-columns:repeat(3,1fr);margin:.6rem 0}.cifras.chicas b{font-size:1.9rem}
table{border-collapse:collapse;width:100%;font-size:1.05rem}
th{background:__AZUL__;color:#fff;text-align:left;padding:.36rem .6rem;font-weight:600}
td{padding:.34rem .6rem;border-bottom:1px solid #dbe5ea;vertical-align:top}
.grafico{width:100%}.grafico>div{height:100%}
.figura{width:100%;max-height:22rem;object-fit:contain}
.nota-pie{background:#f4f8fb;border-left:.35rem solid __AMA__;padding:.55rem .9rem;border-radius:.25rem;font-size:1.1rem}
.aviso{background:#fff7dc;border-left:.35rem solid __AMA__;padding:.5rem .8rem;border-radius:.25rem;font-size:1.1rem;margin-top:.7rem}
.chico{font-size:.98rem;color:#5a6b75}.fuente{font-size:1rem}
.flujo{display:flex;align-items:stretch;gap:.35rem;margin:1.4rem 0 2rem}
.paso{flex:1;background:#f4f8fb;border-radius:.45rem;padding:1.2rem .6rem;text-align:center;border-top:.3rem solid #8d99ae;display:flex;flex-direction:column;gap:.2rem}
.paso span{font-size:.8rem;letter-spacing:.08em;text-transform:uppercase;color:#5a6b75;font-weight:700}
.paso b{font-size:1.12rem;color:__OSC__}.paso small{font-size:.9rem;color:#4a5b65}
.paso.bronce{border-color:#b0763c}.paso.plata{border-color:#9aa7b0}.paso.oro{border-color:__AMA__}
.paso.pg{background:__AZUL__;border-color:__AMA__}.paso.pg b,.paso.pg small{color:#fff}.paso.pg span{color:__AMA__}
.flecha{align-self:center;color:__AZUL__;font-size:1.4rem;font-weight:700}
.recos{display:grid;grid-template-columns:1fr 1fr;gap:1rem 1.4rem;margin-top:.6rem}
.recos div{background:#f4f8fb;border-left:.35rem solid __AZUL__;border-radius:.3rem;padding:.9rem 1.1rem}
.recos b{display:block;color:__OSC__;font-size:1.25rem}.recos span{font-size:1.08rem;color:#3d4d57}
.comando{background:__OSC__;color:#fff;font-family:ui-monospace,Menlo,monospace;padding:.7rem 1rem;border-radius:.35rem;font-size:1.1rem;margin:.6rem 0 .3rem}
.gracias{margin-top:auto;text-align:center;color:__AZUL__;font-size:1.5rem;font-weight:700}
.portada{position:absolute;inset:0;background:linear-gradient(135deg,__OSC__ 0%,__AZUL__ 70%);color:#fff;padding:3.2rem 4rem;display:flex;flex-direction:column;justify-content:center}
.portada::after{content:"";position:absolute;left:0;right:0;bottom:0;height:.7rem;background:__AMA__}
.logo-portada{position:absolute;top:2.4rem;right:3rem;height:5.2rem}
.portada .sobre{color:__AMA__;letter-spacing:.1em;text-transform:uppercase;font-size:.95rem;font-weight:600}
.portada h1{font-size:3.3rem;line-height:1.08;margin:.8rem 0 1rem;max-width:52rem}
.portada .bajada{font-size:1.35rem;color:#d6e6ee;max-width:46rem;line-height:1.35}
.pie-portada{position:absolute;bottom:2.2rem;left:4rem;font-size:.98rem;color:#d6e6ee;line-height:1.5}
.pista{color:__AZUL__;font-weight:600;margin:0}
.detalle{background:#f4f8fb;border-top:.3rem solid __AMA__;border-radius:.4rem;padding:1rem 1.4rem;min-height:15rem}
.detalle .cab{display:flex;align-items:baseline;gap:1rem;margin-bottom:.6rem}
.detalle .cab span{color:#fff;font-weight:700;font-size:.85rem;letter-spacing:.08em;text-transform:uppercase;padding:.2rem .7rem;border-radius:1rem}
.detalle .cab b{font-size:1.45rem;color:__OSC__}
.detalle .cuerpo3{display:grid;grid-template-columns:1fr 1.5fr 1.2fr;gap:1.6rem}
.detalle h3{font-size:1.05rem;text-transform:uppercase;letter-spacing:.06em}
.detalle p,.detalle li{font-size:1.12rem}
#flujo .nsewdrag{cursor:pointer}
ol.pasos{list-style:none;counter-reset:paso;padding:0;margin:.2rem 0}
ol.pasos li{counter-increment:paso;display:grid;grid-template-columns:2.6rem 8.6rem 1fr;align-items:start;gap:.2rem .6rem;padding:.42rem 0;border-bottom:1px solid #dbe5ea;margin:0}
ol.pasos li::before{content:counter(paso);background:__AZUL__;color:#fff;font-weight:700;width:2rem;height:2rem;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:1rem}
ol.pasos b{color:__OSC__}ol.pasos span{font-size:1.02rem}
ol.pasos.chicos li{grid-template-columns:2.4rem 1fr;padding:.3rem 0}ol.pasos.chicos b{grid-column:2}ol.pasos.chicos span{grid-column:2;font-size:.98rem}
ol.pasos.chicos li::before{grid-row:1 / span 2}
ul.apretada li{margin-bottom:.3rem;font-size:1.08rem}
table.total tr:last-child td{font-weight:700;border-top:2px solid __AZUL__}
.lecturas .nota-pie{font-size:1rem;border-left-color:__AZUL__}
.centro{text-align:center}
table.ajustada{font-size:.95rem}table.ajustada td{padding:.26rem .6rem}table.ajustada td:first-child{white-space:nowrap}
.grafico{flex-shrink:0}
.referencia{font-size:.84rem;color:#5a6b75;margin:0}
.cifras.dos-cifras{grid-template-columns:1fr 1.6fr}.cifras.dos-cifras span{font-size:.95rem}
.figura.dfg{max-height:14rem;display:block;margin:0 auto}
.grafo{align-items:center}
ul.lectura{margin:0}ul.lectura li{font-size:.98rem;margin-bottom:.22rem}.rojo{color:#c8502f}
.grafo h3{font-size:1.15rem}
table.modelos{font-size:.88rem}table.modelos td{padding:.16rem .6rem}
.intro{font-size:1.08rem}.aviso.apretado{margin-top:.3rem;font-size:1rem;padding:.4rem .8rem}
ol.pasos.chicos span{font-size:.94rem}
.kdd{display:grid;grid-template-columns:repeat(5,1fr);gap:.7rem;margin:.3rem 0}
.kdd>div{background:#f4f8fb;border-top:.35rem solid __AZUL__;border-radius:.4rem;padding:.8rem .9rem 1rem;position:relative;display:flex;flex-direction:column;gap:.35rem}
.kdd>div:not(:last-child)::after{content:"→";position:absolute;right:-.72rem;top:42%;color:__AZUL__;font-weight:700;font-size:1.4rem;z-index:2}
.kdd span{background:__AZUL__;color:#fff;font-weight:700;width:2rem;height:2rem;border-radius:50%;display:flex;align-items:center;justify-content:center}
.kdd b{color:__OSC__;font-size:1.18rem;line-height:1.2}.kdd i{font-size:.95rem;color:#4a5b65;font-style:normal}
.kdd p{font-size:1rem;margin:.2rem 0 0;font-weight:600}.kdd code{font-size:.82rem;align-self:flex-start;margin-top:auto}
.kdd .central{background:__AZUL__;border-top-color:__AMA__}.kdd .central b,.kdd .central p{color:#fff}.kdd .central i{color:#d6e6ee}
.kdd .central span{background:__AMA__;color:__OSC__}
#progreso{position:fixed;left:0;bottom:0;height:4px;background:__AMA__;transition:width .25s;z-index:5}
#notas{position:fixed;left:50%;transform:translateX(-50%);bottom:14px;max-width:70vw;background:rgba(0,0,0,.86);color:#fff;padding:10px 16px;border-radius:8px;font-size:15px;display:none;z-index:6}
#notas.visible{display:block}
.nav{position:fixed;top:0;bottom:0;width:7vw;z-index:4;cursor:pointer}.nav.ant{left:0}.nav.sig{right:0}
@media print{html,body{background:#fff;height:auto}#escena{position:static;max-height:none;height:auto;width:100%}
 .diapositiva{position:relative;opacity:1;aspect-ratio:16/9;page-break-after:always}.nav,#progreso,#notas{display:none}}
""".replace("__AZUL__", AZUL).replace("__OSC__", AZUL_OSCURO).replace("__AMA__", AMARILLO)

JS = """
const dias = [...document.querySelectorAll('.diapositiva')], escena = document.getElementById('escena');
let actual = Math.min(Math.max(parseInt(location.hash.slice(1)) || 1, 1), dias.length) - 1;
function escala(){ document.documentElement.style.fontSize = (escena.clientWidth / 80) + 'px';
  dias[actual].querySelectorAll('.js-plotly-plot').forEach(g => Plotly.Plots.resize(g)); }
function ir(i){ actual = Math.min(Math.max(i, 0), dias.length - 1);
  dias.forEach((d, k) => d.classList.toggle('activa', k === actual));
  document.getElementById('progreso').style.width = (100 * (actual + 1) / dias.length) + '%';
  document.getElementById('notas').textContent = dias[actual].dataset.notas;
  history.replaceState(null, '', '#' + (actual + 1)); escala(); if (window.ajustarFlujo) ajustarFlujo(); }
document.addEventListener('keydown', e => {
  if (['ArrowRight', 'PageDown', ' ', 'Enter'].includes(e.key)) { e.preventDefault(); ir(actual + 1); }
  else if (['ArrowLeft', 'PageUp', 'Backspace'].includes(e.key)) { e.preventDefault(); ir(actual - 1); }
  else if (e.key === 'Home') ir(0); else if (e.key === 'End') ir(dias.length - 1);
  else if (e.key.toLowerCase() === 'n') document.getElementById('notas').classList.toggle('visible');
  else if (e.key.toLowerCase() === 'f') (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()); });
document.querySelector('.nav.ant').onclick = () => ir(actual - 1);
document.querySelector('.nav.sig').onclick = () => ir(actual + 1);
window.addEventListener('resize', escala);
window.addEventListener('load', () => ir(actual));
ir(actual);
"""
JS += r'''
const ETAPAS = __ETAPAS__;
function etapa(i){ const e = ETAPAS[i];
  document.getElementById('detalle-etapa').innerHTML =
    `<div class="cab"><span style="background:${e.color};color:${e.texto}">${e.capa}</span><b>${e.nombre}</b><code>${e.script}</code></div>
     <div class="cuerpo3"><div><h3>Entrada</h3><p>${e.entrada}</p></div>
     <div><h3>Qué se hace</h3><ul>${e.proceso.map(p => `<li>${p}</li>`).join('')}</ul></div>
     <div><h3>Salida</h3><p>${e.salida}</p></div></div>`;
  Plotly.restyle('flujo', {'marker.line.width': [ETAPAS.map((_, k) => k === i ? 6 : 0)]}); }
function ajustarFlujo(){ const g = document.getElementById('flujo');
  if (g && g.clientWidth) Plotly.restyle(g, {'marker.size': Math.min(g.clientWidth / 7.6, g.clientHeight * 0.86),
                                              'textfont.size': Math.max(10, g.clientWidth / 82)}); }
window.addEventListener('load', () => { const g = document.getElementById('flujo');
  g.on('plotly_click', ev => etapa(ev.points[0].pointNumber)); etapa(0); ajustarFlujo(); });
window.addEventListener('resize', ajustarFlujo);
'''.replace("__ETAPAS__", json.dumps(ETAPAS, ensure_ascii=False))

partes, acumulado = [], 0.0
for i, (seccion, titulo, contenido, notas, minutos) in enumerate(D, 1):
    acumulado += minutos
    if seccion == "portada":
        interior = contenido
    else:
        interior = f"""<div class="barra"><div><div class="seccion">{seccion}</div><h2>{titulo}</h2></div>
<img src="data:image/png;base64,{LOGO}" alt="UNIB.E"></div>
<div class="cuerpo">{contenido}</div>
<div class="pie"><span>Emergencias MSP 2021–2024 · Minería de Datos Avanzada</span><span>{i} / {len(D)}</span></div>"""
    notas_txt = f"{notas} (≈ {minutos:g} min · acumulado {acumulado:g} min)".replace('"', "&quot;")
    partes.append(f'<section class="diapositiva" data-notas="{notas_txt}">{interior}</section>')

html = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Emergencias MSP 2021–2024 · Proyecto final de Minería de Datos Avanzada</title>
<style>{CSS}</style><script>{get_plotlyjs()}</script></head>
<body><div id="escena">{''.join(partes)}</div>
<div class="nav ant" title="Anterior"></div><div class="nav sig" title="Siguiente"></div>
<div id="progreso"></div><div id="notas"></div>
<script>{JS}</script></body></html>"""

salida = config.BASE_DIR / "presentacion.html"
salida.write_text(html, encoding="utf-8")
print(f"{salida.name}: {len(D)} diapositivas, {acumulado:g} minutos previstos, {salida.stat().st_size / 1e6:.1f} MB")
