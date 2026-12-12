"""La web con el índice de la taxonomía nueva y con uno viejo."""
import unittest

import pandas as pd

import indice_prueba
import utils
from series_tree import next_groups, series_path
from view_mapa_datos import TOPIC_LEVELS, _branch_html, hierarchy_nodes
import view_macro


def nuevo_con_temas_viejos():
    df = indice_prueba.indice_nuevo()
    df['Tema'] = indice_prueba.indice_viejo()['Tema']
    return df


class ProductorTests(unittest.TestCase):
    def test_indice_viejo_trae_las_columnas_nuevas_vacias(self):
        df = indice_prueba.cargar(indice_prueba.indice_viejo())
        for columna in utils.TAXONOMY_COLUMNS:
            self.assertIn(columna, df.columns)
            self.assertTrue(df[columna].eq('').all(), columna)
        self.assertEqual(df[utils.PRODUCER_COLUMN].tolist(), df['Institución'].tolist())

    def test_productor_y_si_falta_la_institucion(self):
        df = indice_prueba.cargar(nuevo_con_temas_viejos())
        productor = dict(zip(df['ID'], df[utils.PRODUCER_COLUMN]))
        self.assertEqual(productor['ipc-m'], 'INDEC')
        self.assertEqual(productor['emae-m'], 'INDEC')          # vacío en el índice: cae en la institución
        self.assertEqual(productor['143.3_NO_PR_2004_A_21'], 'BCRA')

    def test_agrupado_y_mapa_por_productor(self):
        df = nuevo_con_temas_viejos()
        df.loc[df['ID'].eq('143.3_NO_PR_2004_A_21'), 'Institución'] = 'Ministerio de Economía'
        df = indice_prueba.cargar(df)
        self.assertEqual(series_path(df.iloc[3])[0], 'BCRA')
        self.assertEqual(next_groups(df, ()), [('BCRA', 2), ('INDEC', 2)])
        nodos = hierarchy_nodes(df)
        raices = dict(zip(nodos.loc[nodos['level'].eq(0), 'label'], nodos.loc[nodos['level'].eq(0), 'count']))
        self.assertEqual(raices, {'BCRA': 2, 'INDEC': 2})

    def test_sin_columna_productor_usa_la_institucion(self):
        filas = pd.DataFrame([{'Institución': 'INDEC', 'Área': 'IPC'}])
        self.assertEqual(series_path(filas.iloc[0]), ('INDEC', 'IPC'))
        self.assertEqual(hierarchy_nodes(filas)['label'].tolist(), ['INDEC', 'IPC'])

    def test_filtro_institucion_por_productor(self):
        df = nuevo_con_temas_viejos()
        df.loc[df['ID'].eq('143.3_NO_PR_2004_A_21'), 'Institución'] = 'Ministerio de Economía'
        df = indice_prueba.cargar(df)
        filtradas = utils.filter_data(df, '', 'BCRA', ['Todas'] * 4, 'Todos', 'Todas')
        self.assertEqual(sorted(filtradas['ID']), ['143.3_NO_PR_2004_A_21', 'bm-d'])
        self.assertTrue(utils.filter_data(df, '', 'Ministerio de Economía', ['Todas'] * 4, 'Todos', 'Todas').empty)

    def test_la_descarga_no_lleva_columnas_internas(self):
        df = indice_prueba.cargar(indice_prueba.indice_viejo())
        libro = pd.ExcelFile(__import__('io').BytesIO(utils.convert_df_to_excel_filtered(df, {})), engine='calamine')
        columnas = pd.read_excel(libro, sheet_name='Indice').columns
        self.assertFalse([c for c in columnas if str(c).startswith('_')])


class TemasTests(unittest.TestCase):
    def test_doce_temas_en_orden_y_nombres_viejos(self):
        self.assertEqual(len(utils.TOPIC_ORDER), 12)
        self.assertEqual(utils.TOPIC_ORDER[0], 'Actividad y producto')
        self.assertEqual(utils.TOPIC_ORDER[-1], 'Economía internacional')
        self.assertEqual(utils.normalize_topic('Actividad'), 'Actividad y producto')
        self.assertEqual(utils.normalize_topic('Moneda y sistema financiero'), 'Dinero y bancos')
        self.assertEqual(utils.normalize_topic('  dinero  y bancos '), 'Dinero y bancos')
        for tema in utils.TOPIC_ORDER:
            self.assertEqual(utils.normalize_topic(tema), tema)
        self.assertEqual(utils.normalize_topic(''), 'Sin clasificar')

    def test_temas_y_subtemas_iguales_al_arbol_del_scraper(self):
        """El orden de temas y subtemas de la web es el de tools/taxonomia/arbol.py de SeriesScraper."""
        import importlib.util
        import os
        carpeta = os.environ.get('SERIESSCRAPER_DIR', os.path.expanduser(
            '~/code/SeriesM/SeriesMacrov1/SeriesScraper/.claude/worktrees/taxonomia'))
        ruta = os.path.join(carpeta, 'tools', 'taxonomia', 'arbol.py')
        if not os.path.exists(ruta):
            self.skipTest(f'no está el árbol del scraper en {ruta} (SERIESSCRAPER_DIR)')
        spec = importlib.util.spec_from_file_location('arbol_scraper', ruta)
        arbol = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(arbol)
        self.assertEqual(utils.TOPIC_ORDER, tuple(arbol.TEMAS))
        self.assertEqual(utils.SUBTOPIC_ORDER, {tema: tuple(subs) for tema, subs in arbol.SUBTEMAS.items()})
        for viejo, nuevo in getattr(arbol, 'TEMAS_ANTERIORES', {}).items():
            self.assertEqual(utils.normalize_topic(viejo), nuevo)

    def test_subtemas_en_el_orden_de_la_taxonomia(self):
        self.assertEqual(utils.sort_subtopics(['Industria', 'Sin clasificar', 'Actividad mensual', 'Otro',
                                               'Precios al consumidor', 'PIB y oferta y demanda globales']),
                         ['PIB y oferta y demanda globales', 'Actividad mensual', 'Industria',
                          'Precios al consumidor', 'Otro', 'Sin clasificar'])
        df = indice_prueba.indice_nuevo()
        df.loc[df['ID'].eq('ipc-m'), ['Tema', 'Subtema']] = ['Actividad y producto', 'Construcción']
        df.loc[df['ID'].eq('emae-m'), 'Subtema'] = 'PIB y oferta y demanda globales'
        nodos = hierarchy_nodes(indice_prueba.cargar(df), TOPIC_LEVELS)
        html = _branch_html(nodos, topics=True)
        # El orden fijo, no el alfabético: «PIB y oferta…» antes que «Construcción».
        self.assertLess(html.index('tree-name">PIB y oferta'), html.index('tree-name">Construcción'))

    def test_indice_viejo_y_nuevo_quedan_con_los_mismos_temas(self):
        viejo = indice_prueba.cargar(indice_prueba.indice_viejo())
        nuevo = indice_prueba.cargar(indice_prueba.indice_nuevo())
        self.assertEqual(viejo['Tema'].tolist(), nuevo['Tema'].tolist())
        self.assertEqual(set(nuevo['Tema']), {'Precios', 'Actividad y producto', 'Dinero y bancos'})

    def test_agrupado_por_tema(self):
        df = indice_prueba.cargar(indice_prueba.indice_nuevo())
        self.assertEqual(series_path(df.iloc[2], 'tema'),
                         ('Dinero y bancos', 'Agregados monetarios', 'Agregados monetarios', 'Base monetaria'))
        self.assertEqual(next_groups(df, (), 'tema'),
                         [('Dinero y bancos', 2), ('Actividad y producto', 1), ('Precios', 1)])
        self.assertEqual(next_groups(df, ('Precios',), 'tema'), [('Precios al consumidor', 1)])
        # Un índice viejo, sin Subtema, salta ese nivel.
        viejo = indice_prueba.cargar(indice_prueba.indice_viejo())
        self.assertEqual(series_path(viejo.iloc[0], 'tema'), ('Precios', 'IPC', 'Nacional'))

    def test_filtro_subtema(self):
        df = indice_prueba.cargar(indice_prueba.indice_nuevo())
        filtradas = utils.filter_data(df, '', 'Todas', ['Todas'] * 4, 'Todos', 'Todas',
                                      subtopic_filter='Agregados monetarios')
        self.assertEqual(len(filtradas), 2)
        self.assertEqual(len(utils.filter_data(df, '', 'Todas', ['Todas'] * 4, 'Todos', 'Todas')), 4)


def filtrar(df, **opciones):
    return utils.filter_data(df, opciones.pop('texto', ''), 'Todas', ['Todas'] * 4, 'Todos', 'Todas', **opciones)


class CaracteristicasTests(unittest.TestCase):
    def setUp(self):
        self.nuevo = indice_prueba.cargar(indice_prueba.indice_nuevo())
        self.viejo = indice_prueba.cargar(indice_prueba.indice_viejo())

    def test_filtros_de_caracteristicas(self):
        self.assertEqual(filtrar(self.nuevo, characteristic_filters={'Ajuste': 'Desestacionalizada'})['ID'].tolist(),
                         ['emae-m'])
        self.assertEqual(len(filtrar(self.nuevo, characteristic_filters={'Moneda': 'Moneda nacional',
                                                                         'Geografía': 'Argentina'})), 2)
        self.assertEqual(len(filtrar(self.nuevo, characteristic_filters={'Moneda': 'Todas'})), 4)

    def test_solo_al_dia_y_ocultar_duplicados(self):
        self.assertEqual(sorted(filtrar(self.nuevo, only_up_to_date=True)['ID']), ['bm-d', 'ipc-m'])
        self.assertNotIn('143.3_NO_PR_2004_A_21', filtrar(self.nuevo, hide_duplicates=True)['ID'].tolist())
        self.assertEqual(len(filtrar(self.nuevo, hide_duplicates=True)), 3)
        # Índice viejo: «Preferida» vacía no oculta nada.
        self.assertEqual(len(filtrar(self.viejo, hide_duplicates=True)), 4)

    def test_copia_cuya_preferida_no_se_publica_no_se_oculta(self):
        # La preferida (bcra|bm-d) no está entre las que muestra la web: la copia queda visible.
        sin_preferida = utils.mark_repository_copies(self.nuevo[self.nuevo['ID'].ne('bm-d')])
        self.assertFalse(sin_preferida[utils.COPY_COLUMN].any())
        self.assertIn('143.3_NO_PR_2004_A_21', filtrar(sin_preferida, hide_duplicates=True)['ID'].tolist())
        self.assertEqual(self.nuevo[utils.COPY_COLUMN].sum(), 1)

    def test_el_texto_busca_en_las_caracteristicas(self):
        self.assertEqual(filtrar(self.nuevo, texto='desestacionalizada')['ID'].tolist(), ['emae-m'])
        self.assertEqual(sorted(filtrar(self.nuevo, texto='MONEDA NACIONAL')['ID']),
                         ['143.3_NO_PR_2004_A_21', 'bm-d'])
        self.assertEqual(filtrar(self.nuevo, texto='Agregados monetarios', hide_duplicates=True)['ID'].tolist(), ['bm-d'])
        self.assertEqual(filtrar(self.viejo, texto='ipc (')['ID'].tolist(), [])   # literal, no regex
        self.assertEqual(filtrar(self.viejo, texto='emae')['ID'].tolist(), ['emae-m'])

    def test_ficha_con_caracteristicas_y_repositorios(self):
        filas = self.nuevo[self.nuevo['ID'].eq('bm-d')]
        ficha, = view_macro.ficha_series(filas, self.nuevo)
        caracteristicas = dict(ficha['caracteristicas'])
        self.assertEqual(caracteristicas['Moneda'], 'Moneda nacional')
        self.assertEqual(caracteristicas['Subtema'], 'Agregados monetarios')
        self.assertEqual(caracteristicas['Al día'], 'Sí')
        self.assertNotIn('Preferida', caracteristicas)
        self.assertNotIn('Escala', dict(view_macro.ficha_series(self.nuevo[self.nuevo['ID'].eq('ipc-m')], self.nuevo)[0]['caracteristicas']))
        self.assertNotIn('Clave de concepto', caracteristicas)
        self.assertEqual(ficha['repositorios'], ['Base monetaria · datos.gob.ar · Diaria · 2017-01 a 2026-10'])
        self.assertEqual(caracteristicas['Origen'], 'Descarga directa')
        self.assertEqual(caracteristicas['Copia preferida'], 'Sí')
        # Desde la copia, la preferida se marca.
        copia, = view_macro.ficha_series(self.nuevo[self.nuevo['ID'].eq('143.3_NO_PR_2004_A_21')], self.nuevo)
        self.assertEqual(copia['repositorios'], ['Base monetaria · Descarga directa · Diaria · 2017-01 a 2026-10 (preferida)'])
        self.assertEqual(dict(copia['caracteristicas'])['Copia preferida'], 'No')
        # Un repositorio que la web no publica (excluido o en pausa) no se lista.
        sin_copia = self.nuevo[self.nuevo['ID'].ne('143.3_NO_PR_2004_A_21')]
        self.assertEqual(view_macro.ficha_series(sin_copia[sin_copia['ID'].eq('bm-d')], sin_copia)[0]['repositorios'], [])
        self.assertEqual(view_macro.ficha_series(self.viejo, self.viejo), [])

    def test_mapa_por_tema_subtema_indicador(self):
        nodos = hierarchy_nodes(self.nuevo, TOPIC_LEVELS)
        dinero = nodos[nodos['id'].str.startswith('Dinero y bancos')]
        self.assertEqual(dinero['label'].tolist(), ['Dinero y bancos', 'Agregados monetarios', 'Agregados monetarios'])
        self.assertEqual(dinero['count'].tolist(), [2, 2, 2])
        self.assertNotIn('Indicadores empresariales', nodos['label'].tolist())   # tema vacío
        viejos = hierarchy_nodes(self.viejo, TOPIC_LEVELS)
        self.assertEqual(viejos.loc[viejos['level'].eq(1), 'label'].tolist(), ['EMAE', 'Agregados monetarios', 'IPC'])
        html = _branch_html(nodos, topics=True)
        # Raíces en el orden de la taxonomía, no por cantidad.
        self.assertLess(html.index('tree-name">Actividad y producto'), html.index('tree-name">Precios'))
        self.assertLess(html.index('tree-name">Precios'), html.index('tree-name">Dinero y bancos'))

    def test_mapa_sin_copias_de_repositorio(self):
        from view_mapa_datos import without_repository_copies
        self.assertEqual(len(without_repository_copies(self.nuevo)), 3)
        self.assertNotIn('143.3_NO_PR_2004_A_21', without_repository_copies(self.nuevo)['ID'].tolist())
        self.assertEqual(len(without_repository_copies(self.viejo)), 4)
        self.assertEqual(len(without_repository_copies(self.viejo.drop(columns='Preferida'))), 4)

    def test_temas_en_el_orden_de_la_taxonomia(self):
        self.assertEqual(utils.sort_topics(['Sin clasificar', 'Precios', 'Economía internacional',
                                            'Actividad y producto', 'Dinero y bancos']),
                         ['Actividad y producto', 'Precios', 'Dinero y bancos', 'Economía internacional',
                          'Sin clasificar'])


class CopiasQueSeLeenIgualTests(unittest.TestCase):
    def test_se_distinguen_por_la_hoja_y_si_no_por_el_id(self):
        df = indice_prueba.indice_nuevo()
        copia = df[df['ID'].eq('143.3_NO_PR_2004_A_21')].iloc[0].to_dict()
        otra = {**copia, 'ID': '148.3_OTRA', 'Columna BD': 'bm3'}
        copia['Hoja origen'], otra['Hoja origen'] = '4.1.1 IPC NG', '4.1.6 IPC Categorias'
        copia['Título dataset'] = otra['Título dataset'] = 'IPC. Base diciembre 2016.'
        df = df[df['ID'].ne('143.3_NO_PR_2004_A_21')]
        df = indice_prueba.pd.concat([df, indice_prueba.pd.DataFrame([copia, otra])], ignore_index=True)
        df.loc[df['ID'].eq('bm-d'), 'Repositorios'] = 'datos.gob.ar|143.3_NO_PR_2004_A_21; datos.gob.ar|148.3_OTRA'
        df = indice_prueba.cargar(df)
        ficha, = view_macro.ficha_series(df[df['ID'].eq('bm-d')], df)
        self.assertEqual(ficha['repositorios'], [
            'Base monetaria · datos.gob.ar · IPC. Base diciembre 2016. · Diaria · 2017-01 a 2026-10 · 4.1.1 IPC NG',
            'Base monetaria · datos.gob.ar · IPC. Base diciembre 2016. · Diaria · 2017-01 a 2026-10 · 4.1.6 IPC Categorias'])
        df.loc[df['ID'].eq('148.3_OTRA'), 'Hoja origen'] = '4.1.1 IPC NG'
        ficha, = view_macro.ficha_series(df[df['ID'].eq('bm-d')], df)
        self.assertEqual(ficha['repositorios'], [
            'Base monetaria · datos.gob.ar · IPC. Base diciembre 2016. · Diaria · 2017-01 a 2026-10 · 4.1.1 IPC NG · ID 143.3_NO_PR_2004_A_21',
            'Base monetaria · datos.gob.ar · IPC. Base diciembre 2016. · Diaria · 2017-01 a 2026-10 · 4.1.1 IPC NG · ID 148.3_OTRA'])


class RevisionVisualTests(unittest.TestCase):
    def setUp(self):
        self.nuevo = indice_prueba.cargar(indice_prueba.indice_nuevo())

    def test_las_exclusiones_no_se_publican(self):
        df = indice_prueba.indice_nuevo()
        df.loc[df['ID'].eq('emae-m'), 'Estado'] = 'EXCLUIDA'
        df = indice_prueba.cargar(df).rename(columns={'Pestaña BD': 'Pestaña'})
        libro = type('Libro', (), {'sheet_names': ['IPC', 'EMAE', 'BCRA', 'DGA']})()
        publicadas = utils._only_chartable_series(df, libro)
        self.assertEqual(sorted(publicadas['ID']), ['143.3_NO_PR_2004_A_21', 'bm-d', 'ipc-m'])

    def test_busqueda_por_palabras_sin_tildes(self):
        self.assertEqual(utils.search_terms('  EMAE  "Base Monetaria"  Córdoba'), ['emae', 'base monetaria', 'cordoba'])
        self.assertEqual(filtrar(self.nuevo, texto='EMAE desestacionalizada')['ID'].tolist(), ['emae-m'])
        self.assertEqual(filtrar(self.nuevo, texto='desestacionalizada EMAE')['ID'].tolist(), ['emae-m'])
        self.assertEqual(filtrar(self.nuevo, texto='"desestacionalizada emae"')['ID'].tolist(), [])
        self.assertEqual(sorted(filtrar(self.nuevo, texto='MONEDA nacional base')['ID']),
                         ['143.3_NO_PR_2004_A_21', 'bm-d'])
        df = indice_prueba.indice_nuevo()
        df.loc[df['ID'].eq('ipc-m'), 'Geografía'] = 'Córdoba'
        df = indice_prueba.cargar(df)
        self.assertEqual(filtrar(df, texto='cordoba')['ID'].tolist(), ['ipc-m'])
        self.assertEqual(filtrar(df, texto='CÓRDOBA ipc')['ID'].tolist(), ['ipc-m'])
        # «No aplica» no es una palabra de la serie.
        self.assertEqual(filtrar(self.nuevo, texto='aplica').empty, True)
        self.assertEqual(filtrar(self.nuevo, texto='bm-d')['ID'].tolist(), ['bm-d'])   # también por ID

    def test_hojas_del_arbol_sin_identificadores(self):
        import series_tree
        detalle = series_tree.row_detail(self.nuevo.iloc[0])
        self.assertEqual(detalle, 'Mensual · Índice · INDEC · 2017-01 a 2026-10')
        self.assertNotIn('ID', detalle)

    def test_agrupado_por_tema_en_el_orden_de_la_taxonomia(self):
        from streamlit.testing.v1 import AppTest

        def app():
            import streamlit as st
            import series_tree
            import indice_prueba
            if "selected_ids" not in st.session_state:
                st.session_state["selected_ids"] = set()
            series_tree.show(indice_prueba.cargar(indice_prueba.indice_nuevo()), ("orden",), "tema")

        prueba = AppTest.from_function(app, default_timeout=30).run()
        self.assertFalse(prueba.exception)
        raices = [b.label.split('  ')[1] for b in prueba.button]
        self.assertEqual(raices, ['Actividad y producto', 'Precios', 'Dinero y bancos'])


if __name__ == '__main__':
    unittest.main()


class TemasDelScraperTests(unittest.TestCase):
    """Los temas de la web son los del árbol de SeriesScraper (tools/taxonomia/arbol.py), en orden."""

    def test_temas_iguales_a_los_del_arbol(self):
        import re
        from pathlib import Path
        import os
        raiz = Path(os.environ.get("SERIESSCRAPER_DIR") or Path(__file__).resolve().parents[2] / "SeriesScraper")
        arbol = raiz / "tools" / "taxonomia" / "arbol.py"
        if not arbol.is_file():
            self.skipTest("sin SeriesScraper al lado (SERIESSCRAPER_DIR)")
        bloque = re.search(r"^TEMAS = \((.*?)^\)", arbol.read_text(encoding="utf-8"), re.M | re.S)
        if bloque is None:
            self.skipTest("el SeriesScraper de al lado todavía no tiene el árbol de doce temas")
        import utils
        self.assertEqual(tuple(re.findall(r'"([^"]+)"', bloque.group(1))), tuple(utils.TOPIC_ORDER))
