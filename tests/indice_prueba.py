"""Índices chicos para las pruebas: uno viejo (sin las columnas de la taxonomía) y uno nuevo.

Las filas son inventadas; sólo respetan el esquema de `Codificacion`.
"""
import io

import pandas as pd

BASE = {
    'Variable': '', 'Valoración': 'No aplica', 'Descripción': '', 'Origen': '', 'Tema dataset': '',
    'Estado': 'Activa', 'Fuente': '', 'Unidad': 'Índice', 'Título dataset': '',
    'Subárea 2': '', 'Subárea 3': '', 'Desde': '2017-01', 'Hasta': '2026-10',
}

FILAS_VIEJAS = [
    {'ID': 'ipc-m', 'Código fuente': 'indec-ipc', 'Nombre serie': 'IPC nivel general', 'Frecuencia': 'M',
     'Pestaña BD': 'IPC', 'Columna BD': 'ipc', 'Institución': 'INDEC', 'Área': 'IPC',
     'Subárea 1': 'Nacional', 'Tema': 'Precios'},
    {'ID': 'emae-m', 'Código fuente': 'indec-emae', 'Nombre serie': 'EMAE', 'Frecuencia': 'M',
     'Pestaña BD': 'EMAE', 'Columna BD': 'emae', 'Institución': 'INDEC', 'Área': 'EMAE',
     'Subárea 1': 'Total', 'Tema': 'Actividad'},
    {'ID': 'bm-d', 'Código fuente': 'bcra', 'Nombre serie': 'Base monetaria', 'Frecuencia': 'D',
     'Pestaña BD': 'BCRA', 'Columna BD': 'bm', 'Institución': 'BCRA', 'Área': 'Agregados monetarios',
     'Subárea 1': 'Base monetaria', 'Tema': 'Moneda y sistema financiero'},
    {'ID': '143.3_NO_PR_2004_A_21', 'Código fuente': 'datos.gob.ar', 'Nombre serie': 'Base monetaria',
     'Frecuencia': 'D', 'Pestaña BD': 'DGA', 'Columna BD': 'bm2', 'Institución': 'BCRA',
     'Área': 'Agregados monetarios', 'Subárea 1': 'Base monetaria', 'Tema': 'Moneda y sistema financiero'},
]

# Lo que agrega la taxonomía, por (Código fuente, ID). Los temas ya vienen con los nombres nuevos.
NUEVAS = {
    ('indec-ipc', 'ipc-m'): {
        'Tema': 'Precios', 'Subtema': 'Precios al consumidor', 'Organismo productor': 'INDEC',
        'Canal': 'Descarga directa', 'Transformación': 'Nivel', 'Tipo de medida': 'Índice',
        'Ajuste': 'Original', 'Base de precios': 'No aplica', 'Moneda': 'No aplica', 'Escala': 'No aplica',
        'Base del índice': 'dic-2016=100', 'Nivel geográfico': 'Total país', 'Geografía': 'Argentina',
        'Al día': 'Sí', 'Clave de concepto': '', 'Repositorios': '', 'Preferida': 'Sí'},
    ('indec-emae', 'emae-m'): {
        'Tema': 'Actividad y producto', 'Subtema': 'Actividad mensual', 'Organismo productor': '',
        'Canal': 'Descarga directa', 'Transformación': 'Nivel', 'Tipo de medida': 'Índice',
        'Ajuste': 'Desestacionalizada', 'Base de precios': 'Constantes', 'Moneda': 'No aplica',
        'Escala': 'No aplica', 'Base del índice': '2004=100', 'Nivel geográfico': 'Total país',
        'Geografía': 'Argentina', 'Al día': 'No', 'Clave de concepto': '', 'Repositorios': '',
        'Preferida': 'Sí'},
    ('bcra', 'bm-d'): {
        'Tema': 'Dinero y bancos', 'Subtema': 'Agregados monetarios', 'Organismo productor': 'BCRA',
        'Canal': 'Descarga directa', 'Transformación': 'Nivel', 'Tipo de medida': 'Saldo',
        'Ajuste': 'Original', 'Base de precios': 'Corrientes', 'Moneda': 'Moneda nacional',
        'Escala': 'Millones', 'Base del índice': '', 'Nivel geográfico': 'Total país',
        'Geografía': 'Argentina', 'Al día': 'Sí', 'Clave de concepto': 'base-monetaria-d',
        'Repositorios': 'datos.gob.ar|143.3_NO_PR_2004_A_21', 'Preferida': 'Sí'},
    ('datos.gob.ar', '143.3_NO_PR_2004_A_21'): {
        'Tema': 'Dinero y bancos', 'Subtema': 'Agregados monetarios', 'Organismo productor': 'BCRA',
        'Canal': 'datos.gob.ar', 'Transformación': 'Nivel', 'Tipo de medida': 'Saldo',
        'Ajuste': 'Original', 'Base de precios': 'Corrientes', 'Moneda': 'Moneda nacional',
        'Escala': 'Millones', 'Base del índice': '', 'Nivel geográfico': 'Total país',
        'Geografía': 'Argentina', 'Al día': 'No', 'Clave de concepto': 'base-monetaria-d',
        'Repositorios': 'bcra|bm-d', 'Preferida': 'No'},
}


def indice_viejo() -> pd.DataFrame:
    return pd.DataFrame([{**BASE, **fila} for fila in FILAS_VIEJAS])


def indice_nuevo() -> pd.DataFrame:
    filas = []
    for fila in FILAS_VIEJAS:
        filas.append({**BASE, **fila, **NUEVAS[(fila['Código fuente'], fila['ID'])]})
    return pd.DataFrame(filas)


def como_excel(df: pd.DataFrame) -> pd.ExcelFile:
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine='openpyxl') as escritor:
        df.to_excel(escritor, sheet_name='Codificacion', index=False)
    salida.seek(0)
    return pd.ExcelFile(salida, engine='calamine')


def cargar(df: pd.DataFrame) -> pd.DataFrame:
    """Lo que la web arma a partir de ese índice (sin filtrar por hojas de la base)."""
    import utils
    return utils.mark_repository_copies(utils._load_coded_metadata(como_excel(df)))


# Un subtema fijo por tema para la muestra del índice publicado: las pruebas no dependen de lo que
# traiga bds/ (ni de sus temas viejos o nuevos, ni de sus subtemas reales).
SUBTEMA_DE_PRUEBA = {
    'Actividad y producto': 'Actividad general',
    'Precios': 'Precios al consumidor',
    'Trabajo e ingresos': 'Mercado de trabajo',
    'Sociedad y demografía': 'Población',
    'Sector externo': 'Tipo de cambio',
    'Dinero y bancos': 'Agregados monetarios',
    'Finanzas públicas': 'Recursos y gastos',
    'Deuda y endeudamiento': 'Deuda externa',
    'Mercados financieros': 'Tasas de interés',
    'Ciclo económico': 'Confianza y expectativas',
    'Economía internacional': 'Precios internacionales',
}


def indice_publicado_con_taxonomia(ruta_indice: str, destino: str, por_fuente: int = 20) -> pd.DataFrame:
    """Una muestra del índice publicado (`bds/`) con las columnas nuevas, escrita en `destino`.

    Conserva las filas de IIEP (las usan las vistas de Indicadores IIEP) y toma `por_fuente`
    series de cada código fuente. Marca como copia no preferida la segunda serie de cada fuente.
    """
    df = pd.read_excel(ruta_indice, sheet_name='Codificacion', engine='calamine')
    codigo = df['Código fuente'].astype(str)
    muestra = pd.concat([df[codigo.str.startswith('iiep')],
                         df[~codigo.str.startswith('iiep')].groupby('Código fuente').head(por_fuente)])
    muestra = muestra.reset_index(drop=True)
    import utils
    muestra['Tema'] = muestra['Tema'].map(utils.normalize_topic)   # temas viejos o nuevos, da igual
    muestra['Subtema'] = muestra['Tema'].map(SUBTEMA_DE_PRUEBA).fillna('')
    # Las columnas de la taxonomía las pone la prueba, no el índice publicado.
    for columna in ('Clave de concepto', 'Repositorios', 'Preferida'):
        muestra[columna] = ''
    muestra['Organismo productor'] = muestra['Institución']
    muestra['Canal'] = ['datos.gob.ar' if c == 'datos.gob.ar' else 'Descarga directa' for c in muestra['Código fuente']]
    muestra['Transformación'] = 'Nivel'
    muestra['Tipo de medida'] = 'Índice'
    muestra['Ajuste'] = ['Desestacionalizada' if i % 3 == 0 else 'Original' for i in range(len(muestra))]
    muestra['Base de precios'] = 'No aplica'
    muestra['Moneda'] = ['Dólares' if i % 4 == 0 else 'Moneda nacional' for i in range(len(muestra))]
    muestra['Escala'] = 'No aplica'
    muestra['Base del índice'] = ''
    muestra['Nivel geográfico'] = 'Total país'
    muestra['Geografía'] = 'Argentina'
    muestra['Al día'] = ['Sí' if i % 2 == 0 else 'No' for i in range(len(muestra))]
    muestra['Clave de concepto'] = ''
    muestra['Repositorios'] = ''
    segunda = muestra.groupby('Código fuente').cumcount().eq(1) & ~muestra['Código fuente'].astype(str).str.startswith('iiep')
    muestra['Preferida'] = ['No' if copia else 'Sí' for copia in segunda]
    # Cada copia apunta a la primera serie de su fuente, que es la preferida.
    primera = muestra.groupby('Código fuente')['ID'].transform('first')
    muestra.loc[segunda, 'Repositorios'] = muestra.loc[segunda, 'Código fuente'] + '|' + primera[segunda]
    with pd.ExcelWriter(destino, engine='openpyxl') as escritor:
        muestra.to_excel(escritor, sheet_name='Codificacion', index=False)
    return muestra
