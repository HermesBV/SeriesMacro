# VIEW_MACRO_RESET_V15: botones macro en una linea con fuente pareja y mas legible. Solo view_macro.
import html
import os
import re
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import utils
import series_tree

EJE_IZQUIERDO = "Izquierdo"
EJE_DERECHO = "Derecho"
TIPOS_GRAFICO = ["Línea", "Área", "Puntos"]
# Cómo se listan las series del buscador: rótulo → modo del árbol (None: grilla).
# Rótulos de los niveles, como en la v2.
HIERARCHY_COLUMNS = ("Área", "Subárea 1", "Subárea 2", "Subárea 3")
LEVEL_LABELS = {"Área": "Indicador", "Subárea 1": "Cobertura", "Subárea 2": "Apertura", "Subárea 3": "Detalle"}
VIEW_MODES = {"Grilla": None, "Agrupado por tema": "tema", "Agrupado por institución": "institucion"}
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _normalizar_tipo(tipo):
    tipo = str(tipo).strip()
    mapa = {
        "Linea": "Línea",
        "Línea": "Línea",
        "Area": "Área",
        "Área": "Área",
        "Puntos": "Puntos",
    }
    return mapa.get(tipo, "Línea")


def _validar_color_hex(valor, fallback):
    valor = str(valor).strip()
    return valor if HEX_COLOR_RE.match(valor) else fallback


def _preparar_serie(sheet_df, var_name, var_id):
    """Devuelve datos limpios: fecha unica, valor numerico y orden cronologico."""
    if sheet_df is None or sheet_df.empty:
        return pd.DataFrame(columns=[var_id])

    df = sheet_df.copy()
    if "Fecha" not in df.columns and not df.empty:
        df.rename(columns={df.columns[0]: "Fecha"}, inplace=True)

    if "Fecha" not in df.columns or var_name not in df.columns:
        return pd.DataFrame(columns=[var_id])

    serie = df[["Fecha", var_name]].copy()
    serie["Fecha"] = pd.to_datetime(serie["Fecha"], errors="coerce")
    serie[var_name] = pd.to_numeric(serie[var_name], errors="coerce")
    serie = serie.dropna(subset=["Fecha", var_name])

    if serie.empty:
        return pd.DataFrame(columns=[var_id])

    # Evita duplicaciones por horas distintas dentro del mismo dia.
    serie["Fecha"] = serie["Fecha"].dt.normalize()

    # Si hay fechas repetidas, deja un solo valor por fecha.
    # Esto evita que una misma barra se dibuje varias veces.
    serie = (
        serie.sort_values("Fecha")
        .drop_duplicates(subset="Fecha", keep="last")
        .set_index("Fecha")
        .sort_index()
    )
    serie.columns = [var_id]
    return serie


def _render_controles_series(series_metadata):
    """Grilla horizontal de ancho completo para controlar las series ya seleccionadas."""
    if not series_metadata:
        return

    st.markdown(
        """
        <style>
        .series-grid-header {
            margin-top: 0.75rem;
            font-size: 0.76rem;
            font-weight: 700;
            color: #444444;
            padding-bottom: 0.12rem;
            border-bottom: 1px solid #E6E6E6;
            margin-bottom: 0.12rem;
        }
        .series-grid-name {
            font-size: 0.98rem;
            font-weight: 600;
            color: #222222;
            line-height: 1.22;
            padding-top: 0.30rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .series-grid-row-spacer {
            height: 0.16rem;
        }
        /* Controles de la grilla: mas chicos que el nombre de la serie. */
        .st-key-grilla_series div[data-baseweb="select"] span,
        .st-key-grilla_series div[data-baseweb="select"] div {
            font-size: 0.76rem !important;
        }
        .st-key-grilla_series div[data-baseweb="select"] > div {
            min-height: 31px !important;
        }
        .st-key-grilla_series div[data-testid="stCheckbox"] label,
        .st-key-grilla_series div[data-testid="stCheckbox"] p {
            font-size: 0.76rem !important;
        }
        /* Color picker compacto para que no domine la fila. */
        .st-key-grilla_series div[data-testid="stColorPicker"] {
            padding-top: 0px !important;
            transform: scale(0.84);
            transform-origin: left center;
        }
        .st-key-grilla_series div[data-testid="stColorPicker"] button {
            min-height: 26px !important;
            height: 26px !important;
            width: 26px !important;
            padding: 0px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Encabezados de la grilla: una columna por tipo de control.
    h_serie, h_tipo, h_eje, h_color, h_visible = st.columns([6.0, 1.15, 1.15, 0.75, 0.85], gap="small")
    with h_serie:
        st.markdown('<div class="series-grid-header">Serie</div>', unsafe_allow_html=True)
    with h_tipo:
        st.markdown('<div class="series-grid-header">Tipo</div>', unsafe_allow_html=True)
    with h_eje:
        st.markdown('<div class="series-grid-header">Eje</div>', unsafe_allow_html=True)
    with h_color:
        st.markdown('<div class="series-grid-header">Color</div>', unsafe_allow_html=True)
    with h_visible:
        st.markdown('<div class="series-grid-header">Visible</div>', unsafe_allow_html=True)

    changed = False

    for item in series_metadata:
        var_id = str(item["id"])
        serie_txt = str(item["name"])
        tipo_actual = _normalizar_tipo(item["type"])
        eje_actual = item["axis"] if item["axis"] in [EJE_IZQUIERDO, EJE_DERECHO] else EJE_IZQUIERDO
        color_actual = _validar_color_hex(item["color"], utils.PALETA_COLORES[0])
        visible_actual = bool(item["visible"])

        c_serie, c_tipo, c_eje, c_color, c_visible = st.columns([6.0, 1.15, 1.15, 0.75, 0.85], gap="small")

        with c_serie:
            st.markdown(f'<div class="series-grid-name" title="{html.escape(serie_txt, quote=True)}">{html.escape(serie_txt)}</div>', unsafe_allow_html=True)

        with c_tipo:
            try:
                tipo_index = TIPOS_GRAFICO.index(tipo_actual)
            except ValueError:
                tipo_index = 0
            nuevo_tipo = st.selectbox(
                "Tipo",
                TIPOS_GRAFICO,
                index=tipo_index,
                key=f"series_grid_tipo_v13_{var_id}",
                label_visibility="collapsed",
            )

        with c_eje:
            eje_opciones = [EJE_IZQUIERDO, EJE_DERECHO]
            eje_index = eje_opciones.index(eje_actual) if eje_actual in eje_opciones else 0
            nuevo_eje = st.selectbox(
                "Eje",
                eje_opciones,
                index=eje_index,
                key=f"series_grid_eje_v13_{var_id}",
                label_visibility="collapsed",
            )

        with c_color:
            nuevo_color = st.color_picker(
                "Color",
                value=color_actual,
                key=f"series_grid_color_v13_{var_id}",
                label_visibility="collapsed",
            )
            nuevo_color = _validar_color_hex(nuevo_color, color_actual)

        with c_visible:
            nuevo_visible = st.checkbox(
                "Visible",
                value=visible_actual,
                key=f"series_grid_visible_v13_{var_id}",
                label_visibility="collapsed",
            )

        st.markdown('<div class="series-grid-row-spacer"></div>', unsafe_allow_html=True)

        if nuevo_tipo != tipo_actual:
            st.session_state["chart_type_map"][var_id] = nuevo_tipo
            changed = True
        if nuevo_eje != eje_actual:
            st.session_state["axes_config"][var_id] = nuevo_eje
            changed = True
        if nuevo_color != color_actual:
            st.session_state["color_map"][var_id] = nuevo_color
            changed = True
        if nuevo_visible != visible_actual:
            st.session_state["visibility_map"][var_id] = nuevo_visible
            changed = True

    # Aire entre la grilla y los botones de accion/descarga.
    st.markdown('<div style="height: 1.1rem;"></div>', unsafe_allow_html=True)

    if changed:
        st.rerun()

def _copy_origin(row):
    """De dónde sale una copia: el canal o el código fuente, y el cuadro u hoja en palabras."""
    origin = str(row.get("Canal") or "") or str(row.get("Código fuente") or "")
    sheet = series_tree._clean(row.get("Título dataset"))
    if not sheet:
        source = series_tree._clean(row.get("Código fuente"))
        raw = series_tree._clean(row.get("Hoja origen"))
        sheet = series_tree._sheet_label(source, raw, "", []) if raw else ""
    return " · ".join(v for v in (origin, sheet) if v)


def _copy_line(row):
    """Una copia en palabras: título, origen, frecuencia y período (sin la marca de preferida)."""
    start, end = str(row.get("Desde") or ""), str(row.get("Hasta") or "")
    period = f"{start} a {end}" if start and end and start != end else start or end
    parts = [str(row.get("Nombre serie") or ""), _copy_origin(row), str(row.get("Frecuencia") or ""), period]
    return " · ".join(p for p in parts if p)


def _distinguish(rows):
    """Los renglones de las copias; si dos se leen igual, se les suma la hoja de origen y, si aún
    empatan, el ID (como la v2). La preferida lleva «(preferida)» al final."""
    lines = [_copy_line(row) for row in rows]
    for extra in (lambda row: series_tree._clean(row.get("Hoja origen")),
                  lambda row: f"ID {series_tree._clean(row.get('ID'))}"):
        repeated = {line for line in lines if lines.count(line) > 1}
        if not repeated:
            break
        lines = [f"{line} · {extra(row)}" if line in repeated and extra(row) and extra(row) not in line else line
                 for line, row in zip(lines, rows)]
    return [line + (" (preferida)" if row.get("Preferida") == "Sí" else "") for line, row in zip(lines, rows)]


def repositorios(valor, df_index, por_clave=None):
    """Las otras copias de una serie («Código fuente|ID; …») que se publican en la web, cada una en
    palabras. Las que la web no publica (excluidas o en pausa) no se listan."""
    filas = []
    if valor:
        if por_clave is None and "_Clave" in df_index:
            por_clave = df_index.set_index("_Clave", drop=False)
        for clave in dict.fromkeys(utils.repository_keys(valor)):
            if por_clave is None or clave not in por_clave.index:
                continue
            fila = por_clave.loc[clave]
            if isinstance(fila, pd.DataFrame):
                fila = fila.iloc[0]
            filas.append(fila)
    return _distinguish(filas)


def ficha_series(rows, df_index):
    """Por serie: sus características con etiqueta, si es la copia preferida y sus repositorios.
    Vacío si el índice no las trae."""
    fichas = []
    con_repos = "Repositorios" in rows and rows["Repositorios"].fillna("").astype(str).ne("").any()
    por_clave = df_index.set_index("_Clave", drop=False) if con_repos and "_Clave" in df_index else None
    for _, row in rows.iterrows():
        caracteristicas = [(c, str(row.get(c, "") or "")) for c in ("Tema", "Subtema", *utils.CHARACTERISTIC_COLUMNS)]
        # «No aplica» y «Sin clasificar» no dicen nada de la serie: no se muestran.
        caracteristicas = [(c, v) for c, v in caracteristicas if utils.plain(v) not in utils.EMPTY_VALUES | {"nan"}]
        repos = repositorios(row.get("Repositorios", ""), df_index, por_clave) if con_repos else []
        if repos:
            caracteristicas.append(("Origen", _copy_origin(row)))
            if row.get("Preferida") in ("Sí", "No"):
                caracteristicas.append(("Copia preferida", row.get("Preferida")))
        if any(c not in ("Tema",) for c, _ in caracteristicas) or repos:
            fichas.append({"id": str(row["_Clave"]), "nombre": str(row.get("Nombre serie", "")),
                           "caracteristicas": caracteristicas, "repositorios": repos})
    return fichas


def _render_fichas(selected_rows_global, df_index):
    fichas = ficha_series(selected_rows_global, df_index)
    if not fichas:
        return
    bloques = []
    for ficha in fichas:
        datos = "".join(
            f"<dt>{html.escape(c)}</dt><dd>{html.escape(v)}</dd>" for c, v in ficha["caracteristicas"])
        if ficha["repositorios"]:
            lista = "".join(f"<li>{html.escape(r)}</li>" for r in ficha["repositorios"])
            datos += f"<dt>También en</dt><dd><ul>{lista}</ul></dd>"
        bloques.append(f"<div class='ficha-serie'><div class='ficha-nombre'>{html.escape(ficha['nombre'])}</div>"
                       f"<dl>{datos}</dl></div>")
    with st.expander("Características de las series elegidas"):
        st.html("""<style>
        .ficha-serie {margin-bottom: 0.9rem;}
        .ficha-nombre {font-weight: 600; margin-bottom: 0.25rem;}
        .ficha-serie dl {display: grid; grid-template-columns: max-content 1fr; gap: 0.1rem 0.9rem; margin: 0;
                         font-size: 0.85rem;}
        .ficha-serie dt {color: #555;} .ficha-serie dd {margin: 0;}
        .ficha-serie ul {margin: 0; padding-left: 1.1rem;}
        .ficha-serie li, .ficha-serie dd, .ficha-serie dt {font-size: 0.85rem; line-height: 1.35;}
        @media (max-width: 640px) {
            /* En el celular, una sola columna: la etiqueta arriba y el valor debajo. */
            .ficha-serie dl {grid-template-columns: minmax(0, 1fr); gap: 0;}
            .ficha-serie dt {font-weight: 600; margin-top: 0.35rem;}
            .ficha-serie dd {overflow-wrap: anywhere;}
        }
        </style>""" + "".join(bloques))


def _estilo_descargas():
    st.markdown(
        """
        <style>
        /* Botones de accion/descarga de Macro: texto en una sola linea, fuente pareja y legible. */
        .st-key-descargas_macro div[data-testid="stDownloadButton"] button,
        .st-key-descargas_macro div[data-testid="stButton"] button {
            padding-left: 0.38rem !important;
            padding-right: 0.38rem !important;
            min-height: 2.35rem !important;
            white-space: nowrap !important;
        }
        .st-key-descargas_macro div[data-testid="stDownloadButton"] button p,
        .st-key-descargas_macro div[data-testid="stDownloadButton"] button span,
        .st-key-descargas_macro div[data-testid="stDownloadButton"] button div,
        .st-key-descargas_macro div[data-testid="stButton"] button p,
        .st-key-descargas_macro div[data-testid="stButton"] button span,
        .st-key-descargas_macro div[data-testid="stButton"] button div {
            font-size: 0.82rem !important;
            line-height: 1.08 !important;
            white-space: nowrap !important;
            overflow: visible !important;
            text-overflow: clip !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_descarga_base():
    """La base completa se ofrece siempre, con o sin series elegidas."""
    st.download_button(
        label="Descargar Base (Completa)",
        data=utils.get_full_database_archive(),
        file_name="SeriesMacro_base_e_indice.zip",
        mime="application/zip",
        width="stretch",
    )


def _render_sin_seleccion():
    """Sin series elegidas: el aviso y, en la columna de la descarga, la base completa."""
    _estilo_descargas()
    c_aviso, c_base = st.columns([7.3, 2.7], gap="small", vertical_alignment="center")
    with c_aviso:
        st.info("Seleccioná series en el buscador de abajo para graficar.")
    with c_base:
        _render_descarga_base()


def _render_botones_descarga(selected_rows_global, all_data_sheets):
    _estilo_descargas()
    excel_filtered = utils.convert_df_to_excel_filtered(selected_rows_global, all_data_sheets)

    b_void, b_col3, b_col4 = st.columns([4.6, 2.7, 2.7], gap="small")

    with b_col3:
        st.download_button(
            label="Descargar Datos (Filtrados)",
            data=excel_filtered,
            file_name="series_seleccion.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    with b_col4:
        _render_descarga_base()


def _render_descarga_coyuntura():
    """Atajo del buscador: la clave «abrete sesamo» ofrece el Excel de coyuntura vigente."""
    contenido = utils.load_coyuntura()
    if contenido is None:
        st.warning("El Excel de coyuntura todavía no está publicado en esta instancia.")
        return
    st.download_button(
        "Descargar Excel de coyuntura", data=contenido,
        file_name=os.path.basename(utils.COYUNTURA_PATH),
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="descarga_coyuntura",
    )


# En el celular (≤ 640 px) Streamlit apila cada columna en su renglón: los filtros ocupaban la primera
# pantalla entera. Acá van de a dos por renglón (el buscador, entero) y las columnas vacías no ocupan
# lugar. En escritorio no cambia nada. Mismo recurso que el encabezado de main.py.
FILTROS_CELULAR_CSS = """<style>
@media (max-width: 640px) {
    .st-key-filtros_buscador [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important; gap: 0.25rem 0.5rem !important;
    }
    .st-key-filtros_buscador [data-testid="stColumn"] {
        flex: 1 1 calc(50% - 0.25rem) !important; min-width: calc(50% - 0.25rem) !important;
        width: auto !important;
    }
    .st-key-filtros_buscador [data-testid="stColumn"]:has(.st-key-s_text) {
        flex-basis: 100% !important; min-width: 100% !important;
    }
    .st-key-filtros_buscador [data-testid="stColumn"]:not(:has([data-testid="stElementContainer"])) {
        display: none !important;
    }
}
</style>"""


def _characteristic_key(column):
    return "s_car_" + re.sub(r"\W+", "_", column.casefold())


def _render_buscador(df_index):
    """Buscador inferior y sincronizacion de seleccion."""
    st.markdown("### Buscador General")
    st.html(FILTROS_CELULAR_CSS)
    # Los filtros, en un contenedor con clave: en el celular van de a dos por renglón (CSS de arriba).
    with st.container(key="filtros_buscador"):
        # Subtema: sólo si el índice lo trae (un índice viejo no lo tiene).
        has_subtopics = df_index["Subtema"].ne("").any() if "Subtema" in df_index else False
        if has_subtopics:
            col1, col2, col_subtema, col3 = st.columns([2.5, 1, 1, 1])
        else:
            col1, col2, col3 = st.columns([2.5, 1, 1])
            col_subtema = None

        with col1:
            search_text = st.text_input("Buscar", placeholder="ej. PIB, Argentina...", key="s_text")
            if utils.pide_coyuntura(search_text):
                _render_descarga_coyuntura()
        with col2:
            temas = ["Todos"] + utils.sort_topics(df_index["Tema"].dropna().astype(str).unique())
            tema_sel = st.selectbox("Tema", temas, key="s_tema")
        subtema_sel = "Todos"
        if col_subtema is not None:
            topic_rows = df_index if tema_sel == "Todos" else df_index[df_index["Tema"] == tema_sel]
            subtemas = ["Todos"] + utils.sort_subtopics(v for v in topic_rows["Subtema"].unique() if v)
            if st.session_state.get("s_subtema", "Todos") not in subtemas:
                st.session_state["s_subtema"] = "Todos"
            with col_subtema:
                subtema_sel = st.selectbox("Subtema", subtemas, key="s_subtema")
        with col3:
            frequency_order = ["Diaria", "Mensual", "Trimestral", "Semestral", "Anual", "Irregular"]
            available_freqs = set(df_index["Frecuencia"].dropna().astype(str))
            freqs = ["Todas"] + [value for value in frequency_order if value in available_freqs]
            freqs += sorted(available_freqs.difference(frequency_order))
            freq_sel = st.selectbox("Frecuencia", freqs, key="s_freq")

        # «Institución» muestra y filtra el organismo productor (o la institución, si el índice no lo trae).
        producer = utils.PRODUCER_COLUMN
        institutions = ["Todas"] + utils.sort_classification_values(df_index[producer].dropna().unique())
        institution_col, *level_cols = st.columns(5)
        with institution_col:
            institution_sel = st.selectbox("Institución", institutions, key="s_institucion")
        # Cada nivel ofrece sólo lo que existe bajo la institución, el tema, el subtema y los niveles anteriores.
        parent_rows = df_index
        if institution_sel != "Todas":
            parent_rows = parent_rows[parent_rows[producer] == institution_sel]
        if tema_sel != "Todos":
            parent_rows = parent_rows[parent_rows["Tema"] == tema_sel]
        if subtema_sel != "Todos":
            parent_rows = parent_rows[parent_rows["Subtema"] == subtema_sel]
        hierarchy_values = []
        for level, (column, level_col) in enumerate(zip(HIERARCHY_COLUMNS, level_cols)):
            values = ["Todas"] + utils.sort_classification_values(
                v for v in parent_rows[column].dropna().astype(str).str.strip().unique() if v
            )
            key = f"s_hierarchy_{level}"
            if key in st.session_state and st.session_state[key] not in values:
                st.session_state[key] = "Todas"
            with level_col:
                selected = st.selectbox(LEVEL_LABELS[column], values, key=key)
            hierarchy_values.append(selected)
            if selected != "Todas":
                parent_rows = parent_rows[parent_rows[column] == selected]
        # Las características que tengan valores en el índice (uno viejo no trae ninguna), plegadas en
        # «Más filtros» para que en el celular se vean resultados en la primera pantalla. «Valoración» ya no
        # es filtro: lo reemplaza «Base de precios» (la columna sigue en la descarga).
        valuation_sel = "Todas"
        characteristics = [c for c in utils.CHARACTERISTIC_FILTERS if c in df_index and df_index[c].ne("").any()]
        characteristic_values = {}
        if characteristics:
            # El rótulo no cambia: si cambiara, Streamlit lo cerraría al elegir un valor.
            with st.expander("Más filtros", expanded=False):
                characteristic_cols = st.columns(len(characteristics))
                for column, column_col in zip(characteristics, characteristic_cols):
                    options = ["Todas"] + utils.sort_classification_values(v for v in df_index[column].unique() if v)
                    key = _characteristic_key(column)
                    if st.session_state.get(key, "Todas") not in options:
                        st.session_state[key] = "Todas"
                    with column_col:
                        characteristic_values[column] = st.selectbox(column, options, key=key)
        has_up_to_date = "Al día" in df_index and df_index["Al día"].ne("").any()
        has_duplicates = bool(df_index[utils.COPY_COLUMN].any()) if utils.COPY_COLUMN in df_index else False
        only_up_to_date = hide_duplicates = False
        if has_up_to_date or has_duplicates:
            check_cols = st.columns(4)
            if has_up_to_date:
                with check_cols[0]:
                    only_up_to_date = st.checkbox("Solo al día", key="s_al_dia",
                                                  help="Sólo las series con datos al día según su calendario de publicación.")
            if has_duplicates:
                with check_cols[1]:
                    hide_duplicates = st.checkbox(
                        "Ocultar duplicados de repositorio", value=True, key="s_ocultar_duplicados",
                        help="Una misma serie publicada en otro repositorio se muestra una sola vez.")

    df_filtered_view = utils.filter_data(
        df_index, search_text, institution_sel, hierarchy_values, tema_sel, freq_sel, valuation_sel,
        subtopic_filter=subtema_sel, characteristic_filters=characteristic_values,
        only_up_to_date=only_up_to_date, hide_duplicates=hide_duplicates,
    )
    filter_state = (tuple(characteristic_values.items()), only_up_to_date, hide_duplicates)
    c_cantidad, c_limpiar = st.columns([4, 1])
    with c_cantidad:
        st.caption(
            f"Cantidad de series: {len(df_filtered_view):,} de {len(df_index):,}"
            .replace(",", ".")
        )
    with c_limpiar:
        # Siempre a mano, también sin series elegidas.
        if st.button("Limpiar filtros", width="stretch"):
            for k in ["s_text", "s_institucion", "s_tema", "s_subtema", "s_freq", "s_valoracion",
                      "s_hierarchy_0", "s_hierarchy_1", "s_hierarchy_2", "s_hierarchy_3",
                      "s_al_dia", "s_ocultar_duplicados",
                      *[_characteristic_key(c) for c in utils.CHARACTERISTIC_FILTERS]]:
                st.session_state.pop(k, None)
            st.rerun()
    view_mode = st.radio(
        "Ver", list(VIEW_MODES), key="series_view_mode", horizontal=True,
        help="Grilla: todas las series en una tabla. Agrupado: un árbol desplegable de series, "
             "de tema a subtema e indicador, o por la institución que las produce.")
    if VIEW_MODES.get(view_mode):
        tree_key = (search_text, institution_sel, tuple(hierarchy_values), tema_sel, subtema_sel,
                    freq_sel, valuation_sel, filter_state, utils._database_version())
        series_tree.show(df_filtered_view, tree_key, VIEW_MODES[view_mode])
        return
    df_filtered_view["Seleccionar"] = df_filtered_view["_Clave"].isin(st.session_state["selected_ids"])
    df_filtered_view["Institución"] = df_filtered_view[producer]
    # Al navegador sólo van las columnas visibles (el índice tiene 38).
    visibles = ["Seleccionar", "Nombre serie", "Detalle", "Unidad", "Valoración", "Frecuencia",
                "Desde", "Hasta", "Tema", *(["Subtema"] if has_subtopics else []),
                "Institución", "Área", "Subárea 1", "Subárea 2", "Subárea 3",
                *characteristics, *(["Al día"] if has_up_to_date else [])]
    visibles = [c for c in visibles if c in df_filtered_view.columns]
    df_filtered_view = df_filtered_view[visibles + ["_Clave"]].copy()
    if "Unidad" in df_filtered_view.columns:
        df_filtered_view["Unidad"] = df_filtered_view["Unidad"].fillna("")

    stable_key = (f"editor_v5_{search_text}_{institution_sel}_{hierarchy_values}_{tema_sel}_{subtema_sel}"
                  f"_{freq_sel}_{valuation_sel}_{filter_state}")

    edited_df = st.data_editor(
        df_filtered_view,
        column_config={
            "Seleccionar": st.column_config.CheckboxColumn(
                "✓", help="Marcar para graficar", default=False, width="small"),
            "Nombre serie": st.column_config.TextColumn("Título", width="medium"),
            "Detalle": st.column_config.TextColumn("Detalle", width="large"),
            "Unidad": st.column_config.TextColumn("Unidad", width="medium"),
            "Desde": st.column_config.TextColumn("Desde", width="small"),
            "Hasta": st.column_config.TextColumn("Hasta", width="small"),
            "Institución": st.column_config.TextColumn("Institución", width="small"),
            "Área": st.column_config.TextColumn("Indicador", width="medium"),
            "Subárea 1": st.column_config.TextColumn("Cobertura", width="medium"),
            "Subárea 2": st.column_config.TextColumn("Apertura", width="medium"),
            "Subárea 3": st.column_config.TextColumn("Detalle", width="medium"),
            "Tema": st.column_config.TextColumn("Tema", width="small"),
            "Subtema": st.column_config.TextColumn("Subtema", width="medium"),
            "Frecuencia": st.column_config.TextColumn("Frecuencia", width="small"),
        },
        column_order=visibles,
        disabled=[c for c in visibles if c != "Seleccionar"],
        hide_index=True,
        width="stretch",
        height=520,
        key=stable_key,
    )

    new_selection = set(edited_df[edited_df["Seleccionar"]]["_Clave"])
    old_selection_in_view = set(df_filtered_view[df_filtered_view["Seleccionar"]]["_Clave"])

    added_ids = new_selection - old_selection_in_view
    removed_ids = old_selection_in_view - new_selection

    if added_ids or removed_ids:
        st.session_state["selected_ids"].update(added_ids)
        st.session_state["selected_ids"].difference_update(removed_ids)
        st.rerun()


def _construir_items_series(selected_rows_global, all_data_sheets):
    items = []

    for idx, row in selected_rows_global.iterrows():
        var_id = str(row["_Clave"])

        if var_id not in st.session_state["axes_config"]:
            st.session_state["axes_config"][var_id] = EJE_IZQUIERDO
        if var_id not in st.session_state["visibility_map"]:
            st.session_state["visibility_map"][var_id] = True
        if var_id not in st.session_state["chart_type_map"]:
            st.session_state["chart_type_map"][var_id] = "Línea"

        default_color = utils.PALETA_COLORES[idx % len(utils.PALETA_COLORES)]
        color_final = st.session_state["color_map"].get(var_id, default_color)
        color_final = _validar_color_hex(color_final, default_color)

        eje_pref = st.session_state["axes_config"][var_id]
        is_visible = st.session_state["visibility_map"][var_id]
        chart_type = _normalizar_tipo(st.session_state["chart_type_map"][var_id])

        tab_name = row["Pestaña"]
        var_name = row["Nombre serie"]
        column_name = row["Columna BD"]
        if tab_name not in all_data_sheets:
            continue

        serie = _preparar_serie(all_data_sheets[tab_name], column_name, var_id)
        if serie.empty:
            continue

        items.append(
            {
                "id": var_id,
                "name": var_name,
                "serie": serie,
                "color": color_final,
                "axis": eje_pref,
                "visible": is_visible,
                "type": chart_type,
            }
        )

    return items


def _render_grafico(items):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    plot_data_full = pd.DataFrame()

    for item in items:
        var_id = item["id"]
        var_name = item["name"]
        serie = item["serie"]
        color = item["color"]
        use_secondary = item["axis"] == EJE_DERECHO
        chart_type = item["type"]

        plot_data_full = serie if plot_data_full.empty else plot_data_full.join(serie, how="outer")

        if not item["visible"]:
            continue

        if chart_type == "Área":
            fig.add_trace(
                go.Scatter(
                    x=serie.index,
                    y=serie[var_id],
                    name=var_name,
                    fill="tozeroy",
                    mode="lines",
                    connectgaps=True,
                    line=dict(color=color, width=2),
                    hovertemplate="%{x|%d/%m/%Y}<br>%{y:,.2f}<extra></extra>",
                ),
                secondary_y=use_secondary,
            )
        elif chart_type == "Puntos":
            fig.add_trace(
                go.Scatter(
                    x=serie.index,
                    y=serie[var_id],
                    name=var_name,
                    mode="markers",
                    marker=dict(color=color, size=6),
                    hovertemplate="%{x|%d/%m/%Y}<br>%{y:,.2f}<extra></extra>",
                ),
                secondary_y=use_secondary,
            )
        else:
            fig.add_trace(
                go.Scatter(
                    x=serie.index,
                    y=serie[var_id],
                    name=var_name,
                    line=dict(color=color, width=2),
                    mode="lines",
                    connectgaps=True,
                    hovertemplate="%{x|%d/%m/%Y}<br>%{y:,.2f}<extra></extra>",
                ),
                secondary_y=use_secondary,
            )

    if plot_data_full.empty:
        st.info("No hay datos validos para las series seleccionadas")
        return

    fig.update_layout(
        hovermode="x unified",
        template="plotly_white",
        showlegend=False,
        margin=dict(l=0, r=0, t=30, b=0),
        height=500,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#000000"),
    )
    fig.update_xaxes(
        tickmode="auto",
        nticks=15,
        showspikes=True,
        spikemode="across",
        spikesnap="cursor",
        showline=True,
        spikecolor="gray",
        spikethickness=1,
        rangeslider=dict(
            visible=True,
            bgcolor="#F0F0F0",
            thickness=0.05,
            bordercolor=utils.COLOR_SLIDER_BORDE,
            borderwidth=1,
        ),
        rangeselector=dict(
            buttons=list(
                [
                    dict(count=6, label="6m", step="month", stepmode="backward"),
                    dict(count=1, label="1y", step="year", stepmode="backward"),
                    dict(step="all", label="Todo"),
                ]
            ),
            bgcolor="#FFFFFF",
            activecolor="#EAEAEA",
            font=dict(color="#000000"),
        ),
        type="date",
        showgrid=True,
        gridcolor="#EAEAEA",
    )
    fig.update_yaxes(title_text="", secondary_y=False, showgrid=True, gridcolor="#EAEAEA")
    fig.update_yaxes(title_text="", secondary_y=True, showgrid=False)

    st.plotly_chart(fig, width="stretch", config={"displayModeBar": True, "displaylogo": False})


def show(df_index):
    """Vista Macro. Orden real: grafico, grilla de series, botones y buscador."""
    selected_rows_global = df_index[df_index["_Clave"].isin(st.session_state["selected_ids"])].copy()
    selected_sheets = tuple(selected_rows_global["Pestaña"].dropna().astype(str).unique())
    all_data_sheets = utils.load_data_sheets(selected_sheets)

    if selected_rows_global.empty:
        with st.container(key="descargas_macro"):
            _render_sin_seleccion()
    else:
        st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)
        items = _construir_items_series(selected_rows_global, all_data_sheets)
        _render_grafico(items)
        with st.container(key="grilla_series"):
            _render_controles_series([{k: v for k, v in item.items() if k != "serie"} for item in items])
        _render_fichas(selected_rows_global, df_index)
        with st.container(key="descargas_macro"):
            _render_botones_descarga(selected_rows_global, all_data_sheets)

    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)
    _render_buscador(df_index)
