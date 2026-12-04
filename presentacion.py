"""Tablero de emergencias del MSP: integra las cuatro técnicas de minería de datos.

Lee las tablas del tablero desde PostgreSQL (esquemas general, clustering,
procesos, temporal y espacial). Si PostgreSQL no está disponible, usa la base
``golden_msp_emergencias.duckdb`` y lo avisa en la barra lateral.

Uso:
    uv run streamlit run presentacion.py
"""

from __future__ import annotations

import base64
import json

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import psycopg
import streamlit as st
from shapely.geometry import mapping, shape
from shapely.geometry.polygon import orient

import config

AZUL, AZUL_OSCURO, AMARILLO = "#00537b", "#003d5c", "#fbbb03"
PALETA = [AZUL, AMARILLO, "#2a9d8f", "#e76f51", "#7b5ea7", "#8d99ae", "#bc4749", "#6a994e"]
COLORES_LISA = {"Alto-alto": "#d7191c", "Bajo-bajo": "#2c7bb6", "Alto-bajo": "#fdae61",
                "Bajo-alto": "#abd9e9", "No significativo": "#e0e0e0"}
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
ESTADOS = ["PRESUNTIVO", "DEFINITIVO INICIAL", "CONFIRMADO LABORATORIO", "DEFINITIVO CONTROL"]
GEO_DIR = config.BASE_DIR / "mineria" / "geo"

st.set_page_config(page_title="Emergencias MSP 2021–2024", page_icon="🏥", layout="wide")


# --------------------------------------------------------------------------- datos
@st.cache_resource
def fuente_de_datos() -> tuple[str, str]:
    """Decide de dónde leer: PostgreSQL si responde; si no, la base golden de DuckDB."""
    if config.FUENTE_TABLERO == "postgres":
        try:
            with psycopg.connect(config.pg_dsn(), connect_timeout=3) as pg:
                pg.execute("SELECT 1 FROM general.kpis_anuales LIMIT 1")
            return "postgres", f"PostgreSQL · {config.PG_DATABASE}"
        except Exception as error:  # servidor apagado, base sin cargar, credenciales...
            return "duckdb", f"PostgreSQL no disponible ({type(error).__name__}). Se usa DuckDB."
    return "duckdb", f"DuckDB · {config.GOLD_DUCKDB_PATH.name}"


@st.cache_data(show_spinner="Cargando datos…")
def tabla(nombre: str) -> pd.DataFrame:
    """Devuelve una tabla completa (``esquema.tabla``). Los filtros se aplican en pandas."""
    if fuente_de_datos()[0] == "postgres":
        with psycopg.connect(config.pg_dsn()) as pg:
            cursor = pg.execute(f"SELECT * FROM {nombre}")
            return pd.DataFrame(cursor.fetchall(), columns=[c.name for c in cursor.description])
    with duckdb.connect(str(config.GOLD_DUCKDB_PATH), read_only=True) as con:
        return con.execute(f"SELECT * FROM {nombre}").df()


@st.cache_data
def geojson(nivel: str) -> dict:
    """Límites de provincias (ADM1) o cantones (ADM2), orientados como los necesita Plotly."""
    limites = json.loads((GEO_DIR / f"ecuador_{nivel}.geojson").read_text(encoding="utf-8"))
    for elemento in limites["features"]:  # anillos exteriores en sentido horario; si no, el mapa sale vacío
        g = shape(elemento["geometry"])
        g = orient(g, -1.0) if g.geom_type == "Polygon" else type(g)([orient(parte, -1.0) for parte in g.geoms])
        elemento["geometry"] = mapping(g)
    return limites


# --------------------------------------------------------------------------- utilidades
def n(valor: float, decimales: int = 0) -> str:
    """Número con formato español: 1.234.567,8"""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def mostrar(fig: go.Figure, alto: int = 420) -> None:
    fig.update_layout(template="plotly_white", height=alto, margin=dict(l=10, r=10, t=50, b=10),
                      font=dict(size=13), legend_title_text="")
    st.plotly_chart(fig, width="stretch")


def hallazgo(texto: str) -> None:
    st.markdown(
        f'<div style="border-left:5px solid {AMARILLO};background:#f4f8fb;padding:0.7rem 1rem;'
        f'margin:0.3rem 0 1.2rem 0;border-radius:4px">{texto}</div>', unsafe_allow_html=True)


def mapa(df: pd.DataFrame, nivel: str, color: str, titulo: str, **opciones) -> go.Figure:
    # Galápagos queda a 1.000 km: no se dibuja para que el continente ocupe el mapa
    df = df[df["provincia"] != "GALAPAGOS"]
    fig = px.choropleth(df, geojson=geojson(nivel), locations="shapeid", featureidkey="properties.shapeID",
                        color=color, title=titulo, **opciones)
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_traces(marker_line_color="white", marker_line_width=0.5)
    return fig


# --------------------------------------------------------------------------- encabezado y filtros
logo = base64.b64encode((config.BASE_DIR / "assets" / "logo_unibe_blanco.png").read_bytes()).decode()
st.markdown(
    f"""<div style="background:linear-gradient(90deg,{AZUL_OSCURO},{AZUL});padding:1.1rem 1.6rem;border-radius:8px;
    display:flex;justify-content:space-between;align-items:center;margin-bottom:1rem">
    <div><div style="color:{AMARILLO};font-size:0.85rem;letter-spacing:0.08em;text-transform:uppercase">
    Minería de Datos Avanzada · Proyecto final</div>
    <div style="color:white;font-size:1.7rem;font-weight:700;line-height:1.25">Emergencias del Ministerio de Salud Pública</div>
    <div style="color:#d6e6ee;font-size:1rem">18,3 millones de atenciones · Ecuador · 2021–2024</div></div>
    <img src="data:image/png;base64,{logo}" style="height:64px"></div>""",
    unsafe_allow_html=True)

kpis = tabla("general.kpis_anuales")
cubo = tabla("general.cubo_mensual")
capitulos = tabla("general.capitulos_cie").set_index("cie_capitulo")["nombre"]

with st.sidebar:
    st.header("Filtros")
    anios = st.multiselect("Año", sorted(kpis["anio"]), default=sorted(kpis["anio"]))
    provincia = st.selectbox("Provincia del establecimiento", ["Todas"] + sorted(cubo["provincia"].unique()))
    st.caption("Los filtros se aplican a los gráficos que tienen ese detalle; cada pestaña indica cuáles.")
    st.divider()
    tipo_fuente, detalle_fuente = fuente_de_datos()
    (st.success if tipo_fuente == "postgres" else st.warning)(f"Fuente de datos: {detalle_fuente}")
    st.caption("Datos abiertos del MSP. Límites geográficos: geoBoundaries.")

if not anios:
    st.info("Selecciona al menos un año en la barra lateral.")
    st.stop()

cubo_f = cubo[cubo["anio"].isin(anios)]
if provincia != "Todas":
    cubo_f = cubo_f[cubo_f["provincia"] == provincia]
ambito = f"{'Ecuador' if provincia == 'Todas' else provincia.title()} · {', '.join(map(str, anios))}"

pestanas = st.tabs(["Resumen", "1 · Clustering", "2 · Procesos", "3 · Temporal", "4 · Espacial", "Recomendaciones"])

# --------------------------------------------------------------------------- resumen
with pestanas[0]:
    st.subheader(f"Panorama de la demanda — {ambito}")
    total = cubo_f["atenciones"].sum()
    por = lambda mascara: 100 * cubo_f.loc[mascara, "atenciones"].sum() / total
    c = st.columns(5)
    c[0].metric("Atenciones", n(total))
    c[1].metric("Promedio diario", n(total / (365.25 * len(anios))))
    c[2].metric("Mujeres", f"{n(por(cubo_f['sexo'] == 'MUJER'), 1)} %")
    c[3].metric("Menores de 5 años", f"{n(por(cubo_f['grupo_etario'].isin(['MENOR DE 1', '1 A 4'])), 1)} %")
    c[4].metric("65 años o más", f"{n(por(cubo_f['grupo_etario'] == '65 Y MAS'), 1)} %")

    principales = cubo_f.groupby("cie_capitulo")["atenciones"].sum().nlargest(6).index
    mensual = cubo_f.assign(grupo=cubo_f["cie_capitulo"].where(cubo_f["cie_capitulo"].isin(principales), "Otros"))
    mensual = mensual.groupby(["periodo", "grupo"], as_index=False)["atenciones"].sum()
    mensual["causa"] = mensual["grupo"].map(lambda g: "Otros capítulos" if g == "Otros" else f"{g}. {capitulos[g][:38]}")
    mostrar(px.area(mensual, x="periodo", y="atenciones", color="causa", color_discrete_sequence=PALETA,
                    title="Atenciones por mes y capítulo CIE-10",
                    labels={"periodo": "", "atenciones": "Atenciones"}), 430)

    izq, der = st.columns(2)
    with izq:
        diag = tabla("general.diagnosticos")
        diag = diag[diag["anio"].isin(anios) & ((provincia == "Todas") | (diag["provincia"] == provincia))]
        top = diag.groupby(["cie_categoria", "diagnostico"], as_index=False)["atenciones"].sum().nlargest(10, "atenciones")
        top["etiqueta"] = top["cie_categoria"] + " · " + top["diagnostico"].str.slice(0, 42).str.capitalize()
        fig = px.bar(top.iloc[::-1], x="atenciones", y="etiqueta", orientation="h", title="Los 10 diagnósticos más frecuentes",
                     labels={"atenciones": "Atenciones", "etiqueta": ""}, color_discrete_sequence=[AZUL])
        mostrar(fig)
    with der:
        orden = ["MENOR DE 1", "1 A 4", "5 A 9", "10 A 14", "15 A 19", "20 A 39", "40 A 64", "65 Y MAS"]
        edad = cubo_f[cubo_f["grupo_etario"].isin(orden) & cubo_f["sexo"].isin(["MUJER", "HOMBRE"])]
        edad = edad.groupby(["grupo_etario", "sexo"], as_index=False)["atenciones"].sum()
        fig = px.bar(edad, x="grupo_etario", y="atenciones", color="sexo", barmode="group",
                     category_orders={"grupo_etario": orden}, color_discrete_map={"MUJER": AZUL, "HOMBRE": AMARILLO},
                     title="Atenciones por grupo de edad y sexo", labels={"grupo_etario": "Edad (años)", "atenciones": "Atenciones"})
        mostrar(fig)
    hallazgo(
        "<b>Lectura.</b> Las causas respiratorias (capítulo X) son el primer motivo de emergencia y las que más varían "
        "a lo largo del año. Seis de cada diez atenciones son de mujeres, concentradas entre los 20 y los 39 años por la "
        "demanda obstétrica. El salto del capítulo XXI en 2023 es un cambio en la codificación (uso del código Z00), "
        "no un aumento real de la demanda.")
    with st.expander("Indicadores por año (todo el país)"):
        st.dataframe(kpis, hide_index=True, width="stretch")

# --------------------------------------------------------------------------- clustering
with pestanas[1]:
    st.subheader("Tipologías de establecimientos (K-Means, k = 5)")
    st.caption("Segmenta 265 establecimientos (99,7 % de las atenciones) según el perfil de su demanda. "
               "Filtro aplicable: provincia.")
    estab = tabla("clustering.establecimientos")
    resumen = tabla("clustering.resumen")
    nombres = dict(zip(resumen["cluster"], resumen["nombre_cluster"]))
    colores = {nombre: PALETA[i] for i, nombre in enumerate(resumen["nombre_cluster"])}
    grupos = st.multiselect("Grupos", list(nombres.values()), default=list(nombres.values()))
    vista = estab[estab["nombre_cluster"].isin(grupos)]
    if provincia != "Todas":
        vista = vista[vista["provincia"] == provincia]

    c = st.columns(len(resumen))
    for col, (_, fila) in zip(c, resumen.iterrows()):
        col.metric(fila["nombre_cluster"], f"{int(fila['establecimientos'])} estab.",
                   f"{n(fila['pct_atenciones'], 1)} % de las atenciones", delta_color="off")

    izq, der = st.columns([3, 2])
    with izq:
        fig = px.scatter(vista, x="pc1", y="pc2", color="nombre_cluster", size="atenciones_anuales", size_max=28,
                         color_discrete_map=colores, hover_name="establecimiento",
                         hover_data={"provincia": True, "atenciones_anuales": ":,.0f", "pct_presuntivo": ":.1f",
                                     "pct_respiratorio": ":.1f", "pct_traumatismos": ":.1f", "pc1": False, "pc2": False},
                         title="Establecimientos en el plano de componentes principales (tamaño = atenciones por año)",
                         labels={"pc1": "Componente 1", "pc2": "Componente 2"})
        mostrar(fig, 480)
    with der:
        metricas = tabla("clustering.metricas_k").sort_values("k")
        fig = go.Figure()
        fig.add_bar(x=metricas["k"], y=metricas["grupo_mas_grande_pct"], name="% en el grupo más grande", marker_color="#c9d6de")
        fig.add_scatter(x=metricas["k"], y=metricas["silueta"], name="Silueta", mode="lines+markers", line_color=AZUL, yaxis="y2")
        fig.add_vline(x=5, line_dash="dash", line_color=AMARILLO)
        fig.update_layout(title="¿Cuántos grupos? Silueta y concentración según k", xaxis_title="Número de grupos (k)",
                          yaxis=dict(title="% en el grupo más grande"),
                          yaxis2=dict(title="Silueta", overlaying="y", side="right", showgrid=False, range=[0, 0.55]),
                          legend=dict(orientation="h", y=-0.25))
        mostrar(fig, 480)

    perfiles = tabla("clustering.perfiles")
    matriz = perfiles.pivot(index="nombre_cluster", columns="variable", values="z").loc[list(nombres.values())]
    medias = perfiles.pivot(index="nombre_cluster", columns="variable", values="media").loc[matriz.index, matriz.columns]
    fig = go.Figure(go.Heatmap(z=matriz.values, x=matriz.columns, y=matriz.index, colorscale="RdBu_r", zmid=0, zmin=-3, zmax=3,
                               text=medias.round(1).values, texttemplate="%{text}", colorbar_title="Desv. est.",
                               hovertemplate="%{y}<br>%{x}: %{text}<br>z = %{z:.2f}<extra></extra>"))
    fig.update_layout(title="Perfil de cada grupo: valor medio de la variable (color = distancia al promedio general)")
    mostrar(fig, 380)
    hallazgo(
        "<b>Lectura.</b> Con 2 a 4 grupos la silueta es alta (0,44–0,47) pero más del 84 % de los establecimientos queda en un "
        "solo grupo; <b>k = 5</b> es el primer valor que separa el bloque general en dos perfiles, a costa de una silueta de 0,20. "
        "El grupo 1 concentra el <b>71,5 % de las atenciones</b> y tiene el doble de diagnósticos presuntivos (34,7 %) que los "
        "hospitales de trauma y adultos (17,1 %). Los tres grupos especializados (puestos respiratorios, maternidades y geriátricos) "
        "son nítidos, con siluetas de 0,40 a 0,82.")
    with st.expander(f"Establecimientos ({len(vista)})"):
        columnas = ["establecimiento", "provincia", "canton", "nombre_cluster", "atenciones_anuales", "pct_presuntivo",
                    "pct_respiratorio", "pct_traumatismos", "pct_embarazo", "pct_menores_5", "pct_65_mas"]
        st.dataframe(vista[columnas].sort_values("atenciones_anuales", ascending=False).round(1), hide_index=True, width="stretch")

# --------------------------------------------------------------------------- procesos
with pestanas[2]:
    st.subheader("Ciclo del diagnóstico dentro de un episodio de emergencia")
    st.caption("Registro de eventos: caso = episodio de un paciente aproximado (reingresos en 7 días o menos), "
               "actividad = estado del diagnóstico, tiempo = fecha de atención. Filtros aplicables: año y capítulo CIE-10.")
    casos = tabla("procesos.casos_resumen")
    trans = tabla("procesos.transiciones")
    variantes = tabla("procesos.variantes")
    opciones = ["Todos"] + [f"{k} · {capitulos[k]}" for k in sorted(casos["cie_capitulo"].unique(), key=list(capitulos.index).index)]
    eleccion = st.selectbox("Capítulo CIE-10", opciones)
    filtro = lambda d: d[d["anio"].isin(anios) & ((eleccion == "Todos") | (d["cie_capitulo"] == eleccion.split(" · ")[0]))]
    casos_f, trans_f, variantes_f = filtro(casos), filtro(trans), filtro(variantes)

    s = casos_f.sum(numeric_only=True)
    c = st.columns(5)
    c[0].metric("Episodios", n(s["episodios"]))
    c[1].metric("Con reingreso", f"{n(100 * s['con_reingreso'] / s['episodios'], 1)} %")
    c[2].metric("Presuntivos que se definen", f"{n(100 * (1 - s['sin_resolucion'] / s['reingreso_inicia_presuntivo']), 1)} %",
                help="De los episodios con reingreso que empiezan como presuntivos, los que terminan con diagnóstico definido.")
    c[3].metric("Con retroceso", f"{n(100 * s['con_retroceso'] / s['con_reingreso'], 1)} %",
                help="Episodios con reingreso que vuelven a un estado menos avanzado.")
    c[4].metric("Duración media", f"{n(s['duracion_suma'] / s['con_reingreso'], 1)} días")

    pasos = trans_f.groupby(["origen", "destino"], as_index=False)[["frecuencia", "dias_suma"]].sum()
    pasos["dias_media"] = pasos["dias_suma"] / pasos["frecuencia"]
    izq, der = st.columns(2)
    with izq:
        presentes = [e for e in ESTADOS if e in set(pasos["origen"]) | set(pasos["destino"])]
        posicion = {e: i for i, e in enumerate(presentes)}
        color_nodo = [PALETA[3], AZUL, PALETA[2], PALETA[4]][: len(presentes)]
        fig = go.Figure(go.Sankey(
            node=dict(label=[f"{e} (atención n)" for e in presentes] + [f"{e} (atención n+1)" for e in presentes],
                      color=color_nodo * 2, pad=18, thickness=16),
            link=dict(source=pasos["origen"].map(posicion), target=pasos["destino"].map(posicion) + len(presentes),
                      value=pasos["frecuencia"],
                      color=["rgba(231,111,81,0.45)" if o == "PRESUNTIVO" else "rgba(0,83,123,0.30)" for o in pasos["origen"]],
                      customdata=pasos["dias_media"].round(1),
                      hovertemplate="%{source.label} → %{target.label}<br>%{value:,} transiciones<br>%{customdata} días en promedio<extra></extra>")))
        fig.update_layout(title="Flujo entre atenciones consecutivas del mismo episodio")
        mostrar(fig, 460)
    with der:
        espera = pasos.pivot(index="origen", columns="destino", values="dias_media").reindex(index=presentes, columns=presentes)
        fig = go.Figure(go.Heatmap(z=espera.values, x=espera.columns, y=espera.index, colorscale="Oranges",
                                   text=espera.round(1).values, texttemplate="%{text}", colorbar_title="Días"))
        fig.update_layout(title="Días promedio entre una atención y la siguiente",
                          xaxis_title="Estado en la atención siguiente", yaxis_title="Estado actual", yaxis_autorange="reversed")
        mostrar(fig, 460)

    izq, der = st.columns(2)
    with izq:
        top = variantes_f.groupby("variante", as_index=False)["casos"].sum().nlargest(8, "casos")
        top["pct"] = 100 * top["casos"] / variantes_f["casos"].sum()
        top["variante"] = top["variante"].str.replace("DEFINITIVO INICIAL", "DEFINITIVO").str.replace("CONFIRMADO LABORATORIO", "LABORATORIO")
        fig = px.bar(top.iloc[::-1], x="pct", y="variante", orientation="h", title="Variantes más frecuentes del proceso",
                     labels={"pct": "% de los episodios con reingreso", "variante": ""}, color_discrete_sequence=[AZUL], text_auto=".1f")
        mostrar(fig)
    with der:
        cap = tabla("procesos.por_capitulo").sort_values("pct_sin_resolucion")
        cap["capitulo"] = cap["cie_capitulo"] + " · " + cap["cie_capitulo_nombre"].str.slice(0, 40)
        fig = px.bar(cap, x="pct_sin_resolucion", y="capitulo", orientation="h", color="pct_con_retroceso",
                     color_continuous_scale="YlOrRd", title="Cuello de botella: episodios que empiezan y terminan en presuntivo",
                     labels={"pct_sin_resolucion": "% de los episodios con reingreso", "capitulo": "", "pct_con_retroceso": "% con retroceso"})
        mostrar(fig, 520)

    grupo = tabla("procesos.por_cluster").melt(id_vars=["cluster", "nombre_cluster"],
                                                value_vars=["pct_inicia_presuntivo", "pct_sin_resolucion", "pct_con_reingreso", "pct_con_retroceso"],
                                                var_name="indicador", value_name="pct")
    grupo["indicador"] = grupo["indicador"].map({"pct_inicia_presuntivo": "Empieza presuntivo", "pct_sin_resolucion": "Reingreso sin resolución",
                                                 "pct_con_reingreso": "Con reingreso", "pct_con_retroceso": "Reingreso con retroceso"})
    fig = px.bar(grupo, x="nombre_cluster", y="pct", color="indicador", barmode="group", color_discrete_sequence=PALETA,
                 title="El flujo según el tipo de establecimiento (grupos del clustering)", labels={"nombre_cluster": "", "pct": "%"}, text_auto=".1f")
    mostrar(fig)
    hallazgo(
        "<b>Lectura.</b> El 95,2 % de los episodios tiene una sola atención. Entre los que reingresan, cuatro variantes explican el "
        "85,9 % y el patrón dominante es repetir el mismo estado. <b>El cuello de botella es la definición del diagnóstico</b>: de los "
        "episodios que empiezan presuntivos y vuelven, solo el 37,9 % termina definido, y el 9,9 % de los reingresos retrocede de estado. "
        "Cuando el diagnóstico sí se define, ocurre rápido (2,2 días; un tercio el mismo día). En la emergencia general de alto volumen "
        "el reingreso sin resolución (26,4 %) duplica al de los hospitales de trauma y adultos (12,9 %).")
    with st.expander("Evaluación del modelo y validez del registro de eventos"):
        izq, der = st.columns(2)
        ind = tabla("procesos.indicadores")
        izq.dataframe(ind.assign(valor=ind["valor"].round(3)), hide_index=True, width="stretch")
        izq.dataframe(tabla("procesos.embudo").round(1), hide_index=True, width="stretch")
        inter = tabla("procesos.intervalos")
        fig = px.bar(inter, x="intervalo", y="pares", title="Días entre atenciones de la misma llave (pico = reingresos reales)",
                     labels={"intervalo": "Días", "pares": "Pares de atenciones"},
                     color=inter["intervalo"].le(7).map({True: "Dentro de la ventana de 7 días", False: "Fuera"}),
                     color_discrete_map={"Dentro de la ventana de 7 días": AZUL, "Fuera": "#c9d6de"})
        with der:
            mostrar(fig, 340)
        st.caption("Los datos no incluyen identificador de paciente. El caso se aproxima con establecimiento, sexo, edad, "
                   "nacionalidad, provincia de residencia y categoría CIE, solo en combinaciones poco frecuentes. Se estima que "
                   "el 62 % de los vínculos son reingresos reales; los resultados describen patrones agregados.")

# --------------------------------------------------------------------------- temporal
with pestanas[3]:
    st.subheader("Patrones temporales, anomalías y pronóstico")
    st.caption("Filtros aplicables: año (serie diaria) y serie.")
    series = tabla("temporal.series").set_index("serie")["nombre"]
    serie = st.radio("Serie", list(series.index), format_func=series.get, horizontal=True)

    diaria = tabla("temporal.serie_diaria")
    diaria["fecha"] = pd.to_datetime(diaria["fecha"])
    d = diaria[(diaria["serie"] == serie) & diaria["anio"].isin(anios)].sort_values("fecha")
    fig = go.Figure()
    fig.add_scatter(x=d["fecha"], y=d["atenciones"], mode="lines", name="Atenciones diarias", line=dict(color=AZUL, width=1))
    fig.add_scatter(x=d["fecha"], y=d["atenciones"].rolling(28, center=True).mean(), mode="lines", name="Media móvil de 28 días",
                    line=dict(color=AMARILLO, width=3))
    for tipo, color in [("Feriado", "#2a9d8f"), ("Otra anomalía", "#e76f51"), ("Carga masiva", "#000000")]:
        a = d[d["tipo"] == tipo]
        fig.add_scatter(x=a["fecha"], y=a["atenciones"], mode="markers", name=f"{tipo} ({len(a)})", marker=dict(color=color, size=7),
                        customdata=a["atenciones_original"], hovertemplate="%{x|%d/%m/%Y}<br>%{y:,} (registrado: %{customdata:,})<extra></extra>")
    fig.update_layout(title=f"{series[serie]}: serie diaria corregida y días anómalos (detectados sobre el total)", yaxis_title="Atenciones")
    mostrar(fig, 430)

    izq, der = st.columns(2)
    with izq:
        patron = tabla("temporal.patron_semanal")
        patron = patron[patron["serie"].isin(["total", "traumatismos", serie])]
        patron["serie"] = patron["serie"].map(series)
        fig = px.bar(patron, x="dia", y="indice", color="serie", barmode="group", category_orders={"dia": DIAS},
                     color_discrete_sequence=PALETA, title="Índice por día de la semana (100 = promedio)", labels={"dia": "", "indice": "Índice"})
        fig.add_hline(y=100, line_color="gray", line_width=1)
        fig.update_yaxes(range=[75, 120])
        mostrar(fig)
    with der:
        estacional = tabla("temporal.estacionalidad_mensual").pivot(index="serie", columns="mes", values="indice")[MESES].rename(index=series)
        fig = go.Figure(go.Heatmap(z=estacional.values, x=MESES, y=estacional.index, colorscale="RdBu_r", zmid=100, zmin=80, zmax=120,
                                   text=estacional.round(0).values, texttemplate="%{text}", colorbar_title="Índice"))
        fig.update_layout(title="Índice estacional por mes (100 = promedio del año)")
        mostrar(fig)

    prueba = tabla("temporal.prueba")
    prueba["semana"] = pd.to_datetime(prueba["semana"])
    p = prueba[prueba["serie"] == serie].sort_values("semana")
    desc = tabla("temporal.descomposicion")
    desc["semana"] = pd.to_datetime(desc["semana"])
    h = desc[(desc["serie"] == serie)].sort_values("semana")
    fig = go.Figure()
    fig.add_scatter(x=h["semana"], y=h["observado"], mode="lines", name="Observado", line=dict(color="#8d99ae", width=1.5))
    fig.add_scatter(x=h["semana"], y=h["tendencia"], mode="lines", name="Tendencia (STL)", line=dict(color=AZUL_OSCURO, width=2, dash="dot"))
    for modelo, color in [("Holt-Winters", AZUL), ("Ingenuo estacional", "#e76f51")]:
        m = p[p["modelo"] == modelo]
        fig.add_scatter(x=m["semana"], y=m["pronostico"], mode="lines", name=f"{modelo} (prueba)", line=dict(color=color, width=2.5))
    futuro = tabla("temporal.pronostico")
    futuro["semana"] = pd.to_datetime(futuro["semana"])
    f = futuro[futuro["serie"] == serie].sort_values("semana")
    if len(f):
        fig.add_scatter(x=f["semana"], y=f["limite_superior"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=f["semana"], y=f["limite_inferior"], mode="lines", line=dict(width=0), fill="tonexty",
                        fillcolor="rgba(251,187,3,0.25)", name="Banda aproximada del 95 %", hoverinfo="skip")
        fig.add_scatter(x=f["semana"], y=f["pronostico"], mode="lines", name="Pronóstico 2025", line=dict(color=AMARILLO, width=3))
    fig.add_vline(x=p["semana"].min(), line_dash="dash", line_color="gray")
    fig.update_layout(title=f"{series[serie]}: atenciones por semana, prueba de 26 semanas y pronóstico", yaxis_title="Atenciones por semana")
    mostrar(fig, 450)

    izq, der = st.columns(2)
    metricas = tabla("temporal.metricas")
    m = metricas[metricas["serie"] == series[serie]].drop(columns="serie").sort_values("mape").round(2)
    izq.markdown("**Error en la prueba de 26 semanas** (menor es mejor)")
    izq.dataframe(m.rename(columns=str.upper).rename(columns={"MODELO": "Modelo"}), hide_index=True, width="stretch")
    fuerza = tabla("temporal.fuerza_componentes").round(2)
    der.markdown("**Fuerza de los componentes (STL, de 0 a 1)**")
    der.dataframe(fuerza.rename(columns={"serie": "Serie", "fuerza_tendencia": "Tendencia", "fuerza_estacionalidad": "Estacionalidad"}),
                  hide_index=True, width="stretch")
    hallazgo(
        "<b>Lectura.</b> El lunes es el día más cargado (índice 112) y el fin de semana cae a 88–89; los <b>traumatismos hacen lo "
        "contrario</b> y alcanzan su máximo el domingo (111). Las respiratorias tienen picos en junio (115), diciembre (113) y enero (107). "
        "Los feriados reducen la demanda entre 23 % y 38 %, con rebote los días siguientes. Holt-Winters pronostica el total semanal con "
        "un error de <b>3,1 %</b> (MAPE) y las respiratorias con 8,4 %; en traumatismos e infecciosas un modelo ingenuo es igual o mejor. "
        "Cuatro fechas con 5 a 10 veces el volumen normal son cargas masivas de registros y se corrigieron antes de modelar.")

# --------------------------------------------------------------------------- espacial
with pestanas[4]:
    st.subheader("Especialización territorial, flujos y agrupamientos espaciales")
    st.caption("Filtros aplicables: año y provincia (flujos de pacientes).")
    prov = tabla("espacial.provincias")
    indicadores = {"lq_respiratorias": "LQ respiratorias", "lq_traumatismos": "LQ traumatismos", "lq_infecciosas": "LQ infecciosas",
                   "lq_embarazo_y_parto": "LQ embarazo y parto", "lq_sintomas_mal_definidos": "LQ síntomas mal definidos",
                   "lq_digestivas": "LQ digestivas", "pct_salida": "% de residentes atendidos fuera", "pct_atraccion": "% de pacientes de otra provincia"}
    izq, der = st.columns(2)
    with izq:
        ind = st.selectbox("Indicador por provincia", list(indicadores), format_func=indicadores.get)
        escala = dict(color_continuous_scale="RdBu_r", color_continuous_midpoint=1, range_color=(0.5, 1.5)) if ind.startswith("lq") \
            else dict(color_continuous_scale="Blues")
        fig = mapa(prov, "ADM1", ind, indicadores[ind], hover_name="provincia", hover_data={"shapeid": False, ind: ":.2f"},
                   labels={ind: indicadores[ind].split(" ")[0]}, **escala)
        mostrar(fig, 520)
        galapagos = prov.loc[prov["provincia"] == "GALAPAGOS", ind].iloc[0]
        st.caption(f"Galápagos no se dibuja para mantener la escala; su valor es {n(galapagos, 2)}.")
    with der:
        cantones = tabla("espacial.cantones")
        variables = {"pct_traumatismos": "% traumatismos", "pct_respiratorias": "% respiratorias", "pct_infecciosas": "% infecciosas",
                     "pct_presuntivo": "% diagnósticos presuntivos", "pct_65_mas": "% de 65 años o más", "pct_menores_5": "% menores de 5 años"}
        var = st.selectbox("Agrupamientos entre cantones (LISA)", list(variables), format_func=variables.get)
        moran = tabla("espacial.moran").set_index("columna")
        fig = mapa(cantones, "ADM2", f"lisa_{var}", f"{variables[var]} · I de Moran = {moran.loc[var, 'i']:.2f} (p = {moran.loc[var, 'p']:.3f})",
                   hover_name="canton", hover_data={"shapeid": False, "provincia": True, var: ":.1f"},
                   color_discrete_map=COLORES_LISA, category_orders={f"lisa_{var}": list(COLORES_LISA)})
        mostrar(fig, 520)
        st.caption("Rojo: foco (alto-alto). Azul: zona fría (bajo-bajo). Sin color: cantón sin datos suficientes.")

    flujos = tabla("espacial.flujos")
    fl = flujos[flujos["anio"].isin(anios) & (flujos["origen"] != flujos["destino"])]
    if provincia != "Todas":
        fl = fl[(fl["origen"] == provincia) | (fl["destino"] == provincia)]
    fl = fl.groupby(["origen", "destino"], as_index=False)["atenciones"].sum().nlargest(15, "atenciones")
    fl["flujo"] = fl["origen"].str.title() + " → " + fl["destino"].str.title()
    izq, der = st.columns([3, 2])
    with izq:
        fig = px.bar(fl.iloc[::-1], x="atenciones", y="flujo", orientation="h", color_discrete_sequence=[AZUL],
                     title="Los 15 flujos más grandes de pacientes entre provincias (residencia → atención)",
                     labels={"atenciones": "Atenciones", "flujo": ""})
        mostrar(fig, 480)
    with der:
        saldo = prov.sort_values("pct_salida", ascending=False).head(12)
        fig = go.Figure()
        fig.add_bar(y=saldo["provincia"].str.title(), x=saldo["pct_salida"], orientation="h", name="Salida", marker_color="#e76f51")
        fig.add_bar(y=saldo["provincia"].str.title(), x=saldo["pct_atraccion"], orientation="h", name="Atracción", marker_color=AZUL)
        fig.update_layout(title="Salida y atracción de pacientes (%), 2021–2024", barmode="group", yaxis_autorange="reversed",
                          legend=dict(orientation="h", y=-0.12))
        mostrar(fig, 480)
    hallazgo(
        "<b>Lectura.</b> Las respiratorias pesan más en la Sierra centro (Tungurahua, LQ 1,60), los traumatismos en la Amazonía y el sur "
        "(Sucumbíos 1,71; Zamora Chinchipe 1,52) y las infecciosas en la Amazonía norte y la Costa. El patrón espacial más fuerte es el de "
        "<b>traumatismos (I de Moran = 0,43)</b>: 13 cantones contiguos de Zamora Chinchipe, Sucumbíos y Morona Santiago tienen 26,1 % de "
        "traumatismos frente al 15,2 % general. Solo el 2,1 % de las atenciones ocurre fuera de la provincia de residencia, pero "
        "<b>Santo Domingo (9,7 %) y Bolívar (9,4 %)</b> son excepciones; el flujo Santo Domingo → Pichincha es el mayor del país (48.163).")
    with st.expander("Índice de Moran, sensibilidad y focos"):
        izq, der = st.columns(2)
        izq.dataframe(tabla("espacial.moran").drop(columns="columna").round(3), hide_index=True, width="stretch")
        der.dataframe(tabla("espacial.moran_sensibilidad").pivot(index="variable", columns="k", values="i").round(3), width="stretch")
        st.dataframe(tabla("espacial.focos").round(1), hide_index=True, width="stretch")
        st.caption("No se dispone de población por territorio: los indicadores miden la composición de la demanda, no la incidencia por habitante.")

# --------------------------------------------------------------------------- recomendaciones
with pestanas[5]:
    st.subheader("Recomendaciones sustentadas en los resultados")
    recomendaciones = [
        ("Reforzar el apoyo diagnóstico en la emergencia general de alto volumen",
         "Priorizar laboratorio, imagen y triaje estructurado en los 133 establecimientos del grupo 1, empezando por los cantones de "
         "Guayas, Manabí y Santa Elena.",
         "Clustering: concentran el 71,5 % de las atenciones y el 34,7 % de sus diagnósticos queda presuntivo (17,1 % en el grupo 2). "
         "Espacial: foco de 6 cantones con 36,6 % de presuntivos. Tendencia: los presuntivos subieron a 35,7 % en 2024."),
        ("Crear un control programado para los diagnósticos presuntivos",
         "Agendar una revisión a las 72 horas para los pacientes que salen con diagnóstico presuntivo, con prioridad en salud mental "
         "y síntomas mal definidos.",
         "Procesos: de los episodios que empiezan presuntivos y reingresan, solo el 37,9 % termina con diagnóstico definido; el "
         "reingreso ocurre a los 3 días (mediana). Sin resolución: trastornos mentales 40,7 % y síntomas mal definidos 28,0 %."),
        ("Programar los turnos según el día de la semana",
         "Reforzar la atención clínica general de lunes a miércoles y mantener capacidad de trauma y cirugía menor el fin de semana.",
         "Temporal: el lunes tiene un índice de 112 y el fin de semana de 88–89; los traumatismos suben a 111 el domingo. "
         "En feriados la demanda cae entre 23 % y 38 % y rebota más de 20 % los días siguientes."),
        ("Preparar un plan estacional para las enfermedades respiratorias",
         "Abastecer medicamentos e insumos respiratorios en mayo y noviembre, antes de los picos, con prioridad en la Zona 3 "
         "(Tungurahua, Cotopaxi, Chimborazo y Pastaza) y en los puestos pequeños.",
         "Temporal: picos en junio (115), diciembre (113) y enero (107). Espacial: Tungurahua tiene LQ 1,60 y hay un foco de 7 cantones "
         "con 42,5 % de respiratorias. Clustering: 32 puestos pequeños con 77 % de casuística respiratoria."),
        ("Fortalecer la capacidad de trauma en la Amazonía y el sur",
         "Asignar equipamiento de imagen, insumos de trauma y rutas de referencia a Zamora Chinchipe, Sucumbíos y Morona Santiago.",
         "Espacial: es el patrón más fuerte (I de Moran = 0,43, p = 0,001); 13 cantones contiguos con 26,1 % de traumatismos frente al "
         "15,2 % general. LQ de Sucumbíos 1,71 y Zamora Chinchipe 1,52."),
        ("Revisar la red de referencia de Santo Domingo y Bolívar",
         "Evaluar qué servicios faltan en esas provincias y formalizar la coordinación con Pichincha y Los Ríos, que ya reciben a sus pacientes.",
         "Espacial: 9,7 % y 9,4 % de sus residentes se atienden fuera, frente al 2,1 % nacional. El flujo Santo Domingo → Pichincha suma "
         "48.163 atenciones, el doble del siguiente."),
        ("Usar el pronóstico semanal para planificar recursos",
         "Incorporar el pronóstico de Holt-Winters a la programación trimestral y actualizarlo cada mes con los datos nuevos.",
         "Temporal: error de 3,1 % (MAPE) en 26 semanas para el total y 8,4 % en respiratorias. Para el primer semestre de 2025 se "
         "esperan unas 93.800 atenciones semanales, con el pico en la primera semana de enero."),
        ("Mejorar la calidad del registro en la fuente",
         "Validar la fecha de atención al registrar, evitar cargas en bloque, estandarizar el código CIE a 4 caracteres y publicar un "
         "identificador anónimo de episodio.",
         "Calidad: 4 fechas con 5 a 10 veces el volumen normal y 20 % de duplicados; 5,7 % de filas duplicadas en total; en 2023 unas "
         "600 mil atenciones se codificaron como Z00. Sin identificador, la minería de procesos solo puede aproximar los casos."),
    ]
    for i, (titulo, accion, evidencia) in enumerate(recomendaciones, 1):
        with st.container(border=True):
            st.markdown(f"#### {i}. {titulo}")
            st.markdown(f"**Acción.** {accion}")
            st.markdown(f"**Evidencia.** {evidencia}")
    st.caption("Fuente: Ministerio de Salud Pública del Ecuador, base de emergencias 2021–2024. "
               "Las cifras salen de los notebooks de la carpeta mineria/.")
