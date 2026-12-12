"""Flujos de la app completa con un índice de la taxonomía nueva.

Toma una muestra del índice publicado (`bds/`), le agrega las columnas nuevas
(tests/indice_prueba.py) y la usa en lugar del índice publicado.
"""
import os
import re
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

    def test_filtros_nuevos_y_casillas(self):
        prueba = self.app()
        claves = {s.key for s in prueba.selectbox}
        for clave in ("s_car_transformación", "s_car_ajuste", "s_car_base_de_precios", "s_car_moneda", "s_car_geografía"):
            self.assertIn(clave, claves)
        duplicados = next(c for c in prueba.checkbox if c.key == "s_ocultar_duplicados")
        self.assertTrue(duplicados.value)
        # Activada de entrada: las copias no preferidas no se cuentan.
        cantidad = next(c.value for c in prueba.caption if "Cantidad de series" in c.value)
        mostradas, total = (int(n.replace(".", "")) for n in re.findall(r"[\d.]+", cantidad))
        self.assertGreater(total, mostradas)
        self.selector(prueba, "s_car_moneda").set_value("Dólares").run()
        next(c for c in prueba.checkbox if c.key == "s_al_dia").set_value(True).run()
        self.assertFalse(prueba.exception)
        next(c for c in prueba.checkbox if c.key == "s_ocultar_duplicados").set_value(False).run()
        self.assertFalse(prueba.exception)
        next(b for b in prueba.button if b.label == "Limpiar filtros").click().run()
        self.assertTrue(next(c for c in prueba.checkbox if c.key == "s_ocultar_duplicados").value)
        self.assertEqual(self.selector(prueba, "s_car_moneda").value, "Todas")

    def test_rotulos_como_la_v2_y_sin_valoracion(self):
        prueba = self.app()
        rotulos = [s.label for s in prueba.selectbox]
        for rotulo in ("Indicador", "Cobertura", "Apertura", "Detalle", "Transformación", "Base de precios"):
            self.assertIn(rotulo, rotulos)
        for viejo in ("Valoración", "Área", "Subárea 1"):
            self.assertNotIn(viejo, rotulos)
        self.assertIn("Más filtros", [e.label for e in prueba.expander])
        self.selector(prueba, "s_car_ajuste").set_value("Desestacionalizada").run()
        self.assertIn("Más filtros", [e.label for e in prueba.expander])
        self.assertEqual(self.selector(prueba, "s_car_ajuste").value, "Desestacionalizada")

    def test_celular_filtros_de_a_dos_y_ficha_en_una_columna(self):
        import view_macro
        prueba = self.app()
        estilos = " ".join(str(h.proto.body) for h in prueba.get("html"))
        self.assertIn(".st-key-filtros_buscador", estilos)
        self.assertIn("@media (max-width: 640px)", view_macro.FILTROS_CELULAR_CSS)
        self.assertIn("calc(50% - 0.25rem)", view_macro.FILTROS_CELULAR_CSS)
        claves = {s.key for s in prueba.selectbox}
        self.assertTrue({"s_tema", "s_freq", "s_institucion", "s_hierarchy_0"} <= claves)
        prueba.session_state["selected_ids"] = {"iiep::itcrb-eeuu-empalmado-importacion-m"}
        prueba.run()
        ficha = " ".join(str(h.proto.body) for h in prueba.get("html") if "ficha-serie" in str(h.proto.body))
        self.assertIn("grid-template-columns: minmax(0, 1fr)", ficha)

    def test_ficha_de_las_series_elegidas(self):
        prueba = self.app()
        prueba.session_state["selected_ids"] = {"iiep::itcrb-eeuu-empalmado-importacion-m"}
        prueba.run()
        self.assertFalse(prueba.exception)
        self.assertEqual([e.label for e in prueba.expander], ["Características de las series elegidas", "Más filtros"])
        texto = " ".join(str(h.proto.body) for h in prueba.get("html"))
        self.assertIn("Organismo productor", texto)
        self.assertNotIn("rovisori", texto)
        self.assertNotIn("Monteforte", texto)

    def test_mapa_por_tema_sin_temas_vacios(self):
        prueba = self.app(vista="map")
        texto = " ".join(str(h.proto.body) for h in prueba.get("html"))
        self.assertIn("Dinero y bancos", texto)
        self.assertNotIn("Indicadores empresariales", texto)
        cantidad = next(c.value for c in prueba.caption if "series disponibles" in c.value)
        visibles = utils.load_metadata()
        esperadas = int((~visibles[utils.COPY_COLUMN]).sum())
        self.assertLess(esperadas, len(visibles))
        self.assertEqual(cantidad, f"{esperadas:,} series disponibles".replace(",", "."))
        self.assertIn("Agregados monetarios", texto)


if __name__ == "__main__":
    unittest.main()
