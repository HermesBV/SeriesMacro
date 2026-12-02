"""Indicadores IIEP: Inflaciones Crónicas.

Página propia del grupo ``inflacion-cronica`` de ``view_iiep`` (no es una serie de tiempo): el catálogo de
brotes de inflación alta de Waldman (2026), documento de trabajo del IIEP-Baires: 286 brotes en 105
países, 1961–2022, con su clasificación (crónico, no crónico, sin clasificar) y los que seguían abiertos
a fines de 2025. Cifras, resultados del documento, brotes por década, la grilla por país y década, una
tabla filtrable, descargas y definiciones.

Lee de la base publicada la hoja de eventos ``IIEP Inflacion brotes`` (SeriesScraper:
``semilla_IIEP_inflacion_cronica.py``). Los programas de estabilización son otro indicador:
``view_programas_estabilizacion.py``.
"""
from html import escape
import io

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import utils
from view_programas_estabilizacion import CONFIG, _csv, _seccion, mes_corto, mes_largo

CODIGO = "iiep-inflacion-cronica"
HOJA_BROTES = "IIEP Inflacion brotes"
ACENTO = "#8a5a2b"
AUTOR = "Joaquín Waldman"
CITA = (
    "Waldman, J. (2026). «Chronic inflation and the costs of not addressing an upsurge in time». Documento de trabajo, "
    "Instituto Interdisciplinario de Economía Política de Buenos Aires (IIEP-Baires, UBA-CONICET). Versión del 6 de "
    "junio de 2026."
)
DOCUMENTO = "https://drive.google.com/file/d/1vAyQdLk_ZBbBYNfLChCzK1EBDt7e-kGt/view"
RESUMEN = "Cuándo empezaron los brotes de inflación alta en el mundo, cuáles se volvieron crónicos y cuáles siguen abiertos."
DESCRIPCION = (
    "Catálogo de los brotes de inflación alta de 105 países entre 1961 y 2022. Un brote es el mes en que un país que "
    "venía con inflación baja llega al 20\u00a0% de inflación interanual; según cuánto dura, es crónico (más de dos años) o "
    "no crónico. El catálogo dice también qué brotes seguían abiertos a fines de 2025."
)
# El rango de años no se parte en el mosaico: U+2060 (unión de palabras) a los dos lados de la raya.
META = "286 brotes de inflación alta en 105 países · 1961\u2060–\u20602022"

CRONICO = "#b4472b"
NO_CRONICO = "#ec9f74"
SIN_CLASIFICAR = "#6b6b6b"
CLASES = {1: ("cr", "Crónico"), 0: ("nc", "No crónico"), None: ("sc", "Sin clasificar")}
TODAS_REGIONES = "Todas las regiones"
TODOS_PAISES = "Todos los países"
CLASIFICACIONES = ("Todos", "Crónico", "No crónico", "Sin clasificar")
HALLAZGOS = (
    ("Volverse crónico deja una pérdida permanente.", " Los brotes que se vuelven crónicos dejan una pérdida "
     "permanente de producto de entre 6\u00a0% y 8\u00a0% frente a países comparables (control sintético)."),
    ("Lo que decide es la reacción de la política.", " Que un brote se vuelva crónico no está predeterminado por las "
     "condiciones iniciales sino que depende de la reacción de la política: una respuesta temprana y decidida (consolidación fiscal, depreciación nominal contenida, política "
     "monetaria contractiva) reduce mucho la probabilidad de que se vuelva crónico."),
)
CRITERIO = (
    "Un brote es el mes en que un país que venía con al menos 18 meses seguidos de inflación interanual menor al 20\u00a0% "
    "llega al 20\u00a0%."
)
DEFINICIONES = (
    ("Brote de inflación alta", CRITERIO),
    ("Crónico, no crónico y sin clasificar", "Crónico: el brote duró más de dos años (101 brotes). No crónico: el brote "
     "duró menos de dos años (el último mes que puede estar por encima del 20\u00a0% es el 23 después del inicio) y después la "
     "inflación quedó al menos 18 meses seguidos por debajo del 20\u00a0% (181 brotes; duración media y mediana de 10 meses). "
     "Sin clasificar (4): Pakistán 2022, en curso y demasiado reciente; Libia 1978, Togo 1994 y Siria 2019, por falta de "
     "datos después del brote."),
    ("En curso", "Brotes que seguían abiertos a fines de 2025: 17 crónicos (Angola 2020, Argentina 2007, Burundi 2022, "
     "Egipto 2022, Etiopía 2019, Ghana 2022, Haití 2019, Irán 2018, Laos 2022, Líbano 2020, Malaui 2022, Nigeria 2022, "
     "Sierra Leona 2022, Sudán 2016, Turquía 2021, Venezuela 2007 y Zimbabue 2018) y Pakistán 2022, sin clasificar."),
    ("Qué brotes se cuentan", "Un brote se cuenta sólo cuando el país viene de inflación baja: los que ya tenían "
     "inflación alta no suman brotes nuevos mientras no bajen del 20\u00a0% por 18 meses. No se cuentan los episodios que ya "
     "estaban en curso cuando empiezan los datos de un país que empieza a publicar con inflación alta. En Argentina, "
     "Brasil, Chile y Uruguay, con inflación alta desde antes de 1960, no cuentan los episodios que ya estaban en curso "
     "en 1960; sí los brotes posteriores, cuando volvieron a tener inflación baja (Argentina 1962, Chile 1962, Uruguay "
     "1963…). Se aceptan huecos si hay al menos 12 de los 18 valores "
     "previos."),
    ("Datos", "Variación interanual del IPC de las Estadísticas Financieras Internacionales del FMI, de Ha, Kose y "
     "Ohnsorge (2023) y de fuentes nacionales, desde 1960. Se buscan brotes hasta fines de 2023 y se usan datos hasta "
     "2025 para clasificarlos."),
    ("Región", "Clasificación actual del Banco Mundial. País en castellano e ISO3 de Series Macro."),
)


# --- Datos -------------------------------------------------------------------

def preparar_brotes(hoja):
    """La hoja de brotes de la base: una fila por brote, con la clasificación como 1, 0 o NaN."""
    if hoja is None or hoja.empty:
        return pd.DataFrame()
    clases = {"Crónico": 1, "No crónico": 0}
    en_curso = hoja["En curso a fines de 2025"] if "En curso a fines de 2025" in hoja else pd.Series(["No"] * len(hoja))
    datos = pd.DataFrame({
        "mes": hoja["Mes"].astype(str).str[:7], "pais": hoja["País"].astype(str), "iso3": hoja["ISO3"].astype(str),
        "region": hoja["Región"].astype(str), "pais_original": hoja["País en la planilla"].astype(str),
        "cronica": hoja["Clasificación"].map(clases), "en_curso": en_curso.astype(str).eq("Sí").to_numpy(),
    })
    datos["anio"] = datos["mes"].str[:4].astype(int)
    return datos.sort_values(["mes", "pais"]).reset_index(drop=True)


def cifras(brotes):
    total = len(brotes)
    return {
        "brotes": total, "paises": brotes["iso3"].nunique(),
        "desde": int(brotes["anio"].min()), "hasta": int(brotes["anio"].max()),
        "cronicos": int(brotes["cronica"].eq(1).sum()), "no_cronicos": int(brotes["cronica"].eq(0).sum()),
        "sin_clasificar": int(brotes["cronica"].isna().sum()),
        "en_curso": int(brotes["en_curso"].sum()),
        "cronicos_en_curso": int((brotes["en_curso"] & brotes["cronica"].eq(1)).sum()),
    }


def por_decada(brotes):
    """Brotes que empiezan en cada década: crónicos, no crónicos y sin clasificar."""
    decadas = (brotes["anio"] // 10) * 10
    tabla = pd.DataFrame({
        "cronicos": brotes["cronica"].eq(1).groupby(decadas).sum(),
        "no_cronicos": brotes["cronica"].eq(0).groupby(decadas).sum(),
        "sin_clasificar": brotes["cronica"].isna().groupby(decadas).sum(),
    }).astype(int)
    ultimo = int(brotes["anio"].max())
    tabla["etiqueta"] = [f"{d}–{str(min(d + 9, ultimo))[-2:]}" for d in tabla.index]
    tabla["total"] = tabla[["cronicos", "no_cronicos", "sin_clasificar"]].sum(axis=1)
    return tabla


def por_anio(brotes):
    """Brotes que empiezan cada año, de 1961 a 2022 (los años sin brotes valen 0)."""
    anios = range(int(brotes["anio"].min()), int(brotes["anio"].max()) + 1)
    grupos = brotes.groupby("anio")
    filas = []
    for anio in anios:
        del_anio = grupos.get_group(anio) if anio in grupos.groups else brotes.iloc[0:0]
        filas.append({"Año": anio, "Brotes de inflación alta": len(del_anio),
                      "Crónicos": int(del_anio["cronica"].eq(1).sum()), "No crónicos": int(del_anio["cronica"].eq(0).sum()),
                      "Sin clasificar": int(del_anio["cronica"].isna().sum())})
    return pd.DataFrame(filas)


def filtrar(brotes, region=TODAS_REGIONES, pais=TODOS_PAISES, clasificacion="Todos"):
    datos = brotes
    if region != TODAS_REGIONES:
        datos = datos[datos["region"].eq(region)]
    if pais != TODOS_PAISES:
        datos = datos[datos["pais"].eq(pais)]
    if clasificacion != "Todos":
        codigo = {"Crónico": 1, "No crónico": 0}.get(clasificacion)
        datos = datos[datos["cronica"].isna()] if codigo is None else datos[datos["cronica"].eq(codigo)]
    return datos


def texto_clase(brote):
    return CLASES[None if pd.isna(brote["cronica"]) else int(brote["cronica"])][1]


# --- Presentación ------------------------------------------------------------

def _estilos():
    st.markdown(
        f"""
        <style>
        .ic-kpis {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }}
        .ic-hallazgos {{ font-size: 0.95rem; line-height: 1.6; color: #2b2b2b; max-width: 62rem; margin: 0 0 1.6rem 0;
                         padding-left: 1.2rem; }}
        .ic-hallazgos li {{ margin-bottom: 0.35rem; }}
        .ic-hallazgos b {{ color: #000000; }}
        .ic-leyenda {{ display: flex; flex-wrap: wrap; gap: 0.35rem 1.1rem; align-items: center; font-size: 0.8rem;
                       color: #2b2b2b; margin: 0.2rem 0 0.3rem 0; }}
        .ic-leyenda span {{ display: inline-flex; align-items: center; gap: 0.3rem; white-space: nowrap; }}
        .ic-nota-grilla {{ font-size: 0.8rem; color: #545454; margin: 0 0 0.4rem 0; }}
        .ic-grilla-marco {{ max-height: 560px; overflow: auto; border: 1px solid #E3E3E3; border-radius: 8px;
                            margin-bottom: 1.9rem; }}
        .ic-grilla {{ border-collapse: collapse; font-size: 0.82rem; width: 100%; }}
        .ic-grilla th {{ position: sticky; top: 0; background: #F7F7F7; font-weight: 600; color: #545454;
                         padding: 0.35rem 0.5rem; text-align: left; border-bottom: 1px solid #E3E3E3; z-index: 1; }}
        .ic-grilla td {{ padding: 0.22rem 0.5rem; border-bottom: 1px solid #F2F2F2; vertical-align: middle; }}
        .ic-grilla td:first-child, .ic-grilla th:first-child {{ white-space: nowrap; padding-right: 1rem; position: sticky;
                                                               left: 0; background: #FFFFFF; z-index: 1; }}
        .ic-grilla th:first-child {{ background: #F7F7F7; z-index: 2; }}
        .ic-grilla td.ic-celda {{ min-width: 3.2rem; line-height: 0; }}
        .ic-grilla th {{ white-space: nowrap; }}
        .ic-g {{ display: inline-block; position: relative; width: 9px; height: 9px; margin: 1px 2px 1px 0;
                 border: 1.5px solid {CRONICO}; cursor: pointer; outline: none; vertical-align: middle; }}
        .ic-g.cr {{ background: {CRONICO}; }}
        .ic-g.sc {{ border: 1.5px solid {SIN_CLASIFICAR}; background: #e9eaea; }}
        .ic-g.ec {{ box-shadow: 0 0 0 1.5px #000000; }}
        /* La fecha de cada brote, visible al tocar (foco) o al pasar el cursor: el «title» no se ve en el celular. */
        .ic-g[data-t]:hover::after, .ic-g[data-t]:focus::after {{
            content: attr(data-t); position: absolute; left: 50%; bottom: 150%; transform: translateX(-50%);
            background: #FFFFFF; color: #000000; border: 1px solid #D0D0D0; border-radius: 4px; padding: 3px 6px;
            font-size: 0.75rem; line-height: 1.3; white-space: nowrap; font-style: normal; z-index: 5;
            box-shadow: 0 1px 4px rgba(0,0,0,0.12); }}
        .ic-g:focus {{ box-shadow: 0 0 0 2px {utils.COLOR_SLIDER_BORDE}; }}
        .ic-tabla-marco {{ max-height: 520px; overflow: auto; border: 1px solid #E3E3E3; border-radius: 8px;
                           margin-bottom: 0.4rem; }}
        .ic-tabla {{ width: 100%; border-collapse: collapse; font-size: 0.86rem; }}
        .ic-tabla th {{ position: sticky; top: 0; background: #F7F7F7; text-align: left; font-weight: 600; color: #31333F;
                        padding: 0.45rem 0.7rem; border-bottom: 1px solid #E3E3E3; z-index: 1; }}
        .ic-tabla td {{ padding: 0.38rem 0.7rem; border-bottom: 1px solid #EFEFEF; color: #2b2b2b; vertical-align: top; }}
        .ic-tabla td.ic-fecha {{ font-variant-numeric: tabular-nums; white-space: nowrap; }}
        .ic-tabla .ic-clase {{ white-space: nowrap; }}
        .ic-pie-tabla {{ font-size: 0.8rem; color: #6b6b6b; margin: 0 0 1.9rem 0; }}
        .ic-encabezado-tabla {{ display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; flex-wrap: wrap; }}
        .ic-encabezado-tabla small {{ color: #6b6b6b; font-size: 0.85rem; }}
        .ic-definiciones .iiep-definiciones {{ max-width: 62rem; }}
        .ic-definiciones a {{ color: {utils.COLOR_SLIDER_BORDE}; font-weight: 600; text-decoration: none; }}
        .st-key-iiep_descargas div[data-testid="stLinkButton"] a {{
            background-color: #FFFFFF !important; border: 1.5px solid {utils.COLOR_SLIDER_BORDE} !important;
            white-space: nowrap; }}
        .st-key-iiep_descargas div[data-testid="stLinkButton"] a p {{ color: {utils.COLOR_SLIDER_BORDE} !important; }}
        @media (max-width: 900px) {{
            .ic-kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        @media (max-width: 640px) {{
            .ic-tabla .ic-region {{ display: none; }}
            .ic-tabla .ic-largo {{ display: none; }}
            .ic-grilla td:first-child, .ic-grilla th:first-child {{ max-width: 7rem; white-space: normal;
                                                                   padding-right: 0.4rem; }}
            .ic-grilla th, .ic-grilla td {{ padding-left: 0.3rem; padding-right: 0.3rem; }}
            .ic-grilla td.ic-celda {{ min-width: 30px; }}
            .ic-grilla .ic-dec {{ display: block; }}
            .ic-tabla {{ font-size: 0.8rem; }}
            .ic-tabla th, .ic-tabla td {{ padding-left: 0.3rem; padding-right: 0.3rem; }}
            .ic-tabla th {{ white-space: nowrap; }}
            .st-key-ic_brotes_clase [data-testid="stButtonGroup"] > div {{ flex-wrap: wrap; row-gap: 0.3rem; }}
            .st-key-ic_brotes_clase [data-testid="stButtonGroup"] button {{ padding-left: 0.55rem; padding-right: 0.55rem; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _cabecera(grupo):
    import view_iiep
    st.button("← Indicadores IIEP", key="iiep_volver", on_click=view_iiep._cerrar)
    enlace = (f" <a href='{DOCUMENTO}' target='_blank' rel='noopener noreferrer'>Ver el documento de trabajo (PDF) ↗</a>")
    st.markdown(
        f"<div class='iiep-cabecera' style='--acento:{grupo.color}'>"
        f"<div class='iiep-grupo-titulo'>{view_iiep.titulo_html(grupo.titulo)}</div>"
        f"<div class='iiep-grupo-autores'>{escape(grupo.autores)}</div>"
        f"<div class='iiep-grupo-descripcion'>{escape(grupo.descripcion)}{enlace}</div>"
        f"<div class='iiep-cita'><b>Cómo citar:</b> {escape(grupo.cita)}</div></div>",
        unsafe_allow_html=True,
    )


def _tarjetas(c):
    pct = lambda n: round(100 * n / c["brotes"]) if c["brotes"] else 0
    tarjetas = (
        ("Brotes de inflación alta", c["brotes"],
         f"en {c['paises']} países, {c['desde']}–{c['hasta']}; {c['sin_clasificar']} sin clasificar", "#545454"),
        ("Se volvieron crónicos", c["cronicos"], f"{pct(c['cronicos'])}\u00a0% · duraron más de dos años", CRONICO),
        ("No crónicos", c["no_cronicos"], f"{pct(c['no_cronicos'])}\u00a0% · duraron menos de dos años",
         NO_CRONICO),
        ("Crónicos en curso", c["cronicos_en_curso"], "seguían abiertos a fines de 2025", "#000000"),
    )
    html = "".join(
        f"<div class='iiep-kpi' style='--color:{color}'><div class='iiep-kpi-nombre'>{escape(nombre)}</div>"
        f"<div class='iiep-kpi-valor'>{valor}</div><div class='iiep-kpi-pie'>{escape(pie)}</div></div>"
        for nombre, valor, pie, color in tarjetas
    )
    st.markdown(f"<div class='iiep-kpis ic-kpis'>{html}</div>", unsafe_allow_html=True)


PLURAL_CLASE = {"Crónico": "Crónicos", "No crónico": "No crónicos", "Sin clasificar": "Sin clasificar"}


def texto_filtro(region, pais, clasificacion, n):
    """Subtítulo de la tabla: qué se filtró y cuántos quedan («América Latina · Crónicos · 30 brotes»).
    El país, si hay, reemplaza a la región."""
    partes = [pais] if pais != TODOS_PAISES else [region] if region != TODAS_REGIONES else []
    if clasificacion != "Todos":
        partes.append(PLURAL_CLASE[clasificacion])
    return " · ".join([*partes, f"{n} brote{'' if n == 1 else 's'}"])


def figura_decadas(tabla):
    fig = go.Figure()
    for columna, nombre, color in (("cronicos", "Crónicos", CRONICO), ("no_cronicos", "No crónicos", NO_CRONICO),
                                   ("sin_clasificar", "Sin clasificar", "#c4c7c7")):
        fig.add_trace(go.Bar(
            x=tabla["etiqueta"], y=tabla[columna], name=nombre, marker=dict(color=color, line=dict(color="#FFFFFF", width=2)),
            customdata=tabla["total"], hovertemplate=f"%{{x}} · %{{y}} brotes {nombre.lower()} de %{{customdata}}<extra></extra>",
        ))
    fig.add_trace(go.Scatter(x=tabla["etiqueta"], y=tabla["total"], mode="text", text=tabla["total"],
                             textposition="top center", hoverinfo="skip", showlegend=False,
                             textfont=dict(size=12, color="#000000")))
    fig.update_layout(
        barmode="stack", bargap=0.35, height=300, margin=dict(l=0, r=14, t=36, b=10), separators=",.",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", hovermode="closest",
        font=dict(family="Poppins, sans-serif", color="#000000", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0, font=dict(size=12),
                    traceorder="normal"),
        hoverlabel=dict(bgcolor="#FFFFFF", font=dict(color="#000000")),
    )
    # Décadas horizontales en dos renglones («1960» y «–69»): entran en el celular sin girar ni pisarse.
    fig.update_xaxes(fixedrange=True, showgrid=False, tickangle=0, tickfont=dict(size=10),
                     tickvals=list(tabla["etiqueta"]), ticktext=[e.replace("–", "<br>–") for e in tabla["etiqueta"]])
    fig.update_yaxes(fixedrange=True, showgrid=True, gridcolor="#EFEFEF", range=[0, tabla["total"].max() * 1.18])
    return fig


def grilla_html(brotes):
    """Una fila por país (alfabético) y una columna por década; un cuadrito por brote, con su fecha al tocar."""
    decadas = sorted((brotes["anio"] // 10 * 10).unique())
    ultimo = int(brotes["anio"].max())
    # En el celular, «–69» va en un segundo renglón: la columna queda del ancho de «1960».
    cabecera = "".join(f"<th>{d}<span class='ic-dec'>–{str(min(d + 9, ultimo))[-2:]}</span></th>" for d in decadas)
    filas = []
    for pais, grupo in sorted(brotes.groupby("pais"), key=lambda par: par[0]):
        celdas = []
        for decada in decadas:
            glifos = []
            for b in grupo[grupo["anio"] // 10 * 10 == decada].to_dict("records"):
                css, texto = CLASES[None if pd.isna(b["cronica"]) else int(b["cronica"])]
                css += " ec" if b["en_curso"] else ""
                detalle = f"{pais}: {mes_corto(b['mes'])} ({texto.lower()}{', en curso' if b['en_curso'] else ''})"
                rotulo = escape(detalle, quote=True)
                glifos.append(f"<i class='ic-g {css}' tabindex='0' role='img' aria-label='{rotulo}' data-t='{rotulo}'></i>")
            celdas.append(f"<td class='ic-celda'>{''.join(glifos)}</td>")
        filas.append(f"<tr><td>{escape(pais)}</td>{''.join(celdas)}</tr>")
    return (f"<div class='ic-grilla-marco'><table class='ic-grilla'><thead><tr><th>País</th>{cabecera}</tr></thead><tbody>"
            + "".join(filas) + "</tbody></table></div>")


def tabla_html(brotes):
    if brotes.empty:
        return "<div class='iiep-nota'>No hay brotes con este filtro.</div>"
    filas = []
    for b in brotes.to_dict("records"):
        css, texto = CLASES[None if pd.isna(b["cronica"]) else int(b["cronica"])]
        filas.append(
            f"<tr><td class='ic-fecha'>{mes_corto(b['mes'])}</td><td>{escape(b['pais'])}</td>"
            f"<td class='ic-region'>{escape(b['region'])}</td>"
            f"<td class='ic-clase'><i class='ic-g {css}'></i> {texto}</td><td>{'Sí' if b['en_curso'] else ''}</td></tr>"
        )
    return ("<div class='ic-tabla-marco'><table class='ic-tabla'><thead><tr><th>Mes</th><th>País</th>"
            "<th class='ic-region'>Región</th><th>Clasificación</th><th>En curso<span class='ic-largo'> a fines de 2025</span></th></tr></thead><tbody>"
            + "".join(filas) + "</tbody></table></div>")


def tablas_descarga(brotes, armado=""):
    """Las hojas del Excel: Brotes, Brotes por año y Definiciones."""
    hoja_brotes = pd.DataFrame({
        "País": brotes["pais"], "ISO3": brotes["iso3"], "País en la planilla": brotes["pais_original"],
        "Región": brotes["region"], "Mes": brotes["mes"],
        "Clasificación": [texto_clase(b) for _, b in brotes.iterrows()],
        "En curso a fines de 2025": ["Sí" if e else "No" for e in brotes["en_curso"]],
    })
    definiciones = [("Cómo citar", CITA), ("Documento", DOCUMENTO), *DEFINICIONES, ("Armado", armado)]
    return {"Brotes": hoja_brotes, "Brotes por año": por_anio(brotes),
            "Definiciones": pd.DataFrame(definiciones, columns=["Concepto", "Definición"])}


ANCHOS = {"Brotes": (30, 6, 30, 48, 9, 16, 22), "Brotes por año": (7, 24, 10, 12, 14), "Definiciones": (36, 120)}


def excel(brotes, armado=""):
    """Libro de descarga, con anchos fijos y la fila de títulos inmovilizada; meses como texto «aaaa-mm»."""
    from openpyxl.styles import Alignment
    from openpyxl.utils import get_column_letter
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as escritor:
        for nombre, tabla in tablas_descarga(brotes, armado).items():
            tabla.to_excel(escritor, sheet_name=nombre, index=False)
            hoja = escritor.sheets[nombre]
            hoja.freeze_panes = "A2"
            for posicion, ancho in enumerate(ANCHOS[nombre], 1):
                hoja.column_dimensions[get_column_letter(posicion)].width = ancho
            if nombre == "Definiciones":
                for (celda,) in hoja.iter_rows(min_row=2, min_col=2, max_col=2):
                    celda.alignment = Alignment(wrap_text=True, vertical="top")
    return salida.getvalue()


def csv_brotes(brotes):
    return _csv(pd.DataFrame({
        "mes": brotes["mes"], "pais": brotes["pais"], "iso3": brotes["iso3"], "pais_planilla": brotes["pais_original"],
        "region": brotes["region"], "cronica": brotes["cronica"].astype("Int64"),
        "en_curso": brotes["en_curso"].astype(int),
    }))


@st.cache_data(show_spinner=False)
def _excel(brotes, armado):
    return excel(brotes, armado)


def _definiciones():
    items = "".join(f"<dt>{escape(concepto)}</dt><dd>{escape(texto)}</dd>" for concepto, texto in DEFINICIONES)
    items += (f"<dt>Fuente</dt><dd>{escape(CITA)} <a href='{DOCUMENTO}' target='_blank' rel='noopener noreferrer'>"
              "Ver el documento de trabajo (PDF) ↗</a></dd>")
    st.markdown(f"<div class='ic-definiciones'><dl class='iiep-definiciones'>{items}</dl></div>", unsafe_allow_html=True)


def _leyenda_cuadritos():
    st.markdown(
        "<div class='ic-leyenda'><span><i class='ic-g cr'></i> crónico</span><span><i class='ic-g nc'></i> no crónico"
        "</span><span><i class='ic-g sc'></i> sin clasificar</span><span><i class='ic-g cr ec'></i> en curso a fines de "
        "2025</span></div>", unsafe_allow_html=True)


def mostrar(grupo, df_index):
    """Detalle del grupo: ``view_iiep._detalle`` le pasa el control por ``pagina="inflacion-cronica"``."""
    _estilos()
    _cabecera(grupo)
    try:
        hoja = utils.load_data_sheets((HOJA_BROTES,))[HOJA_BROTES]
    except ValueError:
        st.info("Los brotes todavía no están en la base publicada.")
        return
    brotes = preparar_brotes(hoja)
    if brotes.empty:
        st.info("No hay brotes en la base publicada.")
        return
    c = cifras(brotes)

    _seccion("En cifras")
    _tarjetas(c)
    _seccion("Qué encontró")
    st.markdown("<ul class='ic-hallazgos'>" + "".join(f"<li><b>{escape(a)}</b>{escape(b)}</li>" for a, b in HALLAZGOS)
                + "</ul>", unsafe_allow_html=True)

    _seccion("Cuándo empezaron")
    st.markdown(
        f"<div class='iiep-nota'>Brotes que empezaron en cada década, en los {c['paises']} países del catálogo. Los picos: "
        "1973–74 (35 brotes, el shock del petróleo), 1979–80 (22), 1994 (la devaluación del franco CFA) y 2008 (21 "
        f"países). La década de 2020 llega hasta {c['hasta']}.</div>", unsafe_allow_html=True)
    barras, _ = st.columns([2, 1])
    with barras:
        st.plotly_chart(figura_decadas(por_decada(brotes)), width="stretch", config=CONFIG, key="ic_decadas")

    _seccion("País por país")
    _leyenda_cuadritos()
    st.markdown("<div class='ic-nota-grilla'>Un cuadrito por brote, en la década en que empezó. Tocá o pasá el cursor "
                "por un cuadrito para ver la fecha.</div>", unsafe_allow_html=True)
    st.markdown(grilla_html(brotes), unsafe_allow_html=True)

    region = st.session_state.get("ic_brotes_region", TODAS_REGIONES)
    pais = st.session_state.get("ic_brotes_pais", TODOS_PAISES)
    clasificacion = st.session_state.get("ic_brotes_clase") or "Todos"
    filtrados = filtrar(brotes, region, pais, clasificacion)
    detalle = "todos" if len(filtrados) == len(brotes) else texto_filtro(region, pais, clasificacion, len(filtrados))
    st.markdown(f"<div class='iiep-seccion ic-encabezado-tabla'><span>Los {c['brotes']} brotes</span>"
                f"<small>{escape(detalle)}</small></div>", unsafe_allow_html=True)
    filtros = st.columns([1.3, 1.3, 2.2], gap="small")
    with filtros[0]:
        regiones = [TODAS_REGIONES, *sorted(brotes["region"].unique())]
        st.selectbox("Región", regiones, key="ic_brotes_region")
    with filtros[1]:
        de_la_region = brotes if region == TODAS_REGIONES else brotes[brotes["region"].eq(region)]
        paises = [TODOS_PAISES, *sorted(de_la_region["pais"].unique())]
        if st.session_state.get("ic_brotes_pais") not in paises:
            st.session_state["ic_brotes_pais"] = TODOS_PAISES
        st.selectbox("País", paises, key="ic_brotes_pais")
    with filtros[2]:
        st.segmented_control("Clasificación", CLASIFICACIONES, default="Todos", key="ic_brotes_clase")
    st.markdown(tabla_html(filtrados), unsafe_allow_html=True)
    st.markdown("<div class='ic-pie-tabla'>Ordenados por fecha. Región: clasificación actual del Banco Mundial.</div>",
                unsafe_allow_html=True)

    with st.container(key="iiep_descargas"):
        botones = st.columns([1.1, 1.1, 1.8, 1], gap="small")
        with botones[0]:
            st.download_button(
                "Datos (Excel)", data=_excel(brotes, pd.Timestamp.today().strftime("%Y-%m-%d")),
                icon=":material/download:", file_name="IIEP_inflaciones_cronicas.xlsx", width="stretch",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="ic_brotes_excel",
            )
        with botones[1]:
            st.download_button("Brotes (CSV)", data=csv_brotes(brotes), icon=":material/download:",
                               file_name="IIEP_inflaciones_cronicas_brotes.csv", mime="text/csv", width="stretch",
                               key="ic_brotes_csv")
        with botones[2]:
            st.link_button("Ver el documento de trabajo (PDF) ↗", DOCUMENTO, width="stretch")

    with st.expander("Definiciones y fuentes"):
        _definiciones()
