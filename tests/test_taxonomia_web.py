"""La web con el índice de la taxonomía nueva y con uno viejo."""
import unittest

import pandas as pd

import indice_prueba
import utils
from series_tree import next_groups, series_path
from view_mapa_datos import hierarchy_nodes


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


if __name__ == '__main__':
    unittest.main()
