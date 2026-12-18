import streamlit as st
import pandas as pd
import numpy as np
import os
import base64
import io
import re
import threading
import unicodedata
import zipfile

try:
    import python_calamine  # noqa: F401
    # BD.xlsx pesa 42 MB: openpyxl tarda ~14 s en abrirla por cada lectura, calamine ~0,1 s.
    EXCEL_ENGINE = 'calamine'
except ImportError:
    EXCEL_ENGINE = None

# --- CONFIGURACIÓN DE RUTAS Y CONSTANTES ---
# La base (42 MB) no está en git desde el 18/12/2026. Se usa la copia local si existe (la que pega cada día
# la corrida del servidor de la UBA) y, si no (Streamlit Cloud), la del release fijo «base» de este
# repositorio, bajada a una carpeta temporal y revisada a lo sumo una vez por hora (ETag). Para publicar
# una base nueva: gh release upload base bds/BD.xlsx --clobber -R HermesBV/SeriesMacro
FILE_PATH = 'bds/BD.xlsx'
BASE_RELEASE_URL = 'https://github.com/HermesBV/SeriesMacro/releases/download/base/BD.xlsx'
BASE_CACHE_PATH = os.path.join(__import__('tempfile').gettempdir(), 'seriesmacro-base', 'BD.xlsx')
BASE_REVISAR_CADA = 3600   # segundos entre consultas al release
INDEX_PATH = 'bds/IndiceSeries.xlsx'
LOGO_PATH = 'estetica/logo-iiep-macro.png'
SOURCE_HEYMANN = "iiep"
ID_HEYMANN = "itcrb-eeuu-empalmado-importacion-m"
SHEET_HEYMANN = "IIEP ITCRB EEUU M"
# Excel de coyuntura que actualiza SeriesScraper (coyuntura/actualizador); se
# descarga escribiendo la clave en el buscador de Series Macro.
COYUNTURA_PATH = 'coyuntura/coyuntura iiep reemplazar.xlsx'
CLAVE_COYUNTURA = 'abrete sesamo'

# --- CONFIGURACIÓN DE COLORES (NUEVA PALETA) ---
COLOR_FONDO_PAGINA = "#FFFFFF"     
COLOR_BANNER_SUPERIOR = "#FFFFFF"  
COLOR_TEXTO_PRINCIPAL = "#000000"  
COLOR_SLIDER_BORDE = "#049c82"     

# Paleta Principal: Naranja, Verde, Azul, Rojo, Amarillo
PALETA_COLORES = [
    "#f05f30", "#049c82", "#3774AC", "#bc2f29", "#d5cd65"
]

# --- FUNCIONES DE CARGA DE DATOS ---
CODED_METADATA_COLUMNS = {
    'ID', 'Código fuente', 'Nombre serie', 'Variable', 'Valoración', 'Descripción',
    'Frecuencia', 'Pestaña BD', 'Columna BD', 'Origen', 'Tema dataset', 'Estado', 'Fuente',
}
# Los 12 temas de la taxonomía, en su orden. Un tema sin series no se muestra.
TOPIC_ORDER = (
    'Actividad y producto', 'Precios', 'Trabajo e ingresos', 'Indicadores empresariales',
    'Sociedad y demografía', 'Sector externo', 'Dinero y bancos', 'Finanzas públicas',
    'Deuda y endeudamiento', 'Mercados financieros', 'Ciclo económico', 'Economía internacional',
)
TOPICS = {name.casefold(): name for name in TOPIC_ORDER}
# Los subtemas de cada tema, en el orden de la taxonomía (copia de SUBTEMAS en
# tools/taxonomia/arbol.py de SeriesScraper; una prueba compara las dos).
SUBTOPIC_ORDER = {
    'Actividad y producto': (
        'PIB y oferta y demanda globales', 'Producto por rama de actividad', 'Ingreso nacional y ahorro',
        'Actividad mensual', 'Industria', 'Construcción', 'Agro, pesca y energía', 'Comercio y servicios',
    ),
    'Precios': (
        'Precios al consumidor', 'Precios mayoristas y del productor', 'Precios implícitos del PIB',
        'Precios internacionales de productos básicos', 'Expectativas de inflación',
    ),
    'Trabajo e ingresos': ('Mercado de trabajo', 'Empleo registrado', 'Salarios', 'Distribución del ingreso'),
    'Indicadores empresariales': (
        'Márgenes empresariales', 'Rentabilidad y costos por sector', 'Balances y demografía de empresas',
    ),
    'Sociedad y demografía': ('Pobreza e indigencia', 'Población', 'Condiciones de vida'),
    'Sector externo': (
        'Balance de pagos', 'Posición de inversión internacional', 'Inversión extranjera directa',
        'Reservas internacionales', 'Comercio exterior: totales e índices', 'Exportaciones', 'Importaciones',
        'Balance cambiario y mercado de cambios', 'Tipo de cambio nominal', 'Tipo de cambio real y competitividad',
        'Turismo internacional',
    ),
    'Dinero y bancos': (
        'Base monetaria', 'Agregados monetarios y depósitos', 'Préstamos y crédito', 'Tasas de interés',
        'Balance del BCRA', 'Entidades financieras', 'Indexación', 'Medios de pago',
    ),
    'Finanzas públicas': (
        'Recaudación tributaria', 'Cuenta ahorro-inversión-financiamiento', 'Gasto público consolidado',
        'Seguridad social y política de ingresos',
    ),
    'Deuda y endeudamiento': ('Deuda externa', 'Endeudamiento del sector privado', 'Deuda pública nacional y provincial'),
    'Mercados financieros': ('Renta variable', 'Renta fija y riesgo país', 'Fondos comunes de inversión', 'Futuros de dólar'),
    'Ciclo económico': (
        'Confianza y expectativas', 'Índices de difusión', 'Indicadores compuestos', 'Cronología', 'Producto potencial',
    ),
    'Economía internacional': (
        'Brasil', 'Estados Unidos y tasas internacionales', 'Comparaciones internacionales', 'Commodities',
        'Tipos de cambio de socios',
    ),
}
# Columnas que el índice agrega con la taxonomía (interfaz congelada del 12/12/2026).
# Un índice viejo no las trae: se leen como texto vacío y la web anda igual.
TAXONOMY_COLUMNS = (
    'Subtema', 'Organismo productor', 'Canal', 'Transformación', 'Tipo de medida', 'Ajuste',
    'Base de precios', 'Moneda', 'Escala', 'Base del índice', 'Nivel geográfico', 'Geografía',
    'Al día', 'Clave de concepto', 'Repositorios', 'Preferida',
)
PRODUCER_COLUMN = '_Productor'
# Copia de repositorio que se oculta: `Preferida` = «No» y alguna de sus otras copias se ve en la
# web y no es «No». Si la preferida no se publica acá (p. ej. Hacienda en pausa), la copia queda.
COPY_COLUMN = '_Copia'
# Características que se muestran en la ficha de una serie, con su etiqueta, y las que se filtran.
CHARACTERISTIC_COLUMNS = (
    'Organismo productor', 'Canal', 'Transformación', 'Tipo de medida', 'Ajuste', 'Base de precios',
    'Moneda', 'Escala', 'Base del índice', 'Nivel geográfico', 'Geografía', 'Al día',
)
CHARACTERISTIC_FILTERS = ('Transformación', 'Ajuste', 'Base de precios', 'Moneda', 'Geografía')
# El buscador mira estos campos (precalculados en minúsculas en SEARCH_COLUMN al cargar el índice).
SEARCH_COLUMN = '_Busqueda'
# Como la v2: título, detalle, institución, subtema, indicador, subáreas, características (sin
# «Al día» ni los valores que no dicen nada), fuente e ID.
SEARCH_COLUMNS = (
    'Nombre serie', 'Detalle', 'Institución', PRODUCER_COLUMN, 'Subtema', 'Área', 'Subárea 1', 'Subárea 2',
    'Subárea 3', *[c for c in CHARACTERISTIC_COLUMNS if c not in ('Al día', 'Organismo productor')],
    'Código fuente', 'ID',
)
# Valores que no dicen nada de la serie: no se buscan ni se muestran en la ficha.
EMPTY_VALUES = {'', 'sin clasificar', 'no aplica'}
# Nombres viejos (índices anteriores a la taxonomía de 12 temas) y variantes.
TOPIC_ALIASES = {
    'actividad': 'Actividad y producto',
    'moneda y sistema financiero': 'Dinero y bancos',
    'riesgo país': 'Mercados financieros',
    'salarios': 'Trabajo e ingresos',
    'tipo de cambio': 'Sector externo',
    'trabajo': 'Trabajo e ingresos',
}


def _clean_text(value):
    """Texto de una celda sin espacios de más; vacío si falta."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return ''
    text = ' '.join(str(value).split())
    return '' if text.casefold() in {'nan', 'none', 'null'} else text


def normalize_topic(value):
    name = ' '.join(str(value).split()).strip() if pd.notna(value) else ''
    if not name or name.casefold() == 'sin clasificar':
        return 'Sin clasificar'
    key = name.casefold()
    if key in TOPIC_ALIASES:
        return TOPIC_ALIASES[key]
    if key in TOPICS:
        return TOPICS[key]
    raise ValueError(f'Tema no reconocido: {name!r}. Revisar la taxonomía del inventario.')


def _load_coded_metadata(excel_file):
    """Carga el inventario plano generado por SeriesScraper."""
    if 'Codificacion' not in excel_file.sheet_names:
        return None

    df = pd.read_excel(excel_file, sheet_name='Codificacion')

    if not CODED_METADATA_COLUMNS.issubset(df.columns):
        return None

    if 'Unidad' not in df.columns and 'Unidades' not in df.columns:
        return None

    frequency_names = {
        'A': 'Anual', 'S': 'Semestral', 'T': 'Trimestral',
        'M': 'Mensual', 'D': 'Diaria', 'I': 'Irregular',
    }
    # La clasificación se registra en Codificacion y no se infiere de títulos de dataset.
    if 'Institución' not in df.columns:
        code = df['Código fuente'].fillna('').astype(str).str.strip()
        owners = df.get('Responsable dataset', pd.Series('', index=df.index)).fillna('').astype(str).str.casefold()
        df['Institución'] = 'Sin clasificar'
        df.loc[code.str.startswith('indec-') | owners.str.contains('indec'), 'Institución'] = 'INDEC'
        df.loc[code.str.startswith('bcra') | owners.str.contains('banco central'), 'Institución'] = 'BCRA'
        df.loc[code.str.startswith('mecon-') | owners.str.contains('hacienda|ministerio de econom'), 'Institución'] = 'MECON'
        df.loc[code.eq('iiep'), 'Institución'] = 'IIEP'
    for column in ['Área', 'Subárea 1', 'Subárea 2', 'Subárea 3']:
        if column not in df.columns:
            df[column] = ''
    for column in ['Archivo origen', 'Grupo de hojas', 'Hoja origen',
                   'Grupo de series 1', 'Grupo de series 2']:
        if column not in df.columns:
            df[column] = ''
    for column in TAXONOMY_COLUMNS:
        if column in df.columns:
            df[column] = df[column].map(_clean_text)
        else:
            df[column] = ''
    # Quién produce la serie: el organismo productor; si el índice no lo trae, la institución.
    institution = df['Institución'].map(_clean_text)
    df[PRODUCER_COLUMN] = df['Organismo productor'].where(df['Organismo productor'].ne(''), institution)
    df.loc[df[PRODUCER_COLUMN].eq(''), PRODUCER_COLUMN] = 'Sin clasificar'
    if 'Tema' not in df.columns:
        df['Tema'] = df['Tema dataset'].fillna('Sin clasificar').astype(str).str.strip()
    df['Tema'] = df['Tema'].map(normalize_topic)
    df['Frecuencia código'] = df['Frecuencia'].astype(str).str.strip()
    df['Frecuencia'] = df['Frecuencia código'].map(frequency_names).fillna(df['Frecuencia código'])
    df = df.rename(columns={'Pestaña BD': 'Pestaña', 'Unidades': 'Unidad'})
    def format_period(value, code):
        date = pd.to_datetime(value, errors='coerce')
        if pd.isna(date):
            return ''
        if code == 'A':
            return date.strftime('%Y')
        if code == 'S':
            return date.strftime('%Y-01' if date.month <= 6 else '%Y-07')
        if code == 'T':
            month = ((date.month - 1) // 3) * 3 + 1
            return f'{date.year:04d}-{month:02d}'
        if code == 'M':
            return date.strftime('%Y-%m')
        return date.strftime('%Y-%m-%d')
    codes = df['Frecuencia código'].astype(str).str.strip()
    if 'Desde' not in df.columns:
        df['Desde'] = [format_period(value, code) for value, code in zip(df.get('Fecha inicio'), codes)]
    if 'Hasta' not in df.columns:
        df['Hasta'] = [format_period(value, code) for value, code in zip(df.get('Fecha fin'), codes)]

    def build_detail(row):
        description = str(row['Descripción']).strip() if pd.notna(row['Descripción']) else ''
        if len(description) >= 45:
            return description
        parts = [description] if description else []
        dataset = str(row['Título dataset']).strip() if pd.notna(row.get('Título dataset')) else ''
        unit = str(row['Unidad']).strip() if pd.notna(row.get('Unidad')) else ''
        start = str(row['Desde']).strip() if pd.notna(row.get('Desde')) else ''
        end = str(row['Hasta']).strip() if pd.notna(row.get('Hasta')) else ''
        if dataset and dataset.casefold() not in description.casefold():
            parts.append(f'Conjunto: {dataset}')
        if unit and unit.casefold() not in description.casefold() and unit != 'Ver descripción de la serie':
            parts.append(f'Unidad: {unit}')
        if start and end and start != end:
            parts.append(f'Período: {start}–{end}')
        return ' · '.join(parts)

    df['Detalle'] = df.apply(build_detail, axis=1)

    # Algunos catálogos publican dos series con exactamente los mismos metadatos
    # visibles. En esos casos el ID nativo es la única diferencia verificable.
    visible_columns = [
        'Nombre serie', 'Detalle', 'Unidad', 'Valoración', 'Tema', 'Frecuencia',
    ]
    visual_key = df[visible_columns].fillna('').astype(str).apply(
        lambda column: column.str.replace(r'\s+', ' ', regex=True).str.strip().str.casefold()
    )
    ambiguous = visual_key.duplicated(keep=False)
    suffix = ' · ID: ' + df['ID'].astype(str).str.strip()
    df.loc[ambiguous, 'Detalle'] = df.loc[ambiguous, 'Detalle'] + suffix.loc[ambiguous]
    df['_Clave'] = df['Código fuente'].astype(str).str.strip() + '::' + df['ID'].astype(str).str.strip()
    df[SEARCH_COLUMN] = _search_text(df)
    return df


def _only_chartable_series(df, excel_file):
    """Separa series numéricas de entradas documentales como Comunicaciones BCRA."""
    sheet_names = set(excel_file.sheet_names)
    chartable = df[
        df['Pestaña'].isin(sheet_names)
        & df['Columna BD'].notna()
        & df['Columna BD'].astype(str).str.strip().ne('')
    ].copy()
    # Hacienda queda en pausa hasta que se reemplace su scraper. Mantener
    # registros y datos locales permite retomarlos, pero no ofrecerlos en la web.
    source_code = chartable['Código fuente'].fillna('').astype(str).str.casefold()
    catalog_id = chartable.get('Catálogo ID', pd.Series('', index=chartable.index)).fillna('').astype(str).str.casefold()
    dataset_id = chartable.get('Dataset ID', pd.Series('', index=chartable.index)).fillna('').astype(str).str.casefold()
    dataset_title = chartable.get('Título dataset', pd.Series('', index=chartable.index)).fillna('').astype(str).str.casefold()
    owner = chartable.get('Responsable dataset', pd.Series('', index=chartable.index)).fillna('').astype(str).str.casefold()
    paused_hacienda = (
        source_code.eq('mecon-hacienda-caja')
        | (catalog_id.eq('sspm') & dataset_id.eq('452'))
        | dataset_title.str.contains('informe mensual de ingresos y gastos del sector público nacional no financiero', regex=False)
        | owner.str.contains('secretaría de hacienda', regex=False)
    ) & ~source_code.eq('mecon-imig')  # el IMIG propio (scraper_MECON_imig) sí se publica
    # Las exclusiones auditadas (Estado «EXCLUIDA») no se muestran en ningún lado; la descarga de la
    # base completa sigue trayéndolas en el índice.
    excluded = chartable.get('Estado', pd.Series('', index=chartable.index)).fillna('').astype(str).str.strip().str.upper().eq('EXCLUIDA')
    return chartable.loc[~paused_hacienda & ~excluded].copy()


def repository_keys(value):
    """Las claves `Código fuente::ID` de «Código fuente|ID; …»."""
    keys = []
    for part in str(value or '').split(';'):
        source, _, ident = part.strip().partition('|')
        if source.strip() and ident.strip():
            keys.append(f'{source.strip()}::{ident.strip()}')
    return keys


def mark_repository_copies(df):
    """Marca en COPY_COLUMN las copias que «Ocultar duplicados» y el Mapa sacan.

    Una serie con `Preferida` = «No» se oculta sólo si otra de sus copias está entre las que
    muestra la web y no es «No»: así nunca desaparece una serie cuya preferida no se publica acá.
    """
    df = df.copy()
    df[COPY_COLUMN] = False
    if 'Preferida' not in df.columns or '_Clave' not in df.columns:
        return df
    candidates = df['Preferida'].eq('No')
    if not candidates.any():
        return df
    shown = set(df.loc[~candidates, '_Clave'])
    df.loc[candidates, COPY_COLUMN] = [
        any(key in shown for key in repository_keys(value))
        for value in df.loc[candidates, 'Repositorios']
    ]
    return df


def get_base64_image(image_path):
    if os.path.exists(image_path):
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    return ""


_BASE_LOCK = threading.Lock()


def _bajar_base_del_release(destino):
    """Baja la base del release si cambió (ETag); devuelve True si quedó un archivo usable en ``destino``."""
    import requests
    marca = destino + '.etag'
    anterior = open(marca, encoding='utf-8').read().strip() if os.path.exists(marca) else ''
    cabeceras = {'If-None-Match': anterior} if anterior and os.path.exists(destino) else {}
    respuesta = requests.get(BASE_RELEASE_URL, headers=cabeceras, timeout=(15, 120), stream=True)
    if respuesta.status_code == 304:
        return True
    respuesta.raise_for_status()
    temporal = destino + '.descarga'
    with open(temporal, 'wb') as archivo:
        for bloque in respuesta.iter_content(1 << 20):
            archivo.write(bloque)
    with open(temporal, 'rb') as archivo:
        if archivo.read(2) != b'PK' or os.path.getsize(temporal) < 1_000_000:
            os.remove(temporal)
            raise ValueError('el release no devolvió un .xlsx')
    os.replace(temporal, destino)
    with open(marca, 'w', encoding='utf-8') as archivo:
        archivo.write(respuesta.headers.get('ETag', ''))
    return True


def base_path():
    """Ruta de la base: la copia local si existe; si no, la del release (bajada y revisada cada hora).

    Devuelve None si no hay ninguna: ``_load_metadata`` muestra el error. Si el release no responde y ya
    había una copia bajada, se sigue usando esa.
    """
    if os.path.exists(FILE_PATH):
        return FILE_PATH
    destino = BASE_CACHE_PATH
    revisada = destino + '.revisada'
    if os.path.exists(destino) and os.path.exists(revisada):
        import time
        if time.time() - os.path.getmtime(revisada) < BASE_REVISAR_CADA:
            return destino
    with _BASE_LOCK:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        try:
            _bajar_base_del_release(destino)
        except Exception as error:   # sin red o release caído: la copia anterior, si la hay
            print(f'AVISO base: no se pudo revisar el release ({error})', flush=True)
        if not os.path.exists(destino):
            return None
        with open(revisada, 'w', encoding='utf-8'):
            pass
        return destino


def _database_version():
    """Devuelve una huella barata que cambia cuando se reemplaza la base.

    Sin base o índice devuelve None y ``_load_metadata`` muestra el error.
    """
    ruta = base_path()
    if not (ruta and os.path.exists(INDEX_PATH)):
        return None
    data_stat = os.stat(ruta)
    index_stat = os.stat(INDEX_PATH)
    return data_stat.st_mtime_ns, data_stat.st_size, index_stat.st_mtime_ns, index_stat.st_size


@st.cache_data
def _load_metadata(database_version):
    ruta = base_path()
    if not ruta:
        st.error(f"No se encontró la base: ni {FILE_PATH} ni la del release ({BASE_RELEASE_URL}).")
        return None
    if not os.path.exists(INDEX_PATH):
        st.error(f"No se encontró el índice en {INDEX_PATH}.")
        return None
    with pd.ExcelFile(ruta, engine=EXCEL_ENGINE) as excel_file, \
            pd.ExcelFile(INDEX_PATH, engine=EXCEL_ENGINE) as index_file:
        df = _load_coded_metadata(index_file)
        if df is None:
            raise ValueError(
                "El índice no contiene la hoja 'Codificacion' con el esquema esperado."
            )
        df = _only_chartable_series(df, excel_file)
        df = mark_repository_copies(df)
    df['ID'] = df['ID'].astype(str).str.strip()
    if df['ID'].eq('').any() or df.duplicated(['Código fuente', 'ID']).any():
        raise ValueError("La hoja de codificación contiene claves de fuente e ID vacías o duplicadas.")
    return df


def load_metadata():
    return _load_metadata(_database_version())


@st.cache_resource(show_spinner=False)
def _precarga(database_version, _tareas):
    """Corre una vez por proceso y versión de la base, en un hilo: llena la caché (compartida por todas las
    sesiones) mientras se muestra la primera página, para que después ninguna vista lea BD.xlsx."""
    def correr():
        for tarea in _tareas:
            try:
                tarea()
            except Exception as error:   # la vista vuelve a intentarlo y muestra el error
                print(f'precarga: {tarea.__qualname__}: {error}', flush=True)
    hilo = threading.Thread(target=correr, name='precarga', daemon=True)
    hilo.start()
    return hilo


def precargar(*tareas):
    """Lanza la precarga en segundo plano la primera vez que corre la app (o cuando cambia la base)."""
    return _precarga(_database_version(), tareas)


def sort_classification_values(values):
    """Ubica los valores sin clasificación al final de los selectores."""
    return sorted(values, key=lambda value: (str(value).casefold() == 'sin clasificar', str(value).casefold()))


def sort_topics(values):
    """Los temas en el orden de la taxonomía (TOPIC_ORDER); otros después, y «Sin clasificar» al final."""
    order = {name: position for position, name in enumerate(TOPIC_ORDER)}
    return sorted(values, key=lambda value: (str(value).casefold() == 'sin clasificar',
                                             order.get(value, len(order)), str(value).casefold()))


def sort_subtopics(values):
    """Los subtemas en el orden de la taxonomía: por tema (TOPIC_ORDER) y, dentro, como en
    SUBTOPIC_ORDER; otros después, por nombre, y «Sin clasificar» al final."""
    order = {}
    for topic in TOPIC_ORDER:
        for subtopic in SUBTOPIC_ORDER.get(topic, ()):
            order.setdefault(subtopic, len(order))
    return sorted(values, key=lambda value: (str(value).casefold() == 'sin clasificar',
                                             order.get(value, len(order)), str(value).casefold()))


@st.cache_data(show_spinner=False)   # también la llama la precarga, fuera de una sesión
def _load_sheet_names(database_version):
    with pd.ExcelFile(base_path(), engine=EXCEL_ENGINE) as excel_file:
        return tuple(excel_file.sheet_names)


def load_sheet_names():
    return _load_sheet_names(_database_version())


@st.cache_data(show_spinner=False)   # también la llama la precarga, fuera de una sesión
def _load_data_sheets(sheet_names, database_version):
    names = [name for name in dict.fromkeys(sheet_names) if name]
    return pd.read_excel(base_path(), sheet_name=names, engine=EXCEL_ENGINE) if names else {}


def load_data_sheets(sheet_names):
    return _load_data_sheets(sheet_names, _database_version())


@st.cache_data(show_spinner=False)   # también la llama la precarga, fuera de una sesión
def _load_heymann_data(database_version):
    """Obtiene la serie mensual bilateral con EE.UU. desde el inventario maestro."""
    with pd.ExcelFile(base_path(), engine=EXCEL_ENGINE) as excel_file:
        metadata = pd.read_excel(INDEX_PATH, sheet_name='Codificacion', engine=EXCEL_ENGINE)
        row = metadata.loc[
            metadata['Código fuente'].astype(str).str.strip().eq(SOURCE_HEYMANN)
            & metadata['ID'].astype(str).str.strip().eq(ID_HEYMANN)
        ]
        if len(row) != 1:
            return None
        sheet = str(row.iloc[0]['Pestaña BD']).strip()
        column = str(row.iloc[0]['Columna BD']).strip()
        if sheet not in excel_file.sheet_names:
            return None
        data = pd.read_excel(excel_file, sheet_name=sheet)
    if data.empty or column not in data.columns:
        return None
    result = data.iloc[:, [0]].copy()
    result[column] = pd.to_numeric(data[column], errors='coerce')
    result.iloc[:, 0] = pd.to_datetime(result.iloc[:, 0], errors='coerce')
    return result.dropna().sort_values(result.columns[0]).reset_index(drop=True)


def load_heymann_data():
    return _load_heymann_data(_database_version())

def pide_coyuntura(texto):
    """True si el buscador recibió la clave «abrete sesamo» (sin importar tildes ni mayúsculas)."""
    import unicodedata
    plano = unicodedata.normalize('NFKD', str(texto or '')).encode('ascii', 'ignore').decode()
    return ' '.join(plano.casefold().split()) == CLAVE_COYUNTURA


def _coyuntura_version():
    try:
        estado = os.stat(COYUNTURA_PATH)
    except OSError:
        return None
    return estado.st_mtime_ns, estado.st_size


@st.cache_data
def _load_coyuntura(version):
    with open(COYUNTURA_PATH, 'rb') as archivo:
        return archivo.read()


@st.cache_data(ttl=3600)
def _download_coyuntura_cacheado(url, token):
    """Descarga el Excel desde una ubicación privada (secrets). Un error se
    propaga para que no quede cacheado una hora como «sin archivo»."""
    import requests
    headers = {'Authorization': f'Bearer {token}', 'Accept': 'application/octet-stream'} if token else {}
    respuesta = requests.get(url, headers=headers, timeout=60)
    respuesta.raise_for_status()
    return respuesta.content


def _download_coyuntura(url, token):
    import requests
    try:
        return _download_coyuntura_cacheado(url, token)
    except requests.RequestException:
        return None


def load_coyuntura():
    """Bytes del último Excel de coyuntura.

    Primero el archivo del repositorio; si no está, la URL privada configurada
    en secrets (COYUNTURA_URL y, opcionalmente, COYUNTURA_TOKEN), para servirlo
    sin versionarlo en un repositorio público.
    """
    version = _coyuntura_version()
    if version:
        return _load_coyuntura(version)
    try:
        url = st.secrets.get('COYUNTURA_URL')
        token = st.secrets.get('COYUNTURA_TOKEN', '')
    except Exception:
        return None
    return _download_coyuntura(url, token) if url else None


def get_full_database_archive():
    return _full_database_archive(_database_version())


@st.cache_data(max_entries=1)
def _full_database_archive(database_version):
    """Zip de la base completa; se arma una vez por versión y no en cada interacción."""
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(base_path(), arcname='BD.xlsx')
        archive.write(INDEX_PATH, arcname='IndiceSeries.xlsx')
    return output.getvalue()

# --- FUNCIONES DE FILTRADO Y EXPORTACIÓN ---
def plain(text):
    """Sin tildes, en minúsculas y con un solo espacio entre palabras (como `plano` de la v2)."""
    text = unicodedata.normalize('NFD', str(text or ''))
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return ' '.join(text.casefold().split())


def search_terms(query):
    """Términos de la búsqueda: palabras sueltas (todas tienen que estar) y "frases exactas"."""
    terms = []
    for quoted, word in re.findall(r'"([^"]+)"|(\S+)', str(query or '')):
        term = plain(quoted or word)
        if term:
            terms.append(term)
    return terms


def _search_text(df):
    """Texto en el que busca el buscador, sin tildes y en minúsculas: título, detalle, clasificación,
    características, fuente e ID. Cada valor distinto se normaliza una sola vez."""
    columns = [c for c in SEARCH_COLUMNS if c in df.columns]
    if not columns:
        return pd.Series('', index=df.index)
    characteristic = set(CHARACTERISTIC_COLUMNS) | {'Subtema'}
    parts = []
    for column in columns:
        values = df[column].fillna('').astype(str)
        memo = {}
        for value in values.unique():
            memo[value] = '' if column in characteristic and plain(value) in EMPTY_VALUES else plain(value)
        parts.append(values.map(memo))
    text = parts[0]
    for part in parts[1:]:
        text = text + ' ' + part
    return text


def filter_data(df, search_text, institution_filter, hierarchy_filters, topic_filter, freq_filter, valuation_filter="Todas",
                subtopic_filter="Todos", characteristic_filters=None, only_up_to_date=False, hide_duplicates=False):
    """Filtra el índice con los selectores del buscador.

    `characteristic_filters` es {columna: valor} («Todas» no filtra). `only_up_to_date` deja las de
    `Al día` = «Sí»; `hide_duplicates` saca las copias de repositorio (COPY_COLUMN; si falta,
    `Preferida` = «No»). Con un
    índice viejo esas columnas están vacías: «Solo al día» no deja ninguna y no se oculta nada.
    """
    # «Institución» en la web es el organismo productor (o la institución, si el índice no lo trae).
    producer = PRODUCER_COLUMN if PRODUCER_COLUMN in df.columns else 'Institución'
    mask = pd.Series(True, index=df.index)
    if institution_filter != "Todas":
        mask &= df[producer] == institution_filter
    for column, selected in zip(['Área', 'Subárea 1', 'Subárea 2', 'Subárea 3'], hierarchy_filters):
        if selected != 'Todas':
            mask &= df[column] == selected
    if topic_filter != "Todos":
        mask &= df['Tema'] == topic_filter
    if subtopic_filter not in ("Todos", "Todas"):
        mask &= df['Subtema'] == subtopic_filter
    if freq_filter != "Todas":
        mask &= df['Frecuencia'] == freq_filter
    if valuation_filter != "Todas":
        mask &= df['Valoración'] == valuation_filter
    for column, selected in (characteristic_filters or {}).items():
        if selected not in ("Todas", "Todos") and column in df.columns:
            mask &= df[column] == selected
    if only_up_to_date and 'Al día' in df.columns:
        mask &= df['Al día'] == 'Sí'
    if hide_duplicates and COPY_COLUMN in df.columns:
        mask &= ~df[COPY_COLUMN]
    elif hide_duplicates and 'Preferida' in df.columns:
        mask &= df['Preferida'] != 'No'
    keep = mask.to_numpy(copy=True)
    if search_text:
        # Se busca al final, sólo entre las que pasaron los selectores (`in` de Python es lo más rápido).
        terms = search_terms(search_text)
        text = (df[SEARCH_COLUMN] if SEARCH_COLUMN in df.columns else _search_text(df)).to_numpy()
        rows = np.flatnonzero(keep)
        keep[rows] = False
        for term in terms:   # cada palabra achica las filas que mira la siguiente
            rows = rows[[term in value for value in text[rows]]] if len(rows) else rows
        keep[rows] = True
    return df[keep].copy()

def convert_df_to_excel_filtered(metadata_selected, data_dict):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        internas = [c for c in metadata_selected.columns if str(c).startswith('_')]
        meta_to_save = metadata_selected.drop(columns=['Seleccionar', 'Fuente_Label', *internas], errors='ignore')
        meta_to_save.to_excel(writer, sheet_name='Indice', index=False)
        grouped = metadata_selected.groupby('Pestaña')
        for tab_name, group in grouped:
            if tab_name in data_dict:
                full_df = data_dict[tab_name].copy()
                if 'Fecha' not in full_df.columns and not full_df.empty:
                    full_df.rename(columns={full_df.columns[0]: 'Fecha'}, inplace=True)
                if 'Fecha' in full_df.columns:
                     full_df['Fecha'] = pd.to_datetime(full_df['Fecha'], errors='coerce')
                vars_to_keep = ['Fecha'] + [v for v in group['Columna BD'] if v in full_df.columns]
                filtered_tab_df = full_df[vars_to_keep].copy()
                filtered_tab_df.to_excel(writer, sheet_name=tab_name, index=False)
    return output.getvalue()

def convert_single_sheet_to_excel(df, sheet_name):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name=sheet_name, index=False)
    return output.getvalue()
