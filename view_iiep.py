"""Vista Indicadores IIEP: grupos de series elaboradas por investigadores del IIEP."""
from dataclasses import dataclass, field
from html import escape
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import utils
import view_inflacion_cronica
import view_programas_estabilizacion

MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
RANGOS = {"5 años": 5, "10 años": 10, "Todo": None}
FRECUENCIAS = {"Mensual": ("mensual", "mensuales"), "Diaria": ("diaria", "diarias"),
               "Trimestral": ("trimestral", "trimestrales"), "Anual": ("anual", "anuales")}


@dataclass(frozen=True)
class GrupoIIEP:
    clave: str
    titulo: str
    autores: str
    resumen: str
    descripcion: str
    # (Código fuente, ID) de las series del grupo, además de las de `codigos_fuente`.
    series: tuple = ()
    codigos_fuente: tuple = ()
    # ID -> etiqueta corta, en el orden de presentación.
    etiquetas: dict = field(default_factory=dict)
    destacadas: tuple = ()
    # ID -> color de línea: cada serie conserva su color al activar o desactivar otras.
    colores: dict = field(default_factory=dict)
    # Frase común a las descripciones del índice; se muestra una sola vez.
    nota_comun: str = ""
    # ID -> aclaración breve que se muestra en su tarjeta de último dato.
    notas_tarjeta: dict = field(default_factory=dict)
    color: str = utils.COLOR_SLIDER_BORDE
    documento: str = ""
    anexos: tuple = ()
    # Cita bibliográfica que se muestra bajo la descripción.
    cita: str = ""
    # Series del grupo (por prefijo de ID) que no van al selector ni a las tarjetas: se muestran en `extra`.
    ocultas: str = ""
    # Sección adicional debajo del gráfico: "contribuciones" (barras apiladas de las `ocultas`) o
    # "eventos" (tabla y marcas de la hoja `hoja_eventos`).
    extra: str = ""
    hoja_eventos: str = ""
    # Series de estado (vigentes hasta el próximo cambio): se dibujan en escalón.
    escalonado: bool = False
    decimales: int = 1
    # Página propia en lugar del detalle genérico (p. ej. "provincial").
    pagina: str = ""
    # Texto de la tarjeta del mosaico en lugar de «N series · período» (grupos que no son series de tiempo).
    meta: str = ""
    # Autores de la tarjeta del mosaico, si no son los mismos que los del encabezado de la página.
    autores_tarjeta: str = ""


AUTORES_DLU = "Pablo J. Mira, Gabriel Montes Rojas y Hermes Fernández"
CITA_DLU = (
    "Mira, P. J., Montes Rojas, G. y Fernández, H. (2026). «Dollars Left Untouched: Dollar-Purchase "
    "Restrictions, Real Appreciation, and Consumption Smoothing in Argentina». Documento de trabajo presentado en la "
    "LXI Reunión Anual de la Asociación Argentina de Economía Política (AAEP), Facultad de Ciencias Económicas, "
    "Universidad Nacional de Tucumán, "
    "18 al 20 de noviembre de 2026."
)

GRUPOS = (
    GrupoIIEP(
        clave="reservas",
        titulo="Reservas Internacionales de la Argentina",
        autores="Franco Impávido, Ezequiel Monteforte y Miguel Romero",
        resumen="Brutas, propias, netas y líquidas del BCRA, mes a mes desde 2000.",
        descripcion=(
            "Descomposición mensual de las reservas del BCRA desde septiembre de 2000: brutas, custodia, propias, "
            "prestadas, netas y líquidas, junto con la RIN-EFF del programa con el FMI y las netas según la planilla "
            "IRFCL. Hasta agosto de 2026 es la base publicada por los autores; desde entonces se actualiza "
            "automáticamente con su método a partir de la planilla IRFCL del BCRA y el tipo de pase del yuan. "
            "La RIN-EFF no se publica: queda fija hasta julio de 2026."
        ),
        codigos_fuente=("iiep-rin",),
        etiquetas={
            "rin-brutas-m": "Brutas", "rin-custodia-m": "Custodia", "rin-propias-m": "Propias",
            "rin-prestadas-m": "Prestadas", "rin-netas-m": "Netas", "rin-netas-planilla-m": "Netas según planilla",
            "rin-rin-eff-m": "RIN-EFF", "rin-liquidas-m": "Líquidas", "rin-propias-liquidas-m": "Propias líquidas",
        },
        destacadas=("rin-brutas-m", "rin-netas-m", "rin-liquidas-m"),
        colores={
            "rin-brutas-m": "#f05f30", "rin-custodia-m": "#8c8c8c", "rin-propias-m": "#3774AC",
            "rin-prestadas-m": "#bc2f29", "rin-netas-m": "#049c82", "rin-netas-planilla-m": "#7cc9b8",
            "rin-rin-eff-m": "#7b4fa0", "rin-liquidas-m": "#1f3b73", "rin-propias-liquidas-m": "#c9961a",
        },
        nota_comun=(
            "Hasta 2026-08, base publicada por los autores; desde entonces se calcula con el mismo método a partir "
            "de la planilla IRFCL del BCRA (dataset IRFCL del FMI y notas del país) y del tipo de pase del yuan del BCRA."
        ),
        notas_tarjeta={
            "rin-netas-m": "Coincide con la planilla desde 2004, salvo en 2015.",
            "rin-netas-planilla-m": "Sin los ajustes de 2002–2004 y 2015.",
        },
        color="#f05f30",
        documento="https://ojs.economicas.uba.ar/DT-IIEP/article/view/3723",
        anexos=(("Metodología (PDF)", "anexos/IIEP/Metodologia_reservas_internacionales.pdf"),),
    ),
    GrupoIIEP(
        clave="incertidumbre",
        titulo="Índice de Incertidumbre Multidimensional",
        autores="Hermes Fernández en Mira, Montes Rojas y Fernández (2026)",
        autores_tarjeta="Hermes Fernández",
        resumen="Un índice mensual de incertidumbre macroeconómica, cambiaria, financiera y de expectativas, desde 2004.",
        descripcion=(
            "Primer componente principal de quince variables mensuales estandarizadas: inflación y su "
            "incertidumbre, brecha y volatilidad del A3500 y del dólar blue, volatilidad de las tasas BAIBAR y "
            "BADLAR, del MERVAL y del riesgo país, el nivel del riesgo país, el VIX, la confianza del consumidor y "
            "en el gobierno (UTDT, con signo invertido), la incertidumbre de política económica (EPU) y búsquedas "
            "en Google sobre incertidumbre, ansiedad y decisiones económicas. El primer componente explica el 41,3 % "
            "de la varianza y todas las variables pesan con el mismo signo. Se expresa en desvíos estándar: 0 es el "
            "promedio de 2004-2026 y más alto es más incertidumbre. Combina medidas estrictas de incertidumbre con "
            "variables de tensión macrofinanciera; por eso se lo llama multidimensional. La versión reducida usa diez "
            "variables (sin VIX, riesgo país, su volatilidad, EPU ni MERVAL) y tiene una correlación de 0,981 con la "
            "principal. La versión Google Trends es el primer componente de doce búsquedas en Google (incertidumbre, qué va a pasar, ansiedad, estrés, pánico, nervios, ataque de pánico, conseguir trabajo, qué estudiar, comprar dólares, corralito y devaluación): no está en el documento, la agregan los autores, y tiene una correlación de 0,81 con la principal. Los pesos y la normalización se estimaron en la muestra del documento (2004-01 a 2026-04) y quedan "
            "fijos: en cada mes nuevo, las variables se rehacen desde sus fuentes, se llevan a la escala de la muestra y "
            "se combinan con los mismos pesos (desde octubre de 2026, la volatilidad del MERVAL sale del MSCI MERVAL). "
            "La serie difiere levemente de la del documento de trabajo porque los datos de EPU de enero a abril de 2026 "
            "se reconstruyeron desde su fuente."
        ),
        codigos_fuente=("iiep-incertidumbre",),
        etiquetas={
            "incertidumbre-z-m": "Índice de incertidumbre",
            "incertidumbre-reducido-z-m": "Versión reducida (10 variables)",
            "incertidumbre-gt-z-m": "Versión Google Trends (12 búsquedas)",
        },
        destacadas=("incertidumbre-z-m",),
        colores={"incertidumbre-z-m": "#7b4fa0", "incertidumbre-reducido-z-m": "#c9961a", "incertidumbre-gt-z-m": "#049c82"},
        color="#7b4fa0",
        cita=CITA_DLU,
        ocultas="incertidumbre-contribucion-",
        extra="contribuciones",
        decimales=2,
    ),
    GrupoIIEP(
        clave="restriccion",
        titulo="Índice de Restricción a la Compra de Dólares para Atesoramiento",
        autores=AUTORES_DLU,
        resumen="Qué tan difícil y cara es la compra de dólares para ahorro de una persona, mes a mes desde 2006.",
        descripcion=(
            "Nivel de restricción, de 0 a 100, que enfrenta una persona humana residente para comprar dólares para "
            "atesoramiento en el mercado oficial. Combina un puntaje de las reglas de acceso del BCRA (A; por ejemplo: 0 "
            "sin restricciones generales, 5 sin cupo estrecho pero con requisitos, 25 conformidad previa sobre USD 10.000, "
            "90 cupo de USD 200 o una reapertura comparable, 100 compra suspendida) con el recargo pagado al comprar (T: impuesto PAIS más percepciones, "
            "en % del tipo de cambio oficial): R = 100 − (100 − A)/(1 + T/100). Cada mes toma las reglas vigentes el "
            "último día. Más alto es más restrictivo. El puntaje es una calificación de los autores, no el porcentaje "
            "de hogares excluidos, y el recargo cuenta las percepciones aunque después se recuperen."
        ),
        codigos_fuente=("iiep-restriccion",),
        etiquetas={
            "restriccion-r-m": "Índice de restricción (R)",
            "restriccion-a-m": "Puntaje de acceso (A)",
            "restriccion-t-m": "Recargo impositivo (T)",
        },
        destacadas=("restriccion-r-m",),
        colores={"restriccion-r-m": "#bc2f29", "restriccion-a-m": "#3774AC", "restriccion-t-m": "#c9961a"},
        color="#bc2f29",
        cita=CITA_DLU,
        extra="eventos",
        hoja_eventos="IIEP Restriccion eventos",
        escalonado=True,
        decimales=2,
    ),
    GrupoIIEP(
        clave="inflacion-cronica",
        titulo="Inflaciones Crónicas",
        autores=view_inflacion_cronica.AUTOR,
        resumen=view_inflacion_cronica.RESUMEN,
        descripcion=view_inflacion_cronica.DESCRIPCION,
        codigos_fuente=(view_inflacion_cronica.CODIGO,),
        color=view_inflacion_cronica.ACENTO,
        documento=view_inflacion_cronica.DOCUMENTO,
        cita=view_inflacion_cronica.CITA,
        meta=view_inflacion_cronica.META,
        pagina="inflacion-cronica",
    ),
    GrupoIIEP(
        clave="programas-estabilizacion",
        titulo="Programas de Estabilización",
        autores=view_programas_estabilizacion.AUTORES,
        resumen=view_programas_estabilizacion.RESUMEN,
        descripcion=view_programas_estabilizacion.DESCRIPCION,
        # Sin series propias (los programas son eventos): la inflación anual de fondo habilita la tarjeta.
        codigos_fuente=(view_programas_estabilizacion.CODIGO_SERIES,),
        color=view_programas_estabilizacion.ACENTO,
        documento=view_programas_estabilizacion.DOI,
        cita=view_programas_estabilizacion.CITA,
        meta=view_programas_estabilizacion.META,
        pagina="programas-estabilizacion",
    ),
    GrupoIIEP(
        clave="provincial",
        titulo="Actividad Provincial",
        autores="Joaquín Waldman (IIEP, UBA-CONICET)",
        resumen="Índice mensual de actividad de las 24 jurisdicciones y su agregado nacional, desde 2022.",
        descripcion=(
            "Actividad económica mensual de cada jurisdicción (Buenos Aires, partida en Partidos del GBA y Resto "
            "de Buenos Aires) y su agregado nacional, desde enero de 2022. Combina el EMAE por rama del INDEC, "
            "desestacionalizado, con el peso de cada rama en el empleo de cada provincia. Se recalcula entero con "
            "cada EMAE, así que toda la serie puede revisarse. Los niveles no se comparan entre jurisdicciones "
            "(cada una tiene su propia escala por los pesos): se comparan variaciones, por eso el gráfico arranca en "
            "base junio 2022 = 100."
        ),
        codigos_fuente=("iiep-actividad-provincial",),
        etiquetas={f"actividad-provincial-{slug}-m": nombre for slug, nombre in (
            ("nacional", "Nacional (agregado)"), ("caba", "CABA"), ("partidos-del-gba", "Partidos del GBA"),
            ("resto-de-buenos-aires", "Resto de Buenos Aires"), ("catamarca", "Catamarca"), ("chaco", "Chaco"),
            ("chubut", "Chubut"), ("cordoba", "Córdoba"), ("corrientes", "Corrientes"), ("entre-rios", "Entre Ríos"),
            ("formosa", "Formosa"), ("jujuy", "Jujuy"), ("la-pampa", "La Pampa"), ("la-rioja", "La Rioja"),
            ("mendoza", "Mendoza"), ("misiones", "Misiones"), ("neuquen", "Neuquén"), ("rio-negro", "Río Negro"),
            ("salta", "Salta"), ("san-juan", "San Juan"), ("san-luis", "San Luis"), ("santa-cruz", "Santa Cruz"),
            ("santa-fe", "Santa Fe"), ("santiago-del-estero", "Santiago del Estero"),
            ("tierra-del-fuego", "Tierra del Fuego"), ("tucuman", "Tucumán"),
            ("provincia-de-buenos-aires-total", "Provincia de Buenos Aires (total)"),
            ("jurisdicciones-por-encima-de-junio-2022", "Jurisdicciones por encima de junio 2022"),
        )},
        destacadas=(
            "actividad-provincial-nacional-m", "actividad-provincial-caba-m", "actividad-provincial-partidos-del-gba-m",
            "actividad-provincial-cordoba-m", "actividad-provincial-santa-fe-m", "actividad-provincial-neuquen-m",
        ),
        colores={
            "actividad-provincial-nacional-m": "#1f3b73", "actividad-provincial-caba-m": "#f05f30",
            "actividad-provincial-partidos-del-gba-m": "#049c82", "actividad-provincial-cordoba-m": "#3774AC",
            "actividad-provincial-santa-fe-m": "#bc2f29", "actividad-provincial-neuquen-m": "#c9961a",
        },
        color="#7b4fa0",
        cita=("Waldman, J. (2026). «Actividad Provincial». Indicadores IIEP, Instituto Interdisciplinario de Economía "
              "Política (IIEP, UBA-CONICET)."),
        pagina="provincial",
    ),
    GrupoIIEP(
        clave="itcrb",
        titulo="ITCRB Estados Unidos (1958 - Actualidad)",
        autores="Área Macro",
        resumen="Tipo de cambio real bilateral con Estados Unidos, serie mensual empalmada.",
        descripcion=(
            "Tipo de cambio real bilateral con Estados Unidos. Hasta diciembre de 1996 usa la serie histórica del IIEP "
            "(importación, implícito), reescalada en enero de 1997; desde entonces, el promedio mensual oficial del "
            "ITCRB Estados Unidos del BCRA. Es la serie que muestra la tarjeta Daniel Heymann."
        ),
        series=((utils.SOURCE_HEYMANN, utils.ID_HEYMANN),),
        etiquetas={utils.ID_HEYMANN: "ITCRB Estados Unidos"},
        destacadas=(utils.ID_HEYMANN,),
        colores={utils.ID_HEYMANN: "#3774AC"},
        color="#3774AC",
    ),
    # La vista que antes iba aparte en la barra: la distribución (densidad) del ITCRB con Estados Unidos.
    GrupoIIEP(
        clave="heymann",
        titulo="Daniel Heymann",
        autores="Área Macro",
        resumen="Cómo se repartió el tipo de cambio real con Estados Unidos desde 1958: en qué niveles pasó más tiempo.",
        descripcion=(
            "Densidad (kernel) del tipo de cambio real bilateral con Estados Unidos, la serie mensual empalmada de la "
            "tarjeta ITCRB (1958 en adelante), con el último dato marcado."
        ),
        series=((utils.SOURCE_HEYMANN, utils.ID_HEYMANN),),
        etiquetas={utils.ID_HEYMANN: "ITCRB Estados Unidos"},
        destacadas=(utils.ID_HEYMANN,),
        colores={utils.ID_HEYMANN: "#c9961a"},
        color="#c9961a",
        meta="Distribución del ITCRB EE. UU. · desde 1958",
        pagina="heymann",
    ),
)
GRUPOS_POR_CLAVE = {grupo.clave: grupo for grupo in GRUPOS}


# --- Datos -------------------------------------------------------------------

def _texto(valor):
    """Texto de una celda del inventario; vacío si falta (NaN es verdadero en booleano)."""
    return "" if valor is None or pd.isna(valor) else str(valor).strip()


def series_del_grupo(grupo, df_index):
    """Filas del inventario que integran el grupo, en el orden de `etiquetas`.

    `Etiqueta` es única: si dos series terminan con el mismo nombre se agrega su ID.
    """
    codigo = df_index["Código fuente"].astype(str).str.strip()
    ids = df_index["ID"].astype(str).str.strip()
    mascara = codigo.isin(grupo.codigos_fuente)
    for fuente, id_serie in grupo.series:
        mascara |= codigo.eq(fuente) & ids.eq(id_serie)
    filas = df_index.loc[mascara].copy()
    orden = {id_serie: posicion for posicion, id_serie in enumerate(grupo.etiquetas)}
    filas["_orden"] = filas["ID"].astype(str).str.strip().map(orden).fillna(len(orden))
    filas = filas.sort_values(["_orden", "Pestaña", "Columna BD"], kind="stable").drop(columns="_orden")
    etiquetas = [grupo.etiquetas.get(i, nombre) for i, nombre in zip(filas["ID"], filas["Nombre serie"])]
    repetidas = {etiqueta for etiqueta in etiquetas if etiquetas.count(etiqueta) > 1}
    filas["Etiqueta"] = [
        f"{etiqueta} ({id_serie})" if etiqueta in repetidas else etiqueta
        for etiqueta, id_serie in zip(etiquetas, filas["ID"])
    ]
    return filas


def hojas_iiep(df_index):
    """Todas las hojas de BD.xlsx que usan los indicadores IIEP: una sola lectura (y una sola entrada de
    caché) para todas las páginas, que la app precarga al arrancar."""
    disponibles = set(utils.load_sheet_names())
    nombres = []
    for grupo in GRUPOS:
        nombres += list(series_del_grupo(grupo, df_index)["Pestaña"].dropna().astype(str))
        if grupo.hoja_eventos:
            nombres.append(grupo.hoja_eventos)
    return tuple(sorted({nombre for nombre in nombres if nombre in disponibles}))


def cargar_hojas(df_index):
    return utils.load_data_sheets(hojas_iiep(df_index))


def separar_ocultas(grupo, filas):
    """(visibles, ocultas): las ocultas son las del prefijo `grupo.ocultas` (p. ej. las contribuciones)."""
    if not grupo.ocultas:
        return filas, filas.iloc[0:0]
    ocultas = filas["ID"].astype(str).str.startswith(grupo.ocultas)
    return filas.loc[~ocultas], filas.loc[ocultas]


def tabla_eventos(hoja):
    """La hoja de eventos de la base, lista para mostrar: fecha de vigencia como texto y sin columnas vacías."""
    if hoja is None or hoja.empty:
        return pd.DataFrame()
    tabla = hoja.copy()
    fechas = pd.to_datetime(tabla.iloc[:, 0], errors="coerce")
    tabla = tabla.iloc[:, 1:]
    tabla.insert(0, "Vigencia", fechas.dt.strftime("%d/%m/%Y"))
    tabla = tabla.dropna(axis=1, how="all")
    for columna in tabla.columns[1:]:
        if pd.api.types.is_numeric_dtype(tabla[columna]):
            tabla[columna] = [numero(v, 0) if pd.notna(v) else "" for v in tabla[columna]]
    tabla = tabla.fillna("")
    # La regla de acceso y el cambio impositivo van en una sola columna: las filas sólo impositivas no quedan
    # vacías a la vista.
    textos = [c for c in ("Regla de acceso", "Cambio impositivo") if c in tabla.columns]
    if textos:
        cambio = tabla[textos].apply(lambda fila: " ".join(t for t in fila.astype(str) if t.strip()), axis=1)
        tabla = tabla.drop(columns=textos)
        tabla.insert(2 if "Norma BCRA" in tabla.columns else 1, "Cambio", cambio)
    return tabla.rename(columns={"Norma BCRA": "Norma"})


def meses_con_cambio(tabla):
    """Meses en que cambia alguna de las series (un vacío cuenta como valor): ahí cae el escalón."""
    if tabla.empty:
        return []
    valores = tabla.astype(float).fillna(float("-inf"))
    cambia = valores.ne(valores.shift()).any(axis=1)
    cambia.iloc[0] = False
    return list(valores.index[cambia])


def tabla_valores(filas, hojas):
    """Una columna por serie (con su etiqueta), indexada por fecha."""
    columnas = {}
    for _, fila in filas.iterrows():
        hoja = hojas.get(fila["Pestaña"])
        if hoja is None or fila["Columna BD"] not in hoja.columns:
            continue
        fechas = pd.to_datetime(hoja.iloc[:, 0], errors="coerce")
        valores = pd.to_numeric(hoja[fila["Columna BD"]], errors="coerce")
        columnas[fila["Etiqueta"]] = pd.Series(valores.values, index=fechas).dropna()
    if not columnas:
        return pd.DataFrame()
    return pd.DataFrame(columnas).sort_index()


def resumen_ultimos(tabla):
    """Último dato de cada serie y su valor doce meses antes."""
    filas = []
    for nombre, serie in tabla.items():
        serie = serie.dropna()
        if serie.empty:
            continue
        fecha = serie.index[-1]
        filas.append({
            "Serie": nombre, "Fecha": fecha, "Valor": serie.iloc[-1],
            "Un año antes": serie.get(fecha - pd.DateOffset(years=1)),
        })
    return pd.DataFrame(filas)


def periodo_y_frecuencia(filas):
    """Texto «9 series mensuales · sep-2000 a sep-2026» para la tarjeta del mosaico."""
    cantidad = len(filas)
    frecuencias = filas.get("Frecuencia", pd.Series(dtype=object)).dropna().astype(str).unique()
    singular, plural = FRECUENCIAS.get(frecuencias[0], ("", "")) if len(frecuencias) == 1 else ("", "")
    texto = f"{cantidad} serie" + ("s" if cantidad != 1 else "")
    adjetivo = plural if cantidad != 1 else singular
    if adjetivo:
        texto += f" {adjetivo}"
    desde = pd.to_datetime(filas.get("Fecha inicio", pd.Series(dtype=object)), errors="coerce").min()
    hasta = pd.to_datetime(filas.get("Fecha fin", pd.Series(dtype=object)), errors="coerce").max()
    if pd.notna(desde) and pd.notna(hasta):
        texto += f" · {mes_anio(desde)} a {mes_anio(hasta)}"
    return texto


# --- Formato -----------------------------------------------------------------

def numero(valor, decimales=1):
    """1234.5 -> 1.234,5 (convención argentina); nunca «−0,0»."""
    if valor is None or pd.isna(valor):
        return "s/d"
    valor = round(float(valor), decimales) + 0.0
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "§").replace(".", ",").replace("§", ".").replace("-", "−")


def mes_anio(fecha):
    fecha = pd.to_datetime(fecha, errors="coerce")
    if pd.isna(fecha):
        return "s/d"
    return f"{MESES[fecha.month - 1]}-{fecha.year}"


def titulo_html(titulo):
    """Escapa el título y mantiene unido el paréntesis final, p. ej. «(1958 - Actualidad)»."""
    texto = escape(titulo)
    if texto.endswith(")") and "(" in texto:
        base, parentesis = texto.rsplit("(", 1)
        texto = f"{base}<span style='white-space:nowrap'>({parentesis}</span>"
    return texto


def unidad_corta(unidad):
    texto = _texto(unidad)
    if "millones de dólares" in texto.casefold():
        return "M USD"
    return texto


@st.cache_data(show_spinner=False)
def _excel(datos, hoja):
    return utils.convert_single_sheet_to_excel(datos, hoja)


# --- Presentación ------------------------------------------------------------

def _estilos():
    verde = utils.COLOR_SLIDER_BORDE
    st.markdown(
        f"""
        <style>
        .iiep-intro {{ color: #545454; font-size: 0.95rem; margin: 0.2rem 0 1.4rem 0; max-width: 60rem; }}
        /* Mosaico: una grilla de columnas iguales (tres en escritorio, dos en tableta, una en el celular, como en la v2).
           Las filas en 1fr toman el alto de la fila más alta, así todas las tarjetas miden lo mismo (también las de la
           última fila); cada tarjeta llena su celda y «Abrir» queda abajo. */
        div.st-key-iiep_mosaico[data-testid="stVerticalBlock"] {{
            display: grid !important; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-auto-rows: 1fr; gap: 1rem 2rem;
            align-items: stretch !important;
        }}
        div.st-key-iiep_mosaico[data-testid="stVerticalBlock"] > * {{ min-width: 0; }}
        div[class*="st-key-iiep_abrir_"] {{ margin-top: auto; }}
        @media (max-width: 1090px) {{
            div.st-key-iiep_mosaico[data-testid="stVerticalBlock"] {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        @media (max-width: 640px) {{
            div.st-key-iiep_mosaico[data-testid="stVerticalBlock"] {{ grid-template-columns: minmax(0, 1fr); grid-auto-rows: auto; }}
        }}
        .iiep-tarjeta {{ border-top: 4px solid var(--acento); padding-top: 0.9rem; }}
        .iiep-tarjeta-titulo {{ font-weight: 700; font-size: 1.2rem; line-height: 1.3; color: #000000; }}
        .iiep-tarjeta-autores {{ font-size: 0.8rem; color: #6b6b6b; margin-top: 0.25rem; }}
        .iiep-tarjeta-resumen {{ font-size: 0.9rem; color: #2b2b2b; margin-top: 0.7rem; line-height: 1.5; }}
        .iiep-tarjeta-meta {{ font-size: 0.78rem; color: #6b6b6b; margin: 0.5rem 0 0.9rem 0; }}
        .iiep-cabecera {{ border-left: 5px solid var(--acento); padding: 0.1rem 0 0.1rem 1rem; margin: 0.4rem 0 1.4rem 0; }}
        .iiep-grupo-titulo {{ font-weight: 700; font-size: 1.75rem; line-height: 1.2; color: #000000; }}
        .iiep-grupo-autores {{ font-size: 0.9rem; color: #6b6b6b; margin-top: 0.3rem; }}
        .iiep-grupo-descripcion {{ font-size: 0.93rem; color: #2b2b2b; line-height: 1.6; max-width: 62rem; margin-top: 0.7rem; }}
        .iiep-grupo-descripcion a {{ color: {verde}; font-weight: 600; text-decoration: none; white-space: nowrap; }}
        .iiep-grupo-descripcion a:hover {{ text-decoration: underline; }}
        .iiep-seccion {{ font-weight: 600; font-size: 1.1rem; color: #31333F; margin: 0.4rem 0 0.6rem 0; }}
        .iiep-seccion-fecha {{ font-weight: 400; font-size: 0.9rem; color: #6b6b6b; margin-left: 0.4rem; }}
        .iiep-otra-fecha {{ color: #7b4fa0; font-weight: 600; }}
        .iiep-kpis {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0.75rem; margin: 0 0 1.8rem 0; }}
        .iiep-kpis.iiep-unica {{ grid-template-columns: minmax(0, 340px); }}
        .iiep-kpi {{ border: 1px solid #E3E3E3; border-left: 4px solid var(--color); border-radius: 8px;
                     padding: 0.7rem 0.9rem; background: #FFFFFF; min-width: 0; }}
        .iiep-kpi-nombre {{ font-size: 0.8rem; color: #545454; font-weight: 600; }}
        .iiep-kpi-valor {{ font-size: 1.4rem; font-weight: 700; color: #000000; line-height: 1.25; margin-top: 0.15rem; }}
        .iiep-kpi-valor small {{ font-size: 0.72rem; font-weight: 400; color: #6b6b6b; margin-left: 0.3rem; }}
        .iiep-kpi-unidad {{ font-size: 0.72rem; color: #6b6b6b; overflow-wrap: anywhere; }}
        .iiep-kpi-nota {{ font-size: 0.72rem; color: #6b6b6b; margin-top: 0.3rem; font-style: italic; }}
        .iiep-kpi-pie {{ font-size: 0.76rem; color: #6b6b6b; margin-top: 0.25rem; line-height: 1.45; }}
        .iiep-sube {{ color: {verde}; font-weight: 600; }}
        .iiep-baja {{ color: #bc2f29; font-weight: 600; }}
        .iiep-igual {{ color: #6b6b6b; font-weight: 600; }}
        .iiep-unidad-grafico {{ font-size: 0.8rem; color: #545454; margin: 0.2rem 0 -0.6rem 0; }}
        .iiep-nota {{ font-size: 0.84rem; color: #545454; margin: 0.2rem 0 0.4rem 0; }}
        .iiep-cita {{ font-size: 0.8rem; color: #545454; line-height: 1.5; max-width: 62rem; margin-top: 0.6rem; }}
        .iiep-cita b {{ color: #31333F; }}
        .iiep-definiciones dt {{ font-weight: 600; color: #000000; margin-top: 0.8rem; font-size: 0.9rem; }}
        .iiep-definiciones dd {{ margin: 0.15rem 0 0 0; color: #2b2b2b; font-size: 0.86rem; line-height: 1.55; }}
        .iiep-definiciones dd span {{ color: #6b6b6b; }}
        /* Píldoras: la selección activa en verde lleno; sin el gris del foco en las inactivas. */
        [data-testid="stBaseButton-pillsActive"] {{
            background-color: {verde} !important; border-color: {verde} !important; color: #FFFFFF !important;
        }}
        [data-testid="stBaseButton-pillsActive"] p {{ color: #FFFFFF !important; }}
        [data-testid="stBaseButton-pills"],
        [data-testid="stBaseButton-pills"]:hover,
        [data-testid="stBaseButton-pills"]:focus:not(:focus-visible) {{
            background-color: #FFFFFF !important; color: #31333F !important;
        }}
        [data-testid="stBaseButton-pills"] p {{ color: #31333F !important; }}
        [data-testid="stBaseButton-pills"]:focus:not(:focus-visible) {{ border-color: rgba(49, 51, 63, 0.2) !important; }}
        @media (hover: hover) {{
            [data-testid="stBaseButton-pills"]:hover {{ border-color: #9E9E9E !important; }}
        }}
        /* Descargas: botones secundarios (contorno), de una sola línea. */
        .st-key-iiep_descargas div.stDownloadButton > button {{
            background-color: #FFFFFF !important; border: 1.5px solid {verde} !important; white-space: nowrap;
        }}
        .st-key-iiep_descargas div.stDownloadButton > button:hover {{ background-color: #E6F4F1 !important; }}
        .st-key-iiep_descargas div.stDownloadButton > button p,
        .st-key-iiep_descargas div.stDownloadButton > button span {{ color: {verde} !important; white-space: nowrap; }}
        .st-key-iiep_descargas {{ margin: 1.2rem 0 0.6rem 0; }}
        /* «Volver» como enlace: gana a la regla global que pinta de verde los botones. */
        .st-key-iiep_volver div.stButton > button,
        .st-key-iiep_volver div.stButton > button:hover {{
            background: transparent !important; border: none !important; padding: 0 !important;
            box-shadow: none !important; min-height: 0 !important;
        }}
        .st-key-iiep_volver div.stButton > button p {{
            color: {verde} !important; font-weight: 600 !important; font-size: 0.95rem !important;
        }}
        .st-key-iiep_volver div.stButton > button:hover p {{ text-decoration: underline; }}
        @media (max-width: 900px) {{
            .iiep-kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.5rem; }}
        }}
        @media (max-width: 640px) {{
            .iiep-kpis.iiep-unica {{ grid-template-columns: minmax(0, 1fr); }}
            .iiep-kpi {{ padding: 0.55rem 0.6rem; }}
            .iiep-kpi-valor {{ font-size: 1.15rem; }}
            .iiep-grupo-titulo {{ font-size: 1.35rem; }}
            .iiep-cabecera {{ padding-left: 0.7rem; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# El grupo abierto vive sólo en la URL (?grupo=...): al navegar con el encabezado se
# limpia, y un enlace copiado siempre muestra lo que se estaba viendo.
def _abrir(clave):
    st.query_params["grupo"] = clave


def _cerrar():
    st.query_params.pop("grupo", None)


def _guardar_seleccion(clave):
    st.session_state[f"iiep_seleccion_{clave}"] = st.session_state.get(f"iiep_series_{clave}", [])


def _mosaico(df_index):
    st.markdown(
        "<div class='iiep-intro'>Series elaboradas por investigadores del IIEP. También se encuentran en el "
        "buscador de Series Macro con institución IIEP.</div>",
        unsafe_allow_html=True,
    )
    # Tres tarjetas por fila en escritorio, dos en tableta y una en el celular: la grilla la arma el CSS de
    # `_estilos` sobre este contenedor (con st.columns, cada fila tendría su propio alto).
    with st.container(key="iiep_mosaico"):
        for grupo in GRUPOS:
            _tarjeta(grupo, df_index)


def _tarjeta(grupo, df_index):
    filas = series_del_grupo(grupo, df_index)
    with st.container(border=True):
        st.markdown(
            f"<div class='iiep-tarjeta' style='--acento:{grupo.color}'>"
            f"<div class='iiep-tarjeta-titulo'>{titulo_html(grupo.titulo)}</div>"
            f"<div class='iiep-tarjeta-autores'>{escape(grupo.autores_tarjeta or grupo.autores)}</div>"
            f"<div class='iiep-tarjeta-resumen'>{escape(grupo.resumen)}</div>"
            f"<div class='iiep-tarjeta-meta'>{escape(grupo.meta or periodo_y_frecuencia(filas))}</div></div>",
            unsafe_allow_html=True,
        )
        st.button("Abrir", key=f"iiep_abrir_{grupo.clave}", disabled=filas.empty,
                  on_click=_abrir, args=(grupo.clave,), width="stretch")


def _kpis(resumen, filas, colores, notas=None, decimales=1):
    unidades = dict(zip(filas["Etiqueta"], filas["Unidad"]))
    notas = notas or {}
    fecha_comun = resumen["Fecha"].mode().iloc[0] if not resumen.empty else None
    tarjetas = []
    for _, fila in resumen.iterrows():
        unidad = unidad_corta(unidades.get(fila["Serie"]))
        # Las unidades largas (p. ej. «Índice 17-dic-2015=100») van debajo del valor.
        unidad_html = (f"<small>{escape(unidad)}</small></div>" if len(unidad) <= 8
                       else f"</div><div class='iiep-kpi-unidad'>{escape(unidad)}</div>")
        anterior = fila["Un año antes"]
        fecha = "" if fila["Fecha"] == fecha_comun else f"<span class='iiep-otra-fecha'>Dato a {mes_anio(fila['Fecha'])}</span><br>"
        if anterior is None or pd.isna(anterior):
            pie = fecha or "&nbsp;"
        else:
            cambio = fila["Valor"] - anterior
            if abs(cambio) < 0.5 * 10 ** -decimales:   # sin cambio a la precisión que se muestra
                clase, flecha = "iiep-igual", "="
            else:
                clase, flecha = ("iiep-sube", "▲") if cambio > 0 else ("iiep-baja", "▼")
            pie = f"{fecha}<span class='{clase}'>{flecha} {numero(abs(cambio), decimales)}</span> en 12 meses"
        tarjetas.append(
            f"<div class='iiep-kpi' style='--color:{colores.get(fila['Serie'], '#E3E3E3')}'>"
            f"<div class='iiep-kpi-nombre'>{escape(fila['Serie'])}</div>"
            f"<div class='iiep-kpi-valor'>{numero(fila['Valor'], decimales)}{unidad_html}"
            f"<div class='iiep-kpi-pie'>{pie}</div>"
            + (f"<div class='iiep-kpi-nota'>{escape(notas[fila['Serie']])}</div>" if fila["Serie"] in notas else "")
            + "</div>"
        )
    clase = "iiep-kpis iiep-unica" if len(tarjetas) == 1 else "iiep-kpis"
    st.markdown(f"<div class='{clase}'>{''.join(tarjetas)}</div>", unsafe_allow_html=True)


def recortar(tabla, anios):
    """Últimos `anios` años contados desde el último dato; todo si `anios` es None."""
    if anios is None or tabla.empty:
        return tabla
    return tabla[tabla.index >= tabla.index.max() - pd.DateOffset(years=anios)]


def formato_eje(tabla):
    """Decimales de los rótulos del eje Y según el rango: con un rango chico, enteros repetirían rótulos."""
    valores = tabla.to_numpy(dtype=float)
    valores = valores[~pd.isna(valores)]
    rango = float(valores.max() - valores.min()) if valores.size else 0.0
    return ",.0f" if rango >= 10 else ",.1f" if rango >= 1 else ",.2f"


def _grafico(tabla, colores, decimales=1, escalonado=False, marcas=()):
    una_serie = tabla.shape[1] == 1
    fig = go.Figure()
    for nombre, serie in tabla.items():
        # En escalón, un mes sin dato (T con la compra suspendida) queda como hueco; si no, se une.
        serie = serie.loc[serie.first_valid_index():serie.last_valid_index()] if escalonado else serie.dropna()
        fig.add_trace(go.Scatter(
            x=serie.index, y=serie.values, name=nombre, mode="lines", connectgaps=not escalonado,
            line=dict(color=colores[nombre], width=2.2, shape="hv" if escalonado else "linear"),
            hovertemplate=f"%{{y:,.{decimales}f}}",
        ))
    if len(tabla.index):
        desde, hasta = tabla.index.min(), tabla.index.max()
        for fecha in marcas:
            if desde <= fecha <= hasta:
                fig.add_vline(x=fecha, line=dict(color="#9E9E9E", width=1, dash="dot"))
    fig.update_layout(
        separators=",.", hovermode="x unified", template="plotly_white", height=460,
        margin=dict(l=0, r=0, t=12 if una_serie else 30, b=10), showlegend=not una_serie, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Poppins, sans-serif", color="#000000", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, font=dict(size=12)),
        hoverlabel=dict(bgcolor="#FFFFFF", font=dict(color="#000000")),
    )
    fig.update_xaxes(
        # Mes/año numérico: el nombre del mes de Plotly saldría en inglés.
        type="date", showgrid=True, gridcolor="#EFEFEF", hoverformat="%m/%Y", nticks=8,
    )
    fig.update_yaxes(
        showgrid=True, gridcolor="#EFEFEF", zeroline=True, zerolinecolor="#9E9E9E", zerolinewidth=1,
        tickformat=formato_eje(tabla),
    )
    st.plotly_chart(fig, width="stretch", config={
        "displaylogo": False, "locale": "es", "modeBarButtons": [["toImage", "resetScale2d"]],
        "toImageButtonOptions": {"format": "png", "scale": 2},
    })


PALETA_CONTRIBUCIONES = (
    "#1f3b73", "#3774AC", "#7cc9b8", "#049c82", "#8c8c8c", "#c9961a", "#f05f30", "#bc2f29", "#7b4fa0",
    "#b07cc6", "#5b8e3e", "#a3c86d", "#6b6b6b", "#e7a9a1", "#2b2b2b",
)


def _contribuciones(ocultas, hojas, tabla, anios):
    """Barras apiladas: el aporte de cada variable al índice, mes a mes; la línea es el índice."""
    aportes = recortar(tabla_valores(ocultas, hojas), anios)
    if aportes.empty:
        return
    st.markdown("<div class='iiep-seccion'>Contribución de cada variable</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='iiep-nota'>Coeficiente de cada variable por su valor estandarizado, en desvíos estándar del "
        "índice: las quince barras de un mes suman el índice. Arriba de cero empujan hacia más incertidumbre.</div>",
        unsafe_allow_html=True,
    )
    ultimo = aportes.dropna(how="all").iloc[-1].sort_values(ascending=False)
    fig = go.Figure()
    for posicion, nombre in enumerate(ultimo.index):
        serie = aportes[nombre]
        fig.add_trace(go.Bar(
            x=serie.index, y=serie.values, name=nombre.removeprefix("Contribución al índice de incertidumbre: "),
            marker=dict(color=PALETA_CONTRIBUCIONES[posicion % len(PALETA_CONTRIBUCIONES)], line=dict(width=0)),
            hovertemplate="%{y:,.2f}",
        ))
    indice = recortar(tabla, anios).iloc[:, 0].dropna()
    fig.add_trace(go.Scatter(x=indice.index, y=indice.values, name=tabla.columns[0], mode="lines",
                             line=dict(color="#000000", width=1.6), hovertemplate="%{y:,.2f}"))
    fig.update_layout(
        barmode="relative", bargap=0, separators=",.", hovermode="x unified", template="plotly_white", height=520,
        margin=dict(l=0, r=0, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Poppins, sans-serif", color="#000000", size=12),
        legend=dict(orientation="h", yanchor="top", y=-0.08, xanchor="left", x=0, font=dict(size=11)),
        hoverlabel=dict(bgcolor="#FFFFFF", font=dict(color="#000000")),
    )
    fig.update_xaxes(type="date", showgrid=False, hoverformat="%m/%Y", nticks=8)
    fig.update_yaxes(showgrid=True, gridcolor="#EFEFEF", zeroline=True, zerolinecolor="#9E9E9E", tickformat=",.1f")
    st.plotly_chart(fig, width="stretch", config={
        "displaylogo": False, "locale": "es", "modeBarButtons": [["toImage", "resetScale2d"]],
        "toImageButtonOptions": {"format": "png", "scale": 2},
    })


def _eventos(tabla):
    if tabla.empty:
        return
    st.markdown("<div class='iiep-seccion'>Eventos</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='iiep-nota'>Normas que cambian la compra de dólares para atesoramiento de personas humanas o su "
        "recargo impositivo, por fecha de vigencia. Cada valor rige hasta el próximo cambio.</div>",
        unsafe_allow_html=True,
    )
    st.dataframe(tabla, hide_index=True, width="stretch", height=36 * (len(tabla) + 1) + 3, column_config={
        "Vigencia": st.column_config.TextColumn(pinned=True, width="small"),
        "Cambio": st.column_config.TextColumn(width="large"),
    })


def _definiciones(filas, nota_comun=""):
    if nota_comun:
        st.markdown(f"<div class='iiep-nota'>{escape(nota_comun)}</div>", unsafe_allow_html=True)
    items = []
    for _, fila in filas.iterrows():
        descripcion = _texto(fila.get("Descripción"))
        if nota_comun:
            descripcion = descripcion.replace(nota_comun, "").strip()
        cobertura = f"{mes_anio(fila.get('Fecha inicio'))} a {mes_anio(fila.get('Fecha fin'))}"
        unidad = _texto(fila.get("Unidad"))
        detalle = f"Cobertura: {cobertura}." + (f" Unidad: {unidad}." if unidad else "")
        items.append(
            f"<dt>{escape(_texto(fila['Nombre serie']))}</dt>"
            f"<dd>{escape(descripcion)} <span>{escape(detalle)}</span></dd>"
        )
    st.markdown(f"<dl class='iiep-definiciones'>{''.join(items)}</dl>", unsafe_allow_html=True)


def _detalle(grupo, df_index):
    if grupo.pagina == "provincial":
        return _detalle_provincial(grupo, df_index)
    if grupo.pagina == "inflacion-cronica":
        return view_inflacion_cronica.mostrar(grupo, df_index)
    if grupo.pagina == "programas-estabilizacion":
        return view_programas_estabilizacion.mostrar(grupo, df_index)
    if grupo.pagina == "heymann":
        st.button("← Indicadores IIEP", key="iiep_volver", on_click=_cerrar)
        st.markdown(
            f"<div class='iiep-cabecera' style='--acento:{grupo.color}'>"
            f"<div class='iiep-grupo-titulo'>{titulo_html(grupo.titulo)}</div>"
            f"<div class='iiep-grupo-autores'>{escape(grupo.autores)}</div>"
            f"<div class='iiep-grupo-descripcion'>{escape(grupo.descripcion)}</div></div>",
            unsafe_allow_html=True,
        )
        import view_heymann
        return view_heymann.show(utils.load_heymann_data())
    st.button("← Indicadores IIEP", key="iiep_volver", on_click=_cerrar)
    enlace = (f" <a href='{grupo.documento}' target='_blank' rel='noopener noreferrer'>Documento de trabajo ↗</a>"
              if grupo.documento else "")
    st.markdown(
        f"<div class='iiep-cabecera' style='--acento:{grupo.color}'>"
        f"<div class='iiep-grupo-titulo'>{titulo_html(grupo.titulo)}</div>"
        f"<div class='iiep-grupo-autores'>{escape(grupo.autores)}</div>"
        f"<div class='iiep-grupo-descripcion'>{escape(grupo.descripcion)}{enlace}</div>"
        + (f"<div class='iiep-cita'><b>Cómo citar:</b> {escape(grupo.cita)}</div>" if grupo.cita else "")
        + "</div>",
        unsafe_allow_html=True,
    )

    todas = series_del_grupo(grupo, df_index)
    filas, ocultas = separar_ocultas(grupo, todas)
    if filas.empty:
        st.info("Las series de este grupo todavía no están en la base publicada.")
        return
    hojas = cargar_hojas(df_index)
    tabla = tabla_valores(filas, hojas)
    if tabla.empty:
        st.info("No hay datos para las series de este grupo.")
        return

    nombres = list(tabla.columns)
    paleta = utils.PALETA_COLORES + ["#6b6b6b", "#7b4fa0", "#1f3b73", "#c9961a"]
    por_id = dict(zip(filas["Etiqueta"], filas["ID"]))
    colores = {
        nombre: grupo.colores.get(por_id.get(nombre), paleta[posicion % len(paleta)])
        for posicion, nombre in enumerate(nombres)
    }

    resumen = resumen_ultimos(tabla)
    st.markdown(
        f"<div class='iiep-seccion'>Último dato <span class='iiep-seccion-fecha'>"
        f"{mes_anio(resumen['Fecha'].mode().iloc[0])}</span></div>",
        unsafe_allow_html=True,
    )
    etiqueta_de = dict(zip(filas["ID"], filas["Etiqueta"]))
    _kpis(resumen, filas, colores, {etiqueta_de[i]: nota for i, nota in grupo.notas_tarjeta.items() if i in etiqueta_de},
          grupo.decimales)

    st.markdown("<div class='iiep-seccion'>Evolución</div>", unsafe_allow_html=True)
    if len(nombres) > 1:
        etiqueta_por_id = dict(zip(filas["ID"], filas["Etiqueta"]))
        destacadas = [etiqueta_por_id[i] for i in grupo.destacadas if etiqueta_por_id.get(i) in nombres]
        # La selección se guarda aparte: Streamlit borra el estado del widget cuando la
        # vista no se dibuja, y así se conserva al ir a otra vista y volver.
        guardada = [n for n in st.session_state.get(f"iiep_seleccion_{grupo.clave}", destacadas or nombres[:1])
                    if n in nombres]
        elegidas = st.pills(
            "Series en el gráfico", nombres, selection_mode="multi", default=guardada,
            key=f"iiep_series_{grupo.clave}", on_change=_guardar_seleccion, args=(grupo.clave,),
        )
    else:
        elegidas = nombres
    elegidas = [nombre for nombre in nombres if nombre in (elegidas or [])]
    if elegidas:
        rango = st.radio("Período", list(RANGOS), index=len(RANGOS) - 1, horizontal=True,
                         key=f"iiep_rango_{grupo.clave}", label_visibility="collapsed")
        unidades = {unidad_corta(u) for u in filas.loc[filas["Etiqueta"].isin(elegidas), "Unidad"]}
        unidades.discard("")
        if len(unidades) == 1:
            unidad = unidades.pop()
            texto_unidad = "En millones de dólares estadounidenses" if unidad == "M USD" else unidad
            st.markdown(f"<div class='iiep-unidad-grafico'>{escape(texto_unidad)}</div>", unsafe_allow_html=True)
        eventos = tabla_eventos(hojas.get(grupo.hoja_eventos)) if grupo.extra == "eventos" else pd.DataFrame()
        marcas = meses_con_cambio(tabla) if not eventos.empty else []
        _grafico(recortar(tabla[elegidas], RANGOS[rango]), colores, grupo.decimales, grupo.escalonado, marcas)
        if marcas:
            st.caption("Las líneas punteadas marcan los meses en que cambia el puntaje de acceso o el recargo (las normas, en la tabla de eventos).")
    else:
        rango = list(RANGOS)[-1]
        st.info("Elegí al menos una serie para graficar.")

    if grupo.extra == "contribuciones" and not ocultas.empty:
        _contribuciones(ocultas, hojas, tabla, RANGOS[rango])
    if grupo.extra == "eventos":
        _eventos(tabla_eventos(hojas.get(grupo.hoja_eventos)))

    anexos = [(etiqueta, ruta) for etiqueta, ruta in grupo.anexos if os.path.exists(ruta)]
    with st.container(key="iiep_descargas"):
        columnas = st.columns([1] * (1 + len(anexos)) + [max(1, 3 - len(anexos))], gap="small")
        with columnas[0]:
            datos = tabla.join(tabla_valores(ocultas, hojas), how="outer") if not ocultas.empty else tabla
            datos = datos.rename_axis("Fecha").reset_index()
            st.download_button(
                "Datos (Excel)", data=_excel(datos, grupo.clave[:31]), icon=":material/download:",
                file_name=f"IIEP_{grupo.clave}.xlsx", width="stretch",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        for columna, (etiqueta, ruta) in zip(columnas[1:], anexos):
            with columna:
                with open(ruta, "rb") as archivo:
                    st.download_button(etiqueta, data=archivo.read(), file_name=os.path.basename(ruta),
                                       icon=":material/description:", mime="application/pdf", width="stretch")

    with st.expander("Definición de cada serie" if len(filas) > 1 else "Definición de la serie"):
        _definiciones(filas, grupo.nota_comun)


# --- Actividad Provincial ----------------------------------------------------

BASE_PROVINCIAL = pd.Timestamp("2022-06-01")
NACIONAL_PROVINCIAL = "Nacional (agregado)"
RANGOS_PROVINCIAL = {"5 años": 5, "Todo": None}
TOTAL_BA = "Provincia de Buenos Aires (total)"
POR_ENCIMA = "Jurisdicciones por encima de junio 2022"
VARIACIONES = {"Desde jun-2022": "base", "Interanual": "interanual"}
NOTA_PROVINCIAL = (
    "Nota metodológica. Para cada jurisdicción, el índice suma el EMAE de cada rama, ponderado por su peso "
    "en el valor agregado nacional y por cuánto más (o menos) pesa esa rama en el empleo de la jurisdicción "
    "que en el del país. Fuentes: EMAE por letra del INDEC (base 2004) desestacionalizado con "
    "X-13ARIMA-SEATS; empleo asalariado registrado privado de 2022 (OEDE/SIPA); valor agregado bruto de 2004 "
    "(INDEC). Excluye la administración pública y los impuestos netos de subsidios. El agregado nacional usa los "
    "pesos del país. Los niveles no se comparan entre jurisdicciones: los pesos de cada una no suman 1 (de 0,88 en "
    "Formosa a 1,72 en Santa Cruz), así que cada una tiene su escala; se comparan variaciones. La provincia de Buenos "
    "Aires (total) es el promedio simple de Partidos del GBA y Resto de Buenos Aires en base junio 2022 = 100, como "
    "en el Excel del autor."
)


def _estilos_provincial():
    st.markdown(
        """
        <style>
        .iiep-kpis.iiep-cuatro { grid-template-columns: repeat(4, minmax(0, 1fr)); }
        .iiep-pendiente { color: #bc2f29; font-weight: 600; }
        .iiep-metodo { border-left: 3px solid #E3E3E3; padding-left: 0.8rem; max-width: 62rem; line-height: 1.55; }
        @media (max-width: 900px) {
            .iiep-kpis.iiep-cuatro { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def rebasar(tabla, fecha=BASE_PROVINCIAL):
    """Cada columna dividida por su valor en `fecha` y por 100 (base `fecha` = 100)."""
    if tabla.empty or fecha not in tabla.index:
        return tabla.iloc[0:0]
    return tabla.div(tabla.loc[fecha]).mul(100)


def variaciones(tabla, tipo="base", fecha=BASE_PROVINCIAL):
    """Variación % del último mes de cada serie, contra `fecha` o contra 12 meses antes; de mayor a menor."""
    resultado = {}
    for nombre, serie in tabla.items():
        serie = serie.dropna()
        if serie.empty:
            continue
        referencia = fecha if tipo == "base" else serie.index[-1] - pd.DateOffset(years=1)
        anterior = serie.get(referencia)
        if anterior is not None and pd.notna(anterior) and anterior != 0:
            resultado[nombre] = (serie.iloc[-1] / anterior - 1) * 100
    return pd.Series(resultado, dtype=float).sort_values(ascending=False)


def porcentaje(valor):
    """3.456 -> «+3,5 %»: con signo, salvo el cero."""
    if valor is None or pd.isna(valor):
        return "s/d"
    texto = numero(valor)
    signo = "" if texto.startswith("−") or texto == "0,0" else "+"
    return f"{signo}{texto} %"


def _kpis_provincial(tabla, var):
    ultimo = tabla.dropna(how="all").index.max()
    sin_nacional = var.drop(NACIONAL_PROVINCIAL, errors="ignore")
    tarjetas = [
        ("Último mes", mes_anio(ultimo), "Índice desestacionalizado", "#8c8c8c"),
        (NACIONAL_PROVINCIAL, porcentaje(var.get(NACIONAL_PROVINCIAL)), "Variación desde jun-2022", "#1f3b73"),
    ]
    if not sin_nacional.empty:
        tarjetas += [
            (f"Mayor: {sin_nacional.index[0]}", porcentaje(sin_nacional.iloc[0]), "Variación desde jun-2022",
             utils.COLOR_SLIDER_BORDE),
            (f"Menor: {sin_nacional.index[-1]}", porcentaje(sin_nacional.iloc[-1]), "Variación desde jun-2022",
             "#bc2f29"),
        ]
    html = "".join(
        f"<div class='iiep-kpi' style='--color:{color}'><div class='iiep-kpi-nombre'>{escape(nombre)}</div>"
        f"<div class='iiep-kpi-valor'>{escape(valor)}</div><div class='iiep-kpi-unidad'>{escape(pie)}</div></div>"
        for nombre, valor, pie, color in tarjetas
    )
    st.markdown(f"<div class='iiep-kpis iiep-cuatro'>{html}</div>", unsafe_allow_html=True)


def _ranking(var, titulo):
    orden = var.sort_values()
    colores = ["#1f3b73" if nombre == NACIONAL_PROVINCIAL else
               (utils.COLOR_SLIDER_BORDE if valor >= 0 else "#bc2f29") for nombre, valor in orden.items()]
    fig = go.Figure(go.Bar(
        x=orden.values, y=orden.index, orientation="h", marker_color=colores,
        text=[porcentaje(v) for v in orden.values], cliponaxis=False,
        # Las negativas largas, con la etiqueta adentro: afuera pisaría los nombres en el celular; las cortas, afuera.
        textposition=["inside" if v < 0 and abs(v) > 0.3 * float(orden.abs().max()) else "outside" for v in orden.values],
        insidetextanchor="start", insidetextfont=dict(color="#FFFFFF"),
        hovertemplate="%{y}: %{text}<extra></extra>",
    ))
    fig.update_layout(
        separators=",.", template="plotly_white", height=24 * len(orden) + 70, showlegend=False,
        margin=dict(l=0, r=40, t=30, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Poppins, sans-serif", color="#000000", size=12),
        title=dict(text=titulo, font=dict(size=13, color="#545454"), x=0, xanchor="left"),
    )
    # Margen a cada lado para que las etiquetas «−5,4 %» no pisen los nombres en pantallas angostas.
    minimo, maximo = min(0.0, float(orden.min())), max(0.0, float(orden.max()))
    margen = 0.22 * (maximo - minimo or 1.0)
    fig.update_xaxes(showgrid=True, gridcolor="#EFEFEF", zeroline=True, zerolinecolor="#9E9E9E", ticksuffix=" %",
                     range=[minimo - (margen if minimo < 0 else 0), maximo + (margen if maximo > 0 else 0)])
    fig.update_yaxes(tickfont=dict(size=12), automargin=True)
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False, "locale": "es",
                                                  "modeBarButtons": [["toImage"]]})


def colores_provincial(grupo, filas, elegidas):
    """Un color distinto por jurisdicción elegida: las destacadas, el suyo fijo; las demás, de una paleta sin los
    colores reservados de las destacadas."""
    reservados = set(grupo.colores.values())
    paleta = [c for c in utils.PALETA_COLORES + ["#7b4fa0", "#8c8c8c", "#7cc9b8", "#6b6b6b", "#a05195", "#2f8f5b",
                                                 "#d45087", "#665191", "#e69f00", "#56b4e9", "#8c564b", "#17becf",
                                                 "#9467bd", "#bcbd22", "#ff7f0e", "#1f77b4", "#2ca02c", "#e377c2",
                                                 "#b07aa1", "#59a14f", "#9c755f", "#4e79a7", "#86bcb6", "#f28e2b"]
              if c not in reservados]
    por_etiqueta = dict(zip(filas["Etiqueta"], filas["ID"]))
    colores = {}
    for nombre in elegidas:
        colores[nombre] = grupo.colores.get(por_etiqueta.get(nombre)) or next(
            (c for c in paleta if c not in colores.values()), "#6b6b6b")
    return colores


def _cuenta(cuenta):
    """Cuántas de las 24 jurisdicciones están por encima de junio 2022, mes a mes (de 0 a 24)."""
    fig = go.Figure(go.Bar(x=cuenta.index, y=cuenta.values, marker_color="#7b4fa0",
                           hovertemplate="%{x|%m/%Y}: %{y:.0f} de 24<extra></extra>"))
    fig.update_layout(
        separators=",.", template="plotly_white", height=300, showlegend=False, bargap=0.15,
        margin=dict(l=0, r=0, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Poppins, sans-serif", color="#000000", size=12),
    )
    fig.update_xaxes(type="date", showgrid=False, hoverformat="%m/%Y", nticks=8)
    fig.update_yaxes(range=[0, 24], dtick=4, showgrid=True, gridcolor="#EFEFEF")
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False, "locale": "es",
                                                  "modeBarButtons": [["toImage"]]})


def _detalle_provincial(grupo, df_index):
    _estilos_provincial()
    st.button("← Indicadores IIEP", key="iiep_volver", on_click=_cerrar)
    # Autoría entre corchetes: dato pendiente, se marca a la vista.
    pendiente = " iiep-pendiente" if grupo.autores.strip().startswith("[") else ""
    st.markdown(
        f"<div class='iiep-cabecera' style='--acento:{grupo.color}'>"
        f"<div class='iiep-grupo-titulo'>{titulo_html(grupo.titulo)}</div>"
        f"<div class='iiep-grupo-autores{pendiente}'>{escape(grupo.autores)}</div>"
        f"<div class='iiep-grupo-descripcion'>{escape(grupo.descripcion)}</div>"
        + (f"<div class='iiep-cita'><b>Cómo citar:</b> {escape(grupo.cita)}</div>" if grupo.cita else "")
        + "</div>",
        unsafe_allow_html=True,
    )
    filas = series_del_grupo(grupo, df_index)
    if filas.empty:
        st.info("Las series de este grupo todavía no están en la base publicada.")
        return
    hojas = cargar_hojas(df_index)
    tabla = tabla_valores(filas, hojas)
    if tabla.empty:
        st.info("No hay datos para las series de este grupo.")
        return
    cuenta = tabla.pop(POR_ENCIMA).dropna() if POR_ENCIMA in tabla.columns else pd.Series(dtype=float)
    nombres = list(tabla.columns)
    base = rebasar(tabla)

    # El ranking y las tarjetas comparan las 24 jurisdicciones con Buenos Aires partida: sin el total, que la repite.
    var_base = variaciones(tabla.drop(columns=[TOTAL_BA], errors="ignore"))
    st.markdown(
        f"<div class='iiep-seccion'>Último dato <span class='iiep-seccion-fecha'>{mes_anio(tabla.index.max())}"
        "</span></div>", unsafe_allow_html=True)
    _kpis_provincial(tabla, var_base)

    st.markdown("<div class='iiep-seccion'>Evolución</div>", unsafe_allow_html=True)
    clave = f"iiep_seleccion_{grupo.clave}"
    destacadas = [grupo.etiquetas.get(i, i) for i in grupo.destacadas]
    guardada = [n for n in st.session_state.get(clave, destacadas) if n in nombres]
    elegidas = st.multiselect(
        "Jurisdicciones", nombres, default=guardada, key=f"iiep_series_{grupo.clave}",
        on_change=_guardar_seleccion, args=(grupo.clave,), placeholder="Elegí jurisdicciones",
    )
    elegidas = [n for n in nombres if n in (elegidas or [])]
    columnas = st.columns([2, 3], gap="medium")
    with columnas[0]:
        en_base = st.toggle("Base junio 2022 = 100", value=True, key=f"iiep_base_{grupo.clave}")
    rango = "Todo"
    if tabla.index.min() < tabla.index.max() - pd.DateOffset(years=5):   # con menos, «5 años» y «Todo» son lo mismo
        with columnas[1]:
            rango = st.radio("Período", list(RANGOS_PROVINCIAL), index=len(RANGOS_PROVINCIAL) - 1, horizontal=True,
                             key=f"iiep_rango_{grupo.clave}", label_visibility="collapsed")
    datos = base if en_base and not base.empty else tabla
    colores = colores_provincial(grupo, filas, elegidas)
    if elegidas:
        texto = ("Índice base junio 2022 = 100" if datos is base else
                 f"{_texto(filas['Unidad'].iloc[0])}: los niveles no se comparan entre jurisdicciones")
        st.markdown(f"<div class='iiep-unidad-grafico'>{escape(texto)}</div>", unsafe_allow_html=True)
        _grafico(recortar(datos[elegidas], RANGOS_PROVINCIAL[rango]), colores)
    else:
        st.info("Elegí al menos una jurisdicción para graficar.")

    st.markdown("<div class='iiep-seccion'>Ranking</div>", unsafe_allow_html=True)
    etiqueta = st.radio("Variación", list(VARIACIONES), horizontal=True, key=f"iiep_ranking_{grupo.clave}",
                        label_visibility="collapsed")
    var = var_base if VARIACIONES[etiqueta] == "base" else variaciones(tabla, "interanual")
    ultimo = mes_anio(tabla.index.max())
    titulo = (f"Variación % de {ultimo} respecto de jun-2022" if VARIACIONES[etiqueta] == "base"
              else f"Variación % interanual de {ultimo}")
    _ranking(var.drop(TOTAL_BA, errors="ignore"), titulo)

    if not cuenta.empty:
        st.markdown("<div class='iiep-seccion'>Jurisdicciones con actividad por encima de junio 2022</div>",
                    unsafe_allow_html=True)
        _cuenta(cuenta)

    st.markdown(f"<div class='iiep-nota iiep-metodo'>{escape(NOTA_PROVINCIAL)}</div>", unsafe_allow_html=True)

    seleccion = datos[elegidas] if elegidas else datos
    descarga = seleccion.rename_axis("Fecha").reset_index()
    sufijo = "base_jun2022" if datos is base else "niveles"
    with st.container(key="iiep_descargas"):
        columnas = st.columns([1, 1, 2], gap="small")
        with columnas[0]:
            st.download_button(
                "Datos (Excel)", data=_excel(descarga, grupo.clave[:31]), icon=":material/download:",
                file_name=f"IIEP_{grupo.clave}_{sufijo}.xlsx", width="stretch",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        with columnas[1]:
            st.download_button(
                "Datos (CSV)", data=descarga.to_csv(index=False).encode("utf-8"), icon=":material/download:",
                file_name=f"IIEP_{grupo.clave}_{sufijo}.csv", width="stretch", mime="text/csv",
            )

    with st.expander("Definición de cada serie"):
        _definiciones(filas, grupo.nota_comun)


def show(df_index):
    _estilos()
    clave = st.query_params.get("grupo")
    grupo = GRUPOS_POR_CLAVE.get(clave)
    if clave is not None and grupo is None:
        st.query_params.pop("grupo", None)
    if grupo is None:
        _mosaico(df_index)
    else:
        _detalle(grupo, df_index)
