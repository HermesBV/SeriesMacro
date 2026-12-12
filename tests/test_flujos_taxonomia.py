"""Flujos de la app completa con un índice de la taxonomía nueva.

Toma una muestra del índice publicado (`bds/`), le agrega las columnas nuevas
(tests/indice_prueba.py) y la usa en lugar del índice publicado.
"""
import os
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

import indice_prueba
import utils

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLICADO = os.path.join(RAIZ, "bds", "IndiceSeries.xlsx")


@unittest.skipUnless(os.path.exists(os.path.join(RAIZ, "bds", "BD.xlsx")), "falta la base publicada")
class FlujosTaxonomiaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.carpeta = tempfile.TemporaryDirectory()
        cls.indice = os.path.join(cls.carpeta.name, "IndiceSeries.xlsx")
        cls.muestra = indice_prueba.indice_publicado_con_taxonomia(PUBLICADO, cls.indice)
        cls.original = utils.INDEX_PATH
        utils.INDEX_PATH = cls.indice

    @classmethod
    def tearDownClass(cls):
        utils.INDEX_PATH = cls.original
        cls.carpeta.cleanup()

    def app(self, **parametros):
        os.chdir(RAIZ)
        prueba = AppTest.from_file(os.path.join(RAIZ, "main.py"), default_timeout=600)
        for clave, valor in parametros.items():
            prueba.query_params[clave] = valor
        prueba.run()
        self.assertFalse(prueba.exception)
        return prueba

    def selector(self, prueba, clave):
        return next(s for s in prueba.selectbox if s.key == clave)

    def test_temas_nuevos_y_subtema_en_cascada(self):
        prueba = self.app()
        temas = self.selector(prueba, "s_tema").options
        self.assertIn("Dinero y bancos", temas)
        self.assertNotIn("Moneda y sistema financiero", temas)
        self.selector(prueba, "s_tema").set_value("Dinero y bancos").run()
        self.assertEqual(self.selector(prueba, "s_subtema").options, ["Todos", "Agregados monetarios"])
        self.selector(prueba, "s_subtema").set_value("Agregados monetarios").run()
        self.assertFalse(prueba.exception)
        self.selector(prueba, "s_tema").set_value("Precios").run()
        self.assertEqual(self.selector(prueba, "s_subtema").value, "Todos")

    def test_agrupado_por_tema_y_por_institucion(self):
        prueba = self.app()
        next(r for r in prueba.radio if r.key == "series_view_mode").set_value("Agrupado por tema").run()
        self.assertFalse(prueba.exception)
        ramas = [b.label for b in prueba.button if (b.key or "").startswith("tree_")]
        self.assertTrue(any("Actividad y producto" in r for r in ramas))
        rama = next(b for b in prueba.button if "Dinero y bancos" in b.label)
        rama.click().run()
        self.assertTrue(any("Agregados monetarios" in b.label for b in prueba.button))
        next(r for r in prueba.radio if r.key == "series_view_mode").set_value("Agrupado por institución").run()
        ramas = [b.label for b in prueba.button if (b.key or "").startswith("tree_")]
        self.assertTrue(any("INDEC" in r for r in ramas))
        self.assertFalse(any("Actividad y producto" in r for r in ramas))


if __name__ == "__main__":
    unittest.main()
