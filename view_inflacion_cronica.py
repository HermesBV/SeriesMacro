"""Indicadores IIEP: Inflaciones crónicas y programas de estabilización.

Página propia del grupo ``inflacion-cronica`` de ``view_iiep`` (no es una serie de tiempo): los 46
programas de estabilización de Palazzo, Rapetti y Waldman (2025) en una línea de tiempo por país, con
la inflación anual de fondo y los brotes de inflación alta; la tabla filtrable de los programas; los
brotes del mundo por década; descargas y definiciones.

Lee de la base publicada: las hojas de eventos ``IIEP Inflacion programas`` e ``IIEP Inflacion brotes``
y la hoja ``BM Inflacion anual A`` (SeriesScraper: ``semilla_IIEP_inflacion_cronica.py`` y
``scraper_BM_inflacion_anual.py``).
"""
from html import escape
import io
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import utils

CODIGO = "iiep-inflacion-cronica"
HOJA_PROGRAMAS = "IIEP Inflacion programas"
HOJA_BROTES = "IIEP Inflacion brotes"
HOJA_INFLACION = "BM Inflacion anual A"
# Acento de la ficha: un marrón que no se confunde con el rojo de Restricción (#bc2f29) en el mosaico.
ACENTO = "#8a5a2b"
DOI = "https://doi.org/10.1080/13600818.2025.2544259"
MPRA = "https://mpra.ub.uni-muenchen.de/123716/"
WALDMAN = "https://aaep.org.ar/works/works2024/4771.pdf"
HKO = "https://www.worldbank.org/en/research/brief/inflation-database"
AUTORES = "Gabriel Palazzo, Martín Rapetti y Joaquín Waldman"
CITA = (
    "Palazzo, G., Rapetti, M. y Waldman, J. (2025). «Stabilization programs in chronic-inflation countries: "
    "evidence from Latin America». Oxford Development Studies, 53(4), 407–441. "
    "https://doi.org/10.1080/13600818.2025.2544259"
)
CITA_WALDMAN = (
    "Waldman, J. (2024). «Chronic inflation and the costs of not addressing an upsurge in time». Anales de la LIX "
    "Reunión Anual de la AAEP, N.º 4771. https://aaep.org.ar/works/works2024/4771.pdf"
)
ORIGEN_BROTES = (
    "Planilla de los autores, con el criterio de Waldman (2024); el documento de 2024 cuenta 332 brotes en 125 países, "
    "así que parece otra versión del catálogo."
)
PERIODO_PAPER = "1970–2020"
RESUMEN = "46 intentos de frenar la inflación en 13 países de América Latina, 1970–2020: cuáles funcionaron y cuáles no."
DESCRIPCION = (
    "Los 46 programas con que 13 países de América Latina intentaron frenar la inflación crónica entre 1970 y 2020, "
    "clasificados según si lograron bajarla de forma duradera, transitoria o si fracasaron, junto con 286 brotes de "
    "inflación alta registrados en 105 países desde 1961 (planilla de los autores, con el criterio de Waldman, 2024). "
    "Para el paper, un país tiene inflación crónica si su inflación interanual promedió más de 20 % en los dos años previos."
)
META = "46 programas en 13 países · 286 brotes de inflación alta en 105 países"

# Colores (propuesta de diseño, validados con dataviz): forma y relleno dicen el resultado.
COLORES = {"duradera": "#049c82", "transitoria": "#3774AC", "fracaso": "#2b2b2b"}
CRONICO = "#b4472b"
SIN_CLASIFICAR = "#6b6b6b"
SIN_DATO = "#b9bec0"   # trazo del rayado de los años sin dato
RIEL = "#eef0f0"
GRILLA = "#e6e8e8"
# Inflación anual: menos de 20 %, 20–50, 50–100, 100–1.000, más de 1.000 %.
CORTES = (20, 50, 100, 1000)
CLASES = ((RIEL, "menos de 20 %"), ("#ec9f74", "20 a 50 %"), ("#d96f43", "50 a 100 %"), ("#b4472b", "100 a 1.000 %"),
          ("#70251a", "más de 1.000 %"))
RESULTADOS = {"Duradera": "duradera", "Transitoria": "transitoria", "Fracaso": "fracaso"}
NOMBRE_RESULTADO = {"duradera": "Estabilización duradera", "transitoria": "Estabilización transitoria",
                    "fracaso": "Fracaso"}
GLIFO = {"duradera": "●", "transitoria": "◉", "fracaso": "○"}
CORTOS = {"República Dominicana": "Rep. Dominicana"}
# Rótulo de la estabilización duradera de cada país; los sin nombre, con el año.
ROTULOS = {"ARG": "Convertibilidad", "BOL": "Nueva Política Económica", "BRA": "Plan Real", "CHL": "Tablita",
           "ECU": "Dolarización", "MEX": "Pacto de Solidaridad", "NIC": "Plan Lacayo", "VEN": "Agenda Venezuela"}
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
PERIODOS = {"1960–2025": (1959.4, 2026.0), "1980–1995": (1979.9, 1995.99)}
# Programas cuya ancla deduce la página (la nota 10 nombra «Bolivia-1985» y «Nicaragua-1988» sin el mes).
ANCLA_INFERIDA = {16, 17, 35, 36}
# Años con la advertencia de Nicaragua (serie del FMI corrida un año): se marcan con †.
NICARAGUA_DUDOSA = range(1985, 1992)
ARGENTINA_INDEC = range(2007, 2016)
NOTA_ARGENTINA = ("Argentina 2007–2013: IPC oficial del INDEC intervenido, que subestima la inflación. 2014–2015: Ha, "
                  "Kose y Ohnsorge traen valores de otra fuente, no documentada.")
NOTA_NICARAGUA = ("Nicaragua 1985–1991: la serie del FMI (vía Ha, Kose y Ohnsorge) parece corrida un año; la CEPAL "
                  "ubica el pico de la hiperinflación en 1988 (≈14.450 %) y no en 1987, y da ≈2.945 % para 1991.")
NOTA_ANIO_ANTERIOR = ("Promedio del año calendario anterior al lanzamiento (Banco Mundial). No es la medida del "
                      "paper, que usa la inflación interanual mensual.")
MARCA_NICARAGUA = "†"
FUENTE_BROTES = "brotes: planilla de los autores, con el criterio de Waldman (2024)"
COLUMNA_ANTERIOR = "Inflación del año anterior (promedio anual)"
NOTA_TABLA = (f"{COLUMNA_ANTERIOR}: {NOTA_ANIO_ANTERIOR} † {NOTA_NICARAGUA} Las anclas de Bolivia 1985 y Nicaragua 1988 "
              "son inferidas: el paper no da el mes.")
ORDENES = ("Estabilización duradera", "Cantidad", "Nombre")
TODOS = "Todos los países"
ALTO_CARRIL = 38
HALLAZGOS = (
    ("Fracasar es lo más común.", " Sólo 12 de los 46 programas bajaron la inflación de forma duradera; 8 la bajaron "
     "por un tiempo y 26 no lograron una baja significativa."),
    ("El tipo de cambio hace de ancla.", " En todos los programas el tipo de cambio se desacelera antes y más rápido que los "
     "precios, y la moneda se aprecia en términos reales, aunque el programa haya elegido otra ancla."),
    ("Los que duran empiezan más sólidos.", " Arrancan con mejores cuentas fiscales y externas, muchas veces después "
     "de ajustes con caídas fuertes del PBI, y mantienen el equilibrio fiscal varios años."),
    ("Al principio se crece, pero el sector externo empeora.", " Estabilizar suele impulsar la actividad y deteriorar "
     "la cuenta corriente."),
    ("Las transitorias terminan en devaluación,", " y la mitad de las duraderas desemboca años después en una crisis "
     "cambiaria, aunque ya hayan dejado atrás la inflación crónica."),
)


# --- Datos -------------------------------------------------------------------

def _anio_decimal(mes):
    anio, numero_mes = (int(parte) for parte in str(mes)[:7].split("-"))
    return anio + (numero_mes - 1) / 12


def preparar_programas(hoja):
    """La hoja de programas de la base: una fila por programa, con el resultado en minúscula y el año decimal."""
    if hoja is None or hoja.empty:
        return pd.DataFrame()
    datos = pd.DataFrame({
        "n": pd.to_numeric(hoja["N.º"], errors="coerce").astype(int),
        "pais": hoja["País"].astype(str), "iso3": hoja["ISO3"].astype(str), "mes": hoja["Mes"].astype(str).str[:7],
        "nombre": hoja["Programa"].fillna("").astype(str).str.strip(),
        "resultado": hoja["Resultado"].map(RESULTADOS),
        "ancla": hoja["Ancla"].fillna("").astype(str).str.strip().str.lower(),
    })
    if "Ancla inferida" in hoja:
        datos["inferida"] = hoja["Ancla inferida"].fillna("").astype(str).str.strip().eq("Sí").to_numpy()
    else:   # bases anteriores a la columna
        datos["inferida"] = datos["n"].isin(ANCLA_INFERIDA)
    datos["x"] = datos["mes"].map(_anio_decimal)
    return datos.sort_values("n").reset_index(drop=True)


def preparar_brotes(hoja):
    if hoja is None or hoja.empty:
        return pd.DataFrame()
    clases = {"Crónico": 1, "No crónico": 0}
    datos = pd.DataFrame({
        "mes": hoja["Mes"].astype(str).str[:7], "pais": hoja["País"].astype(str), "iso3": hoja["ISO3"].astype(str),
        "region": hoja["Región"].astype(str), "pais_original": hoja["País en la planilla"].astype(str),
        "cronica": hoja["Clasificación"].map(clases),
    })
    datos["x"] = datos["mes"].map(_anio_decimal)
    datos["anio"] = datos["mes"].str[:4].astype(int)
    return datos.sort_values(["mes", "pais"]).reset_index(drop=True)


def preparar_inflacion(hoja, paises):
    """Hoja ancha del Banco Mundial -> (iso3, anio) -> (valor, fuente). ``paises``: nombre -> ISO3."""
    if hoja is None or hoja.empty:
        return {}
    anios = pd.to_datetime(hoja.iloc[:, 0], errors="coerce").dt.year
    vacia = pd.Series([""] * len(hoja))
    valores = {}
    for nombre, iso3 in paises.items():
        if nombre not in hoja:
            continue
        # Una columna «Fuente: <país>»; las bases anteriores traían una sola «Fuente» por año.
        fuentes = hoja.get(f"Fuente: {nombre}", hoja.get("Fuente", vacia)).fillna("")
        for anio, valor, fuente in zip(anios, pd.to_numeric(hoja[nombre], errors="coerce"), fuentes):
            if pd.notna(anio) and pd.notna(valor):
                valores[(iso3, int(anio))] = (float(valor), str(fuente))
    return valores


def clase(valor):
    """0 (menos de 20 %) a 4 (más de 1.000 %); None sin dato."""
    if valor is None or pd.isna(valor):
        return None
    return sum(valor >= corte for corte in CORTES)


def orden_paises(programas, criterio):
    """ISO3 de arriba hacia abajo: por la fecha de la estabilización duradera (sin duradera al final), por
    cantidad de programas o por nombre."""
    por_pais = programas.groupby("iso3").agg(pais=("pais", "first"), cantidad=("n", "size"))
    if criterio == "Cantidad":
        return por_pais.sort_values(["cantidad", "pais"], ascending=[False, True]).index.tolist()
    if criterio == "Nombre":
        return por_pais.sort_values("pais").index.tolist()
    duraderas = programas[programas["resultado"].eq("duradera")].groupby("iso3")["x"].min()
    clave = por_pais.assign(duradera=duraderas.reindex(por_pais.index).fillna(9999),
                            primero=programas.groupby("iso3")["n"].min())
    return clave.sort_values(["duradera", "primero"]).index.tolist()


def cifras(programas, brotes):
    resultados = programas["resultado"].value_counts()
    return {
        "programas": len(programas), "paises": programas["iso3"].nunique(),
        "desde": int(programas["mes"].min()[:4]), "hasta": int(programas["mes"].max()[:4]),
        "duradera": int(resultados.get("duradera", 0)), "transitoria": int(resultados.get("transitoria", 0)),
        "fracaso": int(resultados.get("fracaso", 0)),
        "sin_duradera": sorted(set(programas["pais"]) - set(programas.loc[programas["resultado"].eq("duradera"), "pais"])),
        "brotes": len(brotes), "paises_brotes": brotes["iso3"].nunique() if len(brotes) else 0,
        "cronicos": int(brotes["cronica"].eq(1).sum()) if len(brotes) else 0,
        "desde_brotes": int(brotes["anio"].min()) if len(brotes) else None,
        "hasta_brotes": int(brotes["anio"].max()) if len(brotes) else None,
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


# --- Formato -----------------------------------------------------------------

def numero(valor, decimales=1):
    import view_iiep
    return view_iiep.numero(valor, decimales)


def mes_largo(mes):
    anio, numero_mes = str(mes)[:7].split("-")
    return f"{MESES[int(numero_mes) - 1]} de {anio}"


def mes_corto(mes):
    anio, numero_mes = str(mes)[:7].split("-")
    return f"{numero_mes}/{anio}"


def texto_ancla(programa):
    """«Tipo de cambio» u «Otra», con «(inferida)» donde el paper no lo dice (como la v2)."""
    texto = {"cambiaria": "Tipo de cambio", "otra": "Otra"}.get(programa["ancla"], "")
    inferida = programa.get("inferida", int(programa["n"]) in ANCLA_INFERIDA)
    return f"{texto} (inferida)" if texto and inferida else texto


def inflacion_previa(programa, inflacion):
    anio = int(programa["mes"][:4]) - 1
    return anio, inflacion.get((programa["iso3"], anio), (None, ""))[0]


def dudosa(iso3, anio):
    """True si el año lleva la advertencia de Nicaragua (†)."""
    return iso3 == "NIC" and anio in NICARAGUA_DUDOSA


def marca(iso3, anio):
    return MARCA_NICARAGUA if dudosa(iso3, anio) else ""


def nota_inflacion(iso3, anio):
    """La nota que corresponde a un país y año, o ''."""
    if dudosa(iso3, anio):
        return NOTA_NICARAGUA
    if iso3 == "ARG" and anio in ARGENTINA_INDEC:
        return NOTA_ARGENTINA
    return ""


def texto_inflacion(iso3, anio, valor):
    if valor is None:
        return "s/d"
    return f"{numero(valor)} %{marca(iso3, anio)}"


def tooltip_programa(programa, inflacion):
    nombre = escape(programa["nombre"]) if programa["nombre"] else "Programa sin nombre"
    lineas = [f"<b>{nombre}</b>", f"{escape(programa['pais'])} · {mes_largo(programa['mes'])}",
              f"{GLIFO[programa['resultado']]} {NOMBRE_RESULTADO[programa['resultado']]}"]
    anio, valor = inflacion_previa(programa, inflacion)
    if valor is not None:
        lineas.append(f"Inflación de {anio} (promedio anual): {texto_inflacion(programa['iso3'], anio, valor)}")
        if dudosa(programa["iso3"], anio):
            lineas.append(_partir(f"{MARCA_NICARAGUA} {NOTA_NICARAGUA}"))
    ancla = texto_ancla(programa)
    if ancla:
        lineas.append(f"Ancla: {ancla.lower()}")
    return "<br>".join(lineas)


def _partir(texto, ancho=56):
    """Parte una nota larga en renglones para el tooltip de Plotly (no corta solo)."""
    renglones, actual = [], ""
    for palabra in texto.split():
        if actual and len(actual) + 1 + len(palabra) > ancho:
            renglones.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    renglones.append(actual)
    return "<span style='font-size:11px'>" + "<br>".join(escape(r) for r in renglones) + "</span>"


def tooltip_brote(brote):
    if brote["cronica"] == 1:
        texto = "Empieza un brote de inflación alta<br>que se vuelve crónico"
    elif brote["cronica"] == 0:
        texto = "Empieza un brote de inflación alta<br>no crónico"
    else:
        texto = "Empieza un brote de inflación alta<br>(sin clasificar)"
    return f"<b>{escape(brote['pais'])} · {mes_largo(brote['mes'])}</b><br>{texto}"


def _icono(resultado, tam=14):
    """El glifo del resultado en SVG, igual que en el gráfico."""
    color = COLORES[resultado]
    r = tam / 2
    if resultado == "duradera":
        cuerpo = f"<circle cx='{r}' cy='{r}' r='{r - 1}' fill='{color}'/>"
    else:
        cuerpo = f"<circle cx='{r}' cy='{r}' r='{r - 2}' fill='#fff' stroke='{color}' stroke-width='2'/>"
        if resultado == "transitoria":
            cuerpo += f"<circle cx='{r}' cy='{r}' r='{tam / 6:.1f}' fill='{color}'/>"
    return f"<svg class='ic-icono' width='{tam}' height='{tam}' viewBox='0 0 {tam} {tam}' aria-hidden='true'>{cuerpo}</svg>"


def _triangulo(tipo):
    color = SIN_CLASIFICAR if tipo == "sin" else CRONICO
    relleno = color if tipo == "cronico" else "#fff"
    guion = ""
    return (f"<svg class='ic-icono' width='12' height='10' viewBox='0 0 12 10' aria-hidden='true'><path d='M1 1 H11 L6 9 Z' "
            f"fill='{relleno}' stroke='{color}' stroke-width='1.6' stroke-linejoin='round'{guion}/></svg>")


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
                       color: #2b2b2b; margin: 0.2rem 0 0.1rem 0; }}
        .ic-leyenda span {{ display: inline-flex; align-items: center; gap: 0.3rem; white-space: nowrap; }}
        .ic-leyenda .ic-sep {{ width: 1px; height: 1rem; background: #d0d0d0; }}
        .ic-caja {{ display: inline-block; width: 18px; height: 10px; border-radius: 2px; }}
        .ic-icono {{ flex: none; vertical-align: -2px; }}
        .ic-deslizar {{ display: none; font-size: 0.8rem; color: #6b6b6b; }}
        .ic-tabla-marco {{ border: 1px solid #E3E3E3; border-radius: 8px; margin-bottom: 0.4rem; }}
        .ic-pie-tabla {{ font-size: 0.8rem; color: #6b6b6b; line-height: 1.5; margin: 0 0 1.9rem 0; max-width: 62rem; }}
        .ic-rayado {{ display: inline-block; width: 18px; height: 10px; border-radius: 2px; border: 1px solid #d5d9da;
                      background: repeating-linear-gradient(135deg, #ffffff 0 2px, {SIN_DATO} 2px 3.5px); }}
        .ic-tabla {{ width: 100%; border-collapse: collapse; font-size: 0.86rem; }}
        .ic-tabla th {{ position: sticky; top: 0; background: #F7F7F7; text-align: left; font-weight: 600; color: #31333F;
                        padding: 0.45rem 0.7rem; border-bottom: 1px solid #E3E3E3; z-index: 1; }}
        .ic-tabla td {{ padding: 0.4rem 0.7rem; border-bottom: 1px solid #EFEFEF; color: #2b2b2b; vertical-align: top; }}
        .ic-tabla td.ic-num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
        .ic-tabla td.ic-fecha {{ font-variant-numeric: tabular-nums; white-space: nowrap; }}
        .ic-tabla th.ic-num {{ text-align: right; }}
        .ic-tabla tr.ic-marcada td {{ background: #E6F4F1; }}
        .ic-tabla .ic-tenue {{ color: #8c8c8c; }}
        .ic-tabla .ic-res {{ white-space: nowrap; }}
        .ic-movil, .ic-movil-icono {{ display: none; }}
        .ic-encabezado-tabla {{ display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; flex-wrap: wrap; }}
        .ic-encabezado-tabla small {{ color: #6b6b6b; font-size: 0.85rem; }}
        .ic-grilla-marco {{ max-height: 520px; overflow: auto; }}
        .ic-grilla {{ border-collapse: collapse; font-size: 0.82rem; }}
        .ic-grilla th {{ position: sticky; top: 0; background: #FFFFFF; font-weight: 600; color: #545454; padding: 0.3rem 0.4rem;
                         text-align: left; border-bottom: 1px solid #E3E3E3; }}
        .ic-grilla td {{ padding: 0.22rem 0.4rem; border-bottom: 1px solid #F2F2F2; vertical-align: middle; }}
        .ic-grilla td:first-child {{ white-space: nowrap; padding-right: 1rem; }}
        .ic-grilla td.ic-celda {{ min-width: 3.2rem; line-height: 0; }}
        .ic-g {{ display: inline-block; position: relative; width: 9px; height: 9px; margin: 1px 2px 1px 0;
                 border: 1.5px solid {CRONICO}; cursor: pointer; outline: none; }}
        .ic-g.cr {{ background: {CRONICO}; }}
        .ic-g.sc {{ border: 1.5px solid {SIN_CLASIFICAR}; background: #e9eaea; }}
        /* La fecha de cada brote, visible al tocar (foco) o al pasar el cursor: el «title» no se ve en el celular. */
        .ic-g[data-t]:hover::after, .ic-g[data-t]:focus::after {{
            content: attr(data-t); position: absolute; left: 50%; bottom: 150%; transform: translateX(-50%);
            background: #FFFFFF; color: #000000; border: 1px solid #D0D0D0; border-radius: 4px; padding: 3px 6px;
            font-size: 0.75rem; line-height: 1.3; white-space: nowrap; font-style: normal; z-index: 5;
            box-shadow: 0 1px 4px rgba(0,0,0,0.12); }}
        .ic-g:focus {{ box-shadow: 0 0 0 2px {utils.COLOR_SLIDER_BORDE}; }}
        .ic-grilla-nota {{ font-size: 0.8rem; color: #545454; margin: 0.3rem 0 0.4rem 0; }}
        .ic-definiciones p {{ font-size: 0.86rem; color: #2b2b2b; line-height: 1.55; margin: 0.15rem 0 0.6rem 0; }}
        .ic-definiciones .iiep-definiciones {{ max-width: 62rem; }}
        .ic-notas {{ margin: 0.2rem 0 0 0; padding-left: 1.1rem; }}
        .ic-definiciones a {{ color: {utils.COLOR_SLIDER_BORDE}; font-weight: 600; text-decoration: none; }}
        .st-key-iiep_descargas div[data-testid="stLinkButton"] a {{
            background-color: #FFFFFF !important; border: 1.5px solid {utils.COLOR_SLIDER_BORDE} !important;
            white-space: nowrap; }}
        .st-key-iiep_descargas div[data-testid="stLinkButton"] a p {{ color: {utils.COLOR_SLIDER_BORDE} !important; }}
        @media (max-width: 900px) {{
            .ic-kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        @media (max-width: 640px) {{
            .st-key-ic_marco {{ overflow-x: auto; }}
            .st-key-ic_marco .st-key-ic_linea {{ min-width: 720px; width: 720px; }}
            .ic-deslizar {{ display: block; }}
            .st-key-ic_orden [data-testid="stButtonGroup"] > div,
            .st-key-ic_resultado [data-testid="stButtonGroup"] > div {{ flex-wrap: wrap; row-gap: 0.3rem; }}
            .st-key-ic_orden [data-testid="stButtonGroup"] button,
            .st-key-ic_resultado [data-testid="stButtonGroup"] button {{ padding-left: 0.55rem; padding-right: 0.55rem; }}
            .ic-tabla thead {{ display: none; }}
            .ic-tabla tr {{ display: grid; grid-template-columns: 1fr auto; gap: 0.1rem 0.6rem; padding: 0.45rem 0.6rem;
                            border-bottom: 1px solid #EFEFEF; }}
            .ic-tabla td {{ display: none; padding: 0; border: none; }}
            .ic-tabla td.ic-movil {{ display: block; }}
            .ic-tabla td.ic-movil-icono {{ display: block; text-align: right; }}
            .ic-tabla .ic-sub {{ color: #6b6b6b; font-size: 0.8rem; }}
            .ic-grilla td:first-child, .ic-grilla th:first-child {{ position: sticky; left: 0; background: #FFFFFF; z-index: 1; }}
            .ic-grilla th:first-child {{ z-index: 2; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _cabecera(grupo):
    import view_iiep
    st.button("← Indicadores IIEP", key="iiep_volver", on_click=view_iiep._cerrar)
    enlaces = (f" <a href='{DOI}' target='_blank' rel='noopener noreferrer'>Artículo (Oxford Development Studies) ↗</a>"
               f" · <a href='{MPRA}' target='_blank' rel='noopener noreferrer'>Versión de trabajo (MPRA) ↗</a>")
    st.markdown(
        f"<div class='iiep-cabecera' style='--acento:{grupo.color}'>"
        f"<div class='iiep-grupo-titulo'>{view_iiep.titulo_html(grupo.titulo)}</div>"
        f"<div class='iiep-grupo-autores'>{escape(grupo.autores)}</div>"
        f"<div class='iiep-grupo-descripcion'>{escape(grupo.descripcion)}{enlaces}</div>"
        f"<div class='iiep-cita'><b>Cómo citar:</b> {escape(grupo.cita)}</div></div>",
        unsafe_allow_html=True,
    )


def _seccion(texto, extra=""):
    st.markdown(f"<div class='iiep-seccion'>{escape(texto)}{extra}</div>", unsafe_allow_html=True)


def _tarjetas(c):
    porcentaje = round(100 * c["duradera"] / c["programas"]) if c["programas"] else 0
    sin = (" · uno por país, salvo " + " y ".join(c["sin_duradera"])) if c["sin_duradera"] else ""
    tarjetas = (
        ("Programas de estabilización", c["programas"], f"en {c['paises']} países, {PERIODO_PAPER}", "#545454"),
        ("Lograron una baja duradera", c["duradera"], f"{porcentaje} %{sin}", COLORES["duradera"]),
        ("Fracasaron", c["fracaso"], "no lograron una baja significativa a los 18 meses, o el programa fue reemplazado",
         COLORES["fracaso"]),
        ("Brotes de inflación alta", c["brotes"],
         f"en {c['paises_brotes']} países desde {c['desde_brotes']}; {c['cronicos']} se volvieron crónicos", CRONICO),
    )
    html = "".join(
        f"<div class='iiep-kpi' style='--color:{color}'><div class='iiep-kpi-nombre'>{escape(nombre)}</div>"
        f"<div class='iiep-kpi-valor'>{valor}</div><div class='iiep-kpi-pie'>{escape(pie)}</div></div>"
        for nombre, valor, pie, color in tarjetas
    )
    st.markdown(f"<div class='iiep-kpis ic-kpis'>{html}</div>", unsafe_allow_html=True)


def _leyenda(con_inflacion):
    """Dos renglones fijos: marcas y brotes; inflación anual con sus clases y «sin dato»."""
    marcas = [f"<span>{_icono(r)} {NOMBRE_RESULTADO[r].replace('Estabilización ', '').capitalize()}</span>"
              for r in ("fracaso", "transitoria", "duradera")]
    marcas += ["<span class='ic-sep'></span>", f"<span>{_triangulo('cronico')} Brote de inflación alta crónico</span>",
               f"<span>{_triangulo('no')} no crónico</span>", f"<span>{_triangulo('sin')} sin clasificar</span>"]
    html = f"<div class='ic-leyenda'>{''.join(marcas)}</div>"
    if con_inflacion:
        clases = ["<span>Inflación anual</span>"]
        clases += [f"<span><i class='ic-caja' style='background:{color}'></i> {texto}</span>" for color, texto in CLASES]
        clases.append("<span><i class='ic-rayado'></i> sin dato</span>")
        html += f"<div class='ic-leyenda'>{''.join(clases)}</div>"
    st.markdown(html, unsafe_allow_html=True)


def figura_linea(programas, brotes, inflacion, orden, periodo, pais=TODOS, resultado="Todos", marcado=None):
    """La línea de tiempo: un carril por país con la franja de inflación, los programas y los brotes."""
    carril = {iso3: posicion for posicion, iso3 in enumerate(orden)}
    nombres = programas.groupby("iso3")["pais"].first()
    cantidades = programas.groupby("iso3").size()
    desde, hasta = PERIODOS[periodo]
    fig = go.Figure()

    # Riel de cada carril, debajo de todo.
    alto = 16 / ALTO_CARRIL
    for iso3, i in carril.items():
        fig.add_shape(type="rect", x0=1960, x1=2026, y0=i - alto / 2, y1=i + alto / 2, layer="below",
                      line=dict(width=0), fillcolor=RIEL)

    # Franja: clase de inflación por país y año; los años sin dato van rayados y el tooltip lo dice.
    anios = list(range(1960, 2026))
    if inflacion:
        z, texto, huecos = [], [], []
        for i, iso3 in enumerate(orden):
            fila_z, fila_t = [], []
            for anio in anios:
                valor, fuente = inflacion.get((iso3, anio), (None, ""))
                fila_z.append(clase(valor))
                lineas = [f"<b>{escape(nombres[iso3])}, {anio}</b>",
                          f"Inflación anual: {texto_inflacion(iso3, anio, valor) if valor is not None else 'sin dato'}"]
                if valor is not None and fuente:
                    lineas.append(f"<span style='font-size:11px'>{escape(_fuente(fuente))}</span>")
                if nota_inflacion(iso3, anio):
                    lineas.append(_partir(nota_inflacion(iso3, anio)))
                fila_t.append("<br>".join(lineas))
                if valor is None:
                    huecos.append((i, anio))
            z.append(fila_z)
            texto.append(fila_t)
        escala = []
        for posicion, (color, _) in enumerate(CLASES):
            escala += [[posicion / 5, color], [(posicion + 1) / 5, color]]
        fig.add_trace(go.Heatmap(
            z=z, x=[a + 0.5 for a in anios], y=list(range(len(orden))), customdata=texto, colorscale=escala,
            zmin=-0.5, zmax=4.5, showscale=False, ygap=ALTO_CARRIL - 16, xgap=0,
            hovertemplate="%{customdata}<extra></extra>", hoverongaps=True,
        ))
        if huecos:
            xs, ys = [], []
            for i, anio in huecos:
                y0, y1 = i - alto / 2, i + alto / 2
                xs += [anio, anio + 1, anio + 1, anio, anio, None]
                ys += [y0, y0, y1, y1, y0, None]
            fig.add_trace(go.Scatter(
                x=xs, y=ys, mode="lines", fill="toself", line=dict(width=0), hoverinfo="skip", showlegend=False,
                fillcolor="rgba(255,255,255,1)", fillpattern=dict(shape="/", fgcolor=SIN_DATO, bgcolor="#FFFFFF",
                                                                  size=6, solidity=0.35),
            ))

    def opacidad(filas, mira_resultado=True):
        valores = []
        for fila in filas:
            visible = pais == TODOS or fila["pais"] == pais
            if mira_resultado and resultado != "Todos":
                visible = visible and fila["resultado"] == RESULTADOS[resultado]
            valores.append(1.0 if visible else 0.22)
        return valores

    # Sólo las marcas del período: en la lupa no asoman medios discos ni rótulos de afuera.
    inicio = float(math.ceil(desde))   # 1980 en la lupa: nada de diciembre de 1979 asomando en el borde
    filas = [f for f in programas.to_dict("records") if inicio <= f["x"] < hasta]
    fig.add_trace(go.Scatter(
        x=[f["x"] for f in filas], y=[carril[f["iso3"]] for f in filas], mode="markers", hoverinfo="skip",
        marker=dict(symbol="circle", size=17, color="#FFFFFF", line=dict(width=0)), showlegend=False,
    ))
    estilos = {
        "fracaso": dict(symbol="circle-open", size=12, line=dict(width=2.2)),
        "transitoria": dict(symbol="circle-open-dot", size=12, line=dict(width=2.2)),
        "duradera": dict(symbol="circle", size=13, line=dict(width=0)),
    }
    for res, estilo in estilos.items():
        grupo = [f for f in filas if f["resultado"] == res]
        if not grupo:
            continue
        ops = opacidad(grupo)
        marcador = dict(**estilo, color=COLORES[res], opacity=ops)
        if marcado is not None:
            marcador["line"] = dict(width=[3.2 if f["n"] == marcado else estilo["line"]["width"] for f in grupo],
                                    color=["#000000" if f["n"] == marcado and res == "duradera" else COLORES[res]
                                           for f in grupo])
        traza = dict(
            x=[f["x"] for f in grupo], y=[carril[f["iso3"]] for f in grupo], name=NOMBRE_RESULTADO[res],
            customdata=[tooltip_programa(f, inflacion) for f in grupo], marker=marcador,
            hovertemplate="%{customdata}<extra></extra>", showlegend=False,
            selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=1)),
        )
        if res == "duradera":
            rotulos = [ROTULOS.get(f["iso3"], f["mes"][:4]) for f in grupo]
            # Cerca del borde derecho el rótulo va a la izquierda del disco, para que no se corte.
            margen = 2.4 if periodo != "1960–2025" else 7
            posiciones = ["middle left" if f["x"] > hasta - margen else "middle right" for f in grupo]
            traza.update(mode="markers+text", text=rotulos, textposition=posiciones, cliponaxis=True,
                         textfont=dict(size=12, color=["rgba(0,0,0,%s)" % o for o in ops], weight=600,
                                       shadow="1px 1px 2px #fff, -1px -1px 2px #fff, 1px -1px 2px #fff, -1px 1px 2px #fff"))
        else:
            traza.update(mode="markers")
        fig.add_trace(go.Scatter(**traza))

    # Brotes de los 13 países, encima de la franja.
    propios = ([b for b in brotes[brotes["iso3"].isin(carril)].to_dict("records") if inicio <= b["x"] < hasta]
               if len(brotes) else [])
    for tipo, simbolo, color in (("cronico", "triangle-down", CRONICO), ("no", "triangle-down-open", CRONICO),
                                 ("sin", "triangle-down-open", SIN_CLASIFICAR)):
        grupo = [b for b in propios if (b["cronica"] == 1 if tipo == "cronico" else b["cronica"] == 0 if tipo == "no"
                                        else pd.isna(b["cronica"]))]
        if not grupo:
            continue
        fig.add_trace(go.Scatter(
            x=[b["x"] for b in grupo], y=[carril[b["iso3"]] - 0.4 for b in grupo], mode="markers", showlegend=False,
            marker=dict(symbol=simbolo, size=10 if tipo != "sin" else 11, color=color, line=dict(width=1.6, color=color),
                        opacity=opacidad(grupo, False)),
            customdata=[tooltip_brote(b) for b in grupo], hovertemplate="%{customdata}<extra></extra>",
            selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=1)),
        ))

    # Velo sobre los carriles que no son el país elegido (también tapa la franja).
    if pais != TODOS:
        for iso3, i in carril.items():
            if nombres[iso3] != pais:
                fig.add_shape(type="rect", x0=desde, x1=hasta, y0=i - 0.5, y1=i + 0.5, layer="above",
                              line=dict(width=0), fillcolor="rgba(255,255,255,0.62)")

    etiquetas = [f"<b>{escape(CORTOS.get(nombres[iso3], nombres[iso3]))}</b>  "
                 f"<span style='color:#8c8c8c'>{cantidades[iso3]}</span>" for iso3 in orden]
    lupa = periodo != "1960–2025"
    eje = dict(range=[desde, hasta], dtick=1 if lupa else 10, tick0=1960, showgrid=True, gridcolor=GRILLA,
               gridwidth=1, zeroline=False, fixedrange=True, ticks="", tickfont=dict(size=11, color="#545454"))
    fig.add_trace(go.Scatter(x=[desde], y=[0], xaxis="x2", mode="markers", marker=dict(opacity=0),
                             hoverinfo="skip", showlegend=False))
    fig.update_layout(
        height=ALTO_CARRIL * len(orden) + 56, margin=dict(l=4, r=12, t=28, b=28), separators=",.",
        hovermode="closest", dragmode=False, showlegend=False, paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Poppins, sans-serif", color="#000000", size=12),
        hoverlabel=dict(bgcolor="#FFFFFF", font=dict(color="#000000", size=12), bordercolor="#D0D0D0", align="left"),
        xaxis=eje, xaxis2={**eje, "overlaying": "x", "side": "top", "matches": "x", "showgrid": False},
        yaxis=dict(tickvals=list(range(len(orden))), ticktext=etiquetas, range=[len(orden) - 0.45, -0.75],
                   fixedrange=True, showgrid=False, zeroline=False, ticks="", tickfont=dict(size=12)),
    )
    return fig


def figura_decadas(tabla):
    fig = go.Figure()
    for columna, nombre, color in (("cronicos", "Crónicos", CRONICO),
                                   ("no_cronicos", "No crónicos", CLASES[1][0]),
                                   ("sin_clasificar", "Sin clasificar", "#c4c7c7")):
        fig.add_trace(go.Bar(
            x=tabla["etiqueta"], y=tabla[columna], name=nombre, marker=dict(color=color, line=dict(color="#FFFFFF", width=2)),
            customdata=tabla["total"], hovertemplate=f"%{{x}} · %{{y}} brotes {nombre.lower()} de %{{customdata}}<extra></extra>",
        ))
    fig.add_trace(go.Scatter(x=tabla["etiqueta"], y=tabla["total"], mode="text", text=tabla["total"],
                             textposition="top center", hoverinfo="skip", showlegend=False,
                             textfont=dict(size=12, color="#000000")))
    fig.update_layout(
        barmode="stack", bargap=0.35, height=280, margin=dict(l=0, r=0, t=36, b=10), separators=",.",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", hovermode="closest",
        font=dict(family="Poppins, sans-serif", color="#000000", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="left", x=0, font=dict(size=12),
                    traceorder="normal"),
        hoverlabel=dict(bgcolor="#FFFFFF", font=dict(color="#000000")),
    )
    fig.update_xaxes(fixedrange=True, showgrid=False)
    fig.update_yaxes(fixedrange=True, showgrid=True, gridcolor="#EFEFEF", range=[0, tabla["total"].max() * 1.18])
    return fig


CONFIG = {"displaylogo": False, "locale": "es", "modeBarButtons": [["toImage"]],
          "toImageButtonOptions": {"format": "png", "scale": 2}}


def filtrar(programas, pais, resultado):
    datos = programas
    if pais != TODOS:
        datos = datos[datos["pais"].eq(pais)]
    if resultado != "Todos":
        datos = datos[datos["resultado"].eq(RESULTADOS[resultado])]
    return datos


def tabla_html(programas, inflacion, marcado=None):
    if programas.empty:
        return "<div class='iiep-nota'>No hay programas con este filtro.</div>"
    filas = []
    for p in programas.to_dict("records"):
        anio, valor = inflacion_previa(p, inflacion)
        nombre = escape(p["nombre"]) if p["nombre"] else "<span class='ic-tenue'>sin nombre</span>"
        res = p["resultado"]
        corto = NOMBRE_RESULTADO[res]
        ancla = texto_ancla(p)
        clase_fila = " class='ic-marcada'" if p["n"] == marcado else ""
        filas.append(
            f"<tr{clase_fila}><td>{escape(p['pais'])}</td><td class='ic-fecha'>{mes_corto(p['mes'])}</td>"
            f"<td>{nombre}</td><td class='ic-res'>{_icono(res)} {corto}</td><td>{escape(ancla)}</td>"
            f"<td class='ic-num'>{texto_inflacion(p['iso3'], anio, valor) if valor is not None else '<span class=ic-tenue>s/d</span>'}</td>"
            f"<td class='ic-movil'><b>{nombre}</b><div class='ic-sub'>{escape(p['pais'])} · {mes_corto(p['mes'])} · {corto}"
            f"</div></td><td class='ic-movil-icono'>{_icono(res, 16)}</td></tr>"
        )
    return ("<div class='ic-tabla-marco'><table class='ic-tabla'><thead><tr><th>País</th><th>Fecha</th><th>Programa</th>"
            f"<th>Resultado</th><th>Ancla</th><th class='ic-num'>{COLUMNA_ANTERIOR}</th></tr></thead><tbody>"
            + "".join(filas) + "</tbody></table></div>"
            f"<div class='ic-pie-tabla'>{escape(NOTA_TABLA)}</div>")


def grilla_html(brotes, destacados):
    decadas = sorted((brotes["anio"] // 10 * 10).unique())
    ultimo = int(brotes["anio"].max())
    cabecera = "".join(f"<th>{d}–{str(min(d + 9, ultimo))[-2:]}</th>" for d in decadas)
    filas = []
    clases = {1: ("cr", "crónico"), 0: ("nc", "no crónico")}
    for pais, grupo in sorted(brotes.groupby("pais"), key=lambda par: par[0]):
        celdas = []
        for decada in decadas:
            del_decada = grupo[grupo["anio"] // 10 * 10 == decada]
            glifos = []
            for b in del_decada.to_dict("records"):
                css, texto = clases.get(b["cronica"], ("sc", "sin clasificar"))
                rotulo = escape(f"{pais}: {mes_corto(b['mes'])} ({texto})", quote=True)
                glifos.append(f"<i class='ic-g {css}' tabindex='0' role='img' aria-label='{rotulo}' "
                              f"data-t='{rotulo}'></i>")
            celdas.append(f"<td class='ic-celda'>{''.join(glifos)}</td>")
        nombre = f"<b>{escape(pais)}</b>" if pais in destacados else escape(pais)
        filas.append(f"<tr><td>{nombre}</td>{''.join(celdas)}</tr>")
    return (f"<div class='ic-grilla-marco'><table class='ic-grilla'><thead><tr><th>País</th>{cabecera}</tr></thead><tbody>"
            + "".join(filas) + "</tbody></table></div>")


def _fuente(fuente):
    """Nombre corto de la fuente; las bases anteriores la decían larga («Banco Mundial, WDI (…)»)."""
    if "Kose" in fuente:
        return "Ha, Kose y Ohnsorge (Banco Mundial)"
    if "WDI" in fuente:
        return "WDI (Banco Mundial)"
    return fuente


def tablas_descarga(programas, brotes, inflacion, paises, armado=""):
    """Las hojas del Excel, con los mismos nombres, columnas y anchos que la v2."""
    registros = programas.to_dict("records")
    anteriores = [inflacion_previa(p, inflacion) for p in registros]
    hoja_programas = pd.DataFrame({
        "N.º": programas["n"], "País": programas["pais"], "ISO3": programas["iso3"], "Mes": programas["mes"],
        "Programa": programas["nombre"], "Resultado": programas["resultado"].map(NOMBRE_RESULTADO),
        "Ancla": [texto_ancla(p) for p in registros],
        f"{COLUMNA_ANTERIOR} (%)": [valor for _, valor in anteriores],
        "Nota": [f"{MARCA_NICARAGUA} ver Nicaragua 1985–1991 en Definiciones" if marca(p["iso3"], anio) else ""
                 for p, (anio, _) in zip(registros, anteriores)],
    })
    hoja_brotes = pd.DataFrame({
        "País": brotes["pais"], "ISO3": brotes["iso3"], "País en la planilla": brotes["pais_original"],
        "Región": brotes["region"], "Mes": brotes["mes"],
        "Clasificación": brotes["cronica"].map({1: "Crónico", 0: "No crónico"}).fillna("Sin clasificar"),
    })
    nombres = {iso3: nombre for nombre, iso3 in paises.items()}
    orden = {iso3: posicion for posicion, iso3 in enumerate(paises.values())}
    filas = [{"País": nombres.get(iso3, iso3), "ISO3": iso3, "Año": anio, "Inflación anual (%)": valor,
              "Fuente": _fuente(fuente),
              "Nota": f"{marca(iso3, anio) or '*'} ver Definiciones" if nota_inflacion(iso3, anio) else ""}
             for (iso3, anio), (valor, fuente) in sorted(inflacion.items(), key=lambda par: (orden.get(par[0][0], 99), par[0][1]))]
    hoja_inflacion = pd.DataFrame(filas, columns=["País", "ISO3", "Año", "Inflación anual (%)", "Fuente", "Nota"])
    definiciones = [("Cómo citar", CITA), ("Planilla de brotes", CITA_WALDMAN), *DEFINICIONES,
                    *(("Nota", nota) for nota in NOTAS_DATOS), ("Fuentes", f"{FUENTES_PROGRAMAS} {ORIGEN_BROTES}"),
                    ("Armado", armado)]
    return {"Programas": hoja_programas, "Brotes": hoja_brotes, "Inflación anual": hoja_inflacion,
            "Definiciones": pd.DataFrame(definiciones, columns=["Concepto", "Definición"])}


ANCHOS = {"Programas": (6, 20, 6, 9, 52, 26, 24, 22, 40), "Brotes": (30, 6, 30, 48, 9, 16),
          "Inflación anual": (20, 6, 7, 18, 38, 22), "Definiciones": (36, 120)}


def excel(programas, brotes, inflacion, paises, armado=""):
    """Libro de descarga: programas, brotes, inflación anual (larga, con la fuente por país y año) y definiciones.

    Los meses van como texto «aaaa-mm»; columnas con ancho fijo y la fila de títulos inmovilizada.
    """
    from openpyxl.styles import Alignment
    from openpyxl.utils import get_column_letter
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as escritor:
        for nombre, tabla in tablas_descarga(programas, brotes, inflacion, paises, armado).items():
            tabla.to_excel(escritor, sheet_name=nombre, index=False)
            hoja = escritor.sheets[nombre]
            hoja.freeze_panes = "A2"
            for posicion, ancho in enumerate(ANCHOS[nombre], 1):
                hoja.column_dimensions[get_column_letter(posicion)].width = ancho
            if nombre == "Definiciones":
                for (celda,) in hoja.iter_rows(min_row=2, min_col=2, max_col=2):
                    celda.alignment = Alignment(wrap_text=True, vertical="top")
    return salida.getvalue()


def _csv(tabla):
    """CSV como la v2: UTF-8 con BOM, coma y punto decimal."""
    return ("\ufeff" + tabla.to_csv(index=False, lineterminator="\n")).encode("utf-8")


def csv_programas(programas, inflacion):
    registros = programas.to_dict("records")
    anteriores = [inflacion_previa(p, inflacion) for p in registros]
    return _csv(pd.DataFrame({
        "n": programas["n"], "pais": programas["pais"], "iso3": programas["iso3"], "mes": programas["mes"],
        "programa": programas["nombre"], "resultado": programas["resultado"],
        "ancla": [p["ancla"] or "" for p in registros],
        "ancla_inferida": [int(bool(p.get("inferida", False))) for p in registros],
        "inflacion_anio_anterior_promedio": [valor for _, valor in anteriores],
        "nota": ["Nicaragua 1985-1991: serie corrida un año" if marca(p["iso3"], anio) else ""
                 for p, (anio, _) in zip(registros, anteriores)],
    }))


def csv_brotes(brotes):
    return _csv(pd.DataFrame({
        "mes": brotes["mes"], "pais": brotes["pais"], "iso3": brotes["iso3"], "pais_planilla": brotes["pais_original"],
        "region": brotes["region"], "cronica": brotes["cronica"].astype("Int64"),
    }))


# Definiciones comunes a la v1 y la v2 (correcciones de las revisiones, §1): el texto es el de
# DEFINICIONES de src/inflacion_datos.ts de la v2, letra por letra.
DEFINICIONES = (
    ("Programa de estabilización", "Conjunto coordinado de políticas fiscales, monetarias, cambiarias y de ingresos "
     "anunciado para frenar la inflación de golpe. El paper reúne 46, de 1970 a 2020, en países con inflación crónica. "
     "No incluye las desinflaciones sin un programa integral anunciado, como las de Chile, Colombia y Paraguay en los "
     "años noventa."),
    ("Inflación crónica (en el paper)", "Un país tiene inflación crónica si su inflación interanual promedió más de "
     "20 % en los dos años previos al programa. Sólo cuentan los programas lanzados en esa situación."),
    ("Fracaso", "A los 18 meses la inflación no bajó al menos un tercio respecto del mes previo al programa, la "
     "anualizada de los meses 14 a 18 seguía arriba de 100 % o el programa fue reemplazado."),
    ("Estabilización transitoria", "Pasó la prueba de los 18 meses pero no sostuvo la baja cinco años."),
    ("Estabilización duradera", "Pasó la prueba de los 18 meses y, cinco años después, no fue reemplazado y la "
     "inflación promedio del quinto año estaba por debajo de 20 % (o al menos un tercio más baja que a los 18 meses y "
     "debajo de 20 % dentro de los tres años siguientes, como en Uruguay 1990)."),
    ("Ancla", "Cambiaria: el programa fijó o pautó el tipo de cambio (29 programas). Otra: agregados monetarios o manejo "
     "de la oferta de dinero, inmovilización de activos, metas de inflación (tasa) o ajuste fiscal sin ancla nominal "
     "explícita (17; nota 10 del paper). Las anclas de Bolivia 1985 y Nicaragua 1988 son inferidas."),
    ("Brote de inflación alta", "El mes en que un país que venía con al menos 18 meses de inflación interanual menor "
     "a 20 % llega al 20 %. " + ORIGEN_BROTES),
    ("Brote crónico o no crónico", "Crónico: la inflación se quedó por encima del 20 %, con idas y vueltas, más de 24 "
     "meses. No crónico: volvió antes a inflación baja. Sin clasificar: empezó tarde o faltan datos (4 casos). Este "
     "«crónico» describe el episodio, no el país: es una noción distinta de la inflación crónica del paper."),
    ("Qué brotes se cuentan", "Un brote se cuenta sólo cuando el país viene de inflación baja: los que ya tenían "
     "inflación alta (como Argentina en los ochenta) no suman brotes nuevos mientras no bajen del 20 % por 18 meses."),
    ("Inflación anual", "Variación del promedio anual del índice de precios al consumidor. Desde 1970, Ha, Kose y "
     "Ohnsorge, «A Cross-Country Database of Inflation» (Banco Mundial, hoja hcpi_a); fuera de su rango, World "
     "Development Indicators (FP.CPI.TOTL.ZG). Sin empalmes ni interpolación: un año sin dato queda vacío."),
    (COLUMNA_ANTERIOR, NOTA_ANIO_ANTERIOR),
    ("Argentina 2007–2015", NOTA_ARGENTINA),
    (f"Nicaragua 1985–1991 ({MARCA_NICARAGUA})", NOTA_NICARAGUA),
)
# Las notas del catálogo (las mismas que el JSON de la semilla; en la v1 no llegan a la base).
NOTAS_DATOS = (
    "Bolivia 1985 tiene dos programas. La duradera es la de septiembre, la Nueva Política Económica (Equilibra, "
    "Documento de Trabajo N.º 4, 2023, p. 14); la de febrero es un fracaso. El ancla se dedujo de la Tabla 7, que pide "
    "cuatro duraderas con otra ancla: otra para septiembre y cambiaria para febrero (inferida).",
    "Nicaragua 1988 tiene dos programas, los dos fracasos. El paper cuenta uno de ellos con otra ancla sin dar el mes; "
    "se asigna al de febrero, el de la Ley N.º 306/1988 de conversión monetaria (Tabla A.1), y cambiaria al de junio "
    "(inferida).",
    "«Crónica» no significa lo mismo en las dos tablas: en el paper, un país tiene inflación crónica si su inflación "
    "interanual promedió más de 20 % en los dos años previos; en la planilla de brotes, un brote es crónico si la "
    "inflación se quedó por encima del 20 %, con idas y vueltas, más de 24 meses.",
    "Un brote se cuenta sólo cuando el país viene de inflación baja: los que ya tenían inflación alta (como Argentina "
    "en los ochenta) no suman brotes nuevos mientras no bajen del 20 % por 18 meses.",
)
FUENTES_PROGRAMAS = (
    "Tabla 1 (programas, fecha y nombre), Tabla 2 (resultado) y nota 10 (ancla) de Palazzo, Rapetti y Waldman (2025); "
    "versión de trabajo MPRA 123716 (2025). El mes de la duradera de Bolivia 1985: Equilibra, Documento de Trabajo N.º 4 "
    "(2023), p. 14."
)


def _con_enlace(cita):
    """La cita con su URL final como enlace."""
    partes = cita.rsplit(" ", 1)
    if len(partes) == 2 and partes[1].startswith("https://"):
        return f"{escape(partes[0])} <a href='{partes[1]}' target='_blank' rel='noopener noreferrer'>{escape(partes[1])}</a>"
    return escape(cita)


def _definiciones():
    enlace = lambda texto, url: f"<a href='{url}' target='_blank' rel='noopener noreferrer'>{escape(texto)}</a>"
    items = "".join(f"<dt>{escape(concepto)}</dt><dd>{escape(texto)}</dd>" for concepto, texto in DEFINICIONES)
    items += ("<dt>Notas sobre los datos</dt><dd><ul class='ic-notas'>"
              + "".join(f"<li>{escape(nota)}</li>" for nota in NOTAS_DATOS) + "</ul></dd>")
    items += (f"<dt>Fuentes</dt><dd>{_con_enlace(CITA)}<br>{_con_enlace(CITA_WALDMAN)}<br>{escape(FUENTES_PROGRAMAS)}<br>"
              f"{escape(ORIGEN_BROTES)}<br>Inflación anual: {enlace('base de inflación del Banco Mundial ↗', HKO)} · "
              f"{enlace('versión de trabajo abierta (MPRA) ↗', MPRA)} · {enlace('Waldman (2024) ↗', WALDMAN)}</dd>")
    st.markdown(f"<div class='ic-definiciones'><dl class='iiep-definiciones'>{items}</dl></div>", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def _excel(programas, brotes, inflacion_items, paises_items, armado):
    return excel(programas, brotes, dict(inflacion_items), dict(paises_items), armado)


def _clic(evento, programas, orden):
    """Un clic en una marca fija el país de la tabla y resalta el programa; devuelve True si cambió algo."""
    puntos = (evento or {}).get("selection", {}).get("points", []) if evento else []
    firma = tuple((round(p.get("x", 0), 4), round(p.get("y", 0), 2)) for p in puntos)
    if not puntos or firma == st.session_state.get("ic_ultimo_clic"):
        return False
    st.session_state["ic_ultimo_clic"] = firma
    punto = puntos[0]
    carril = int(round(punto.get("y", -1)))
    if not 0 <= carril < len(orden):
        return False
    iso3 = orden[carril]
    del_pais = programas[programas["iso3"].eq(iso3)]
    st.session_state["ic_pais"] = del_pais["pais"].iloc[0]
    cerca = del_pais[(del_pais["x"] - punto.get("x", 0)).abs() < 1e-6]
    st.session_state["ic_marcado"] = int(cerca["n"].iloc[0]) if len(cerca) else None
    return True


def mostrar(grupo, df_index):
    """Detalle del grupo: ``view_iiep._detalle`` le pasa el control por ``pagina="inflacion-cronica"``."""
    _estilos()
    _cabecera(grupo)
    try:
        hojas = utils.load_data_sheets((HOJA_PROGRAMAS, HOJA_BROTES))
    except ValueError:
        st.info("Los programas y los brotes todavía no están en la base publicada.")
        return
    try:
        hoja_inflacion = utils.load_data_sheets((HOJA_INFLACION,))[HOJA_INFLACION]
    except ValueError:
        hoja_inflacion = None
    programas = preparar_programas(hojas.get(HOJA_PROGRAMAS))
    brotes = preparar_brotes(hojas.get(HOJA_BROTES))
    if programas.empty:
        st.info("No hay programas en la base publicada.")
        return
    paises = dict(zip(programas["pais"], programas["iso3"]))
    inflacion = preparar_inflacion(hoja_inflacion, paises)
    c = cifras(programas, brotes)

    _seccion("En cifras")
    _tarjetas(c)
    _seccion("Qué encontraron")
    st.markdown("<ul class='ic-hallazgos'>" + "".join(f"<li><b>{escape(a)}</b>{escape(b)}</li>" for a, b in HALLAZGOS)
                + "</ul>", unsafe_allow_html=True)

    _seccion("Los programas, país por país")
    columnas = st.columns([1, 1.9, 1.4], gap="small")
    with columnas[0]:
        periodo = st.segmented_control("Período", list(PERIODOS), default="1960–2025", key="ic_periodo") or "1960–2025"
    with columnas[1]:
        criterio = st.segmented_control("Ordenar por", ORDENES, default=ORDENES[0], key="ic_orden") or ORDENES[0]
    pais = st.session_state.get("ic_pais", TODOS)
    resultado = st.session_state.get("ic_resultado") or "Todos"
    marcado = st.session_state.get("ic_marcado")
    orden = orden_paises(programas, criterio)
    _leyenda(bool(inflacion))
    with st.container(key="ic_marco"):
        evento = st.plotly_chart(
            figura_linea(programas, brotes, inflacion, orden, periodo, pais, resultado, marcado), width="stretch",
            config=CONFIG, key="ic_linea", on_select="rerun", selection_mode="points",
        )
    if _clic(evento, programas, orden):
        st.rerun()
    fuente_inflacion = "; inflación anual: Banco Mundial (Ha, Kose y Ohnsorge; WDI fuera de su rango)." if inflacion else "."
    st.markdown(
        "<div class='ic-deslizar'>Deslizá el gráfico hacia los costados para ver todos los años.</div>"
        "<div class='iiep-nota'>Tocá o pasá el cursor por una marca para ver el programa o el brote; un clic o un toque "
        f"en una marca filtra la tabla. Fuente: Palazzo, Rapetti y Waldman (2025), tablas 1 y 2; {FUENTE_BROTES}"
        f"{fuente_inflacion}</div>",
        unsafe_allow_html=True,
    )

    filtrados = filtrar(programas.assign(_orden=programas["iso3"].map({i: p for p, i in enumerate(orden)})),
                        pais, resultado).sort_values(["_orden", "x"])
    detalle = "todos los países" if pais == TODOS else f"{pais} · {len(filtrar(programas, pais, 'Todos'))} programas"
    st.markdown(f"<div class='iiep-seccion ic-encabezado-tabla'><span>Los {c['programas']} programas</span>"
                f"<small>{escape(detalle)}</small></div>", unsafe_allow_html=True)
    filtros = st.columns([1.2, 2, 1.4], gap="small")
    with filtros[0]:
        opciones = [TODOS] + [programas.loc[programas["iso3"].eq(i), "pais"].iloc[0] for i in orden]
        st.selectbox("País", opciones, key="ic_pais", on_change=lambda: st.session_state.update(ic_marcado=None))
    with filtros[1]:
        st.segmented_control("Resultado", ["Todos", *RESULTADOS], default="Todos", key="ic_resultado")
    st.markdown(tabla_html(filtrados, inflacion, marcado), unsafe_allow_html=True)

    if len(brotes):
        _seccion("La inflación alta en el mundo")
        st.markdown(
            f"<div class='iiep-nota'>Cuántos de los brotes de inflación alta registrados en {c['paises_brotes']} países "
            f"empezaron en cada década y cuántos se volvieron crónicos. La década de 2020 llega hasta {c['hasta_brotes']}. "
            "Un brote se cuenta sólo cuando el país viene de inflación baja: los que ya tenían inflación alta (como "
            "Argentina en los ochenta) no suman brotes nuevos mientras no bajen del 20 % por 18 meses. "
            f"Fuente: {escape(ORIGEN_BROTES[0].lower() + ORIGEN_BROTES[1:])}</div>", unsafe_allow_html=True)
        barras, _ = st.columns([2, 1])
        with barras:
            st.plotly_chart(figura_decadas(por_decada(brotes)), width="stretch", config=CONFIG, key="ic_decadas")
        with st.expander(f"Ver los {c['paises_brotes']} países"):
            st.markdown(
                "<div class='ic-leyenda'><span><i class='ic-g cr'></i> crónico</span><span><i class='ic-g nc'></i> "
                "no crónico</span><span><i class='ic-g sc'></i> sin clasificar</span></div>"
                f"<div class='ic-grilla-nota'>En negrita, los {c['paises']} países del paper. Tocá o pasá el cursor por "
                "un cuadrito para ver la fecha del brote.</div>", unsafe_allow_html=True)
            st.markdown(grilla_html(brotes, set(programas["pais"])), unsafe_allow_html=True)

    with st.container(key="iiep_descargas"):
        botones = st.columns([1.1, 1.2, 1.1, 1, 0.6], gap="small")
        with botones[0]:
            st.download_button(
                "Datos (Excel)", data=_excel(programas, brotes, tuple(sorted(inflacion.items())),
                                             tuple(paises.items()), pd.Timestamp.today().strftime("%Y-%m-%d")),
                icon=":material/download:", file_name="IIEP_inflacion_cronica.xlsx", width="stretch",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="ic_excel",
            )
        with botones[1]:
            st.download_button("Programas (CSV)", data=csv_programas(programas, inflacion), icon=":material/download:",
                               file_name="IIEP_inflacion_programas.csv", mime="text/csv", width="stretch",
                               key="ic_csv_programas")
        with botones[2]:
            st.download_button("Brotes (CSV)", data=csv_brotes(brotes), icon=":material/download:",
                               file_name="IIEP_inflacion_brotes.csv", mime="text/csv", width="stretch",
                               key="ic_csv_brotes")
        with botones[3]:
            st.link_button("Artículo ↗", DOI, width="stretch")

    with st.expander("Definiciones y fuentes"):
        _definiciones()
