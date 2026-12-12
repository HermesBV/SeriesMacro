"""Flujos de navegación de la app completa con la base publicada (bds/).

Cargan la base real, por lo que tardan alrededor de un minuto.
"""
import os
import unittest

from streamlit.testing.v1 import AppTest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def app(**parametros):
    os.chdir(RAIZ)
    prueba = AppTest.from_file(os.path.join(RAIZ, "main.py"), default_timeout=600)
    for clave, valor in parametros.items():
        prueba.query_params[clave] = valor
    return prueba.run()


def boton(prueba, clave):
    return next(b for b in prueba.button if b.key == clave)


@unittest.skipUnless(os.path.exists(os.path.join(RAIZ, "bds", "BD.xlsx")), "falta la base publicada")
class FlujosIndicadoresIIEPTests(unittest.TestCase):
    def test_enlace_directo_abre_el_grupo_con_las_destacadas(self):
        prueba = app(vista="iiep", grupo="reservas")
        self.assertFalse(prueba.exception)
        self.assertEqual(prueba.button_group[0].value, ["Brutas", "Netas", "Líquidas"])

    def test_mosaico_con_una_tarjeta_por_grupo_y_su_autoria(self):
        prueba = app(vista="iiep")
        self.assertFalse(prueba.exception)
        abrir = [b.key for b in prueba.button if (b.key or "").startswith("iiep_abrir_")]
        self.assertEqual(len(abrir), 8)
        html = "".join(m.value for m in prueba.markdown)
        self.assertIn("<div class='iiep-tarjeta-autores'>Hermes Fernández</div>", html)
        self.assertIn("Índice de Restricción a la Compra de Dólares", html)

    def test_volver_y_salir_de_la_vista_dejan_el_mosaico(self):
        prueba = app(vista="iiep", grupo="reservas")
        boton(prueba, "iiep_volver").click().run()
        self.assertNotIn("grupo", prueba.query_params)
        self.assertTrue(any(b.key == "iiep_abrir_reservas" for b in prueba.button))

        boton(prueba, "iiep_abrir_reservas").click().run()
        self.assertIn(prueba.query_params["grupo"], ("reservas", ["reservas"]))   # texto desde Streamlit 1.5x
        boton(prueba, "nav_macro").click().run()
        self.assertNotIn("grupo", prueba.query_params)
        boton(prueba, "nav_iiep").click().run()
        self.assertTrue(any(b.key == "iiep_abrir_reservas" for b in prueba.button))
        self.assertFalse(prueba.exception)

    def test_incertidumbre_con_sus_contribuciones(self):
        prueba = app(vista="iiep", grupo="incertidumbre")
        self.assertFalse(prueba.exception)
        self.assertEqual(prueba.button_group[0].value, ["Índice de incertidumbre"])
        self.assertEqual(prueba.button_group[0].options, ["Índice de incertidumbre", "Versión reducida (10 variables)",
                                                          "Versión Google Trends (12 búsquedas)"])
        textos = " ".join(m.value for m in prueba.markdown)
        self.assertIn("Contribución de cada variable", textos)
        self.assertIn("Cómo citar:", textos)
        self.assertEqual(len(prueba.get("plotly_chart")), 2)

    def test_restriccion_con_su_tabla_de_eventos(self):
        prueba = app(vista="iiep", grupo="restriccion")
        self.assertFalse(prueba.exception)
        self.assertEqual(prueba.button_group[0].value, ["Índice de restricción (R)"])
        eventos = prueba.dataframe[0].value
        self.assertIn("Comunicación A 8226", eventos["Norma"].tolist())
        self.assertFalse((eventos["Cambio"] == "").any())   # las filas sólo impositivas también dicen qué cambió
        self.assertEqual(eventos["Vigencia"].iloc[0], "01/01/2006")
        textos = " ".join(m.value for m in prueba.markdown)
        self.assertNotIn("rovisori", textos)
        self.assertNotIn("Toledo", textos)

    def test_seleccion_vacia_y_seleccion_conservada(self):
        prueba = app(vista="iiep", grupo="reservas")
        prueba.button_group[0].set_value([]).run()
        self.assertFalse(prueba.exception)
        self.assertTrue(any("al menos una serie" in info.value for info in prueba.info))
        prueba.button_group[0].set_value(["Custodia"]).run()
        boton(prueba, "nav_map").click().run()
        boton(prueba, "nav_iiep").click().run()
        boton(prueba, "iiep_abrir_reservas").click().run()
        self.assertEqual(prueba.button_group[0].value, ["Custodia"])
        self.assertFalse(prueba.warning)

    def test_actividad_provincial_abre_con_las_destacadas_y_cambia_de_modo(self):
        prueba = app(vista="iiep", grupo="provincial")
        self.assertFalse(prueba.exception)
        if any("todavía no están" in info.value for info in prueba.info):
            self.skipTest("la base publicada todavía no trae la actividad provincial")
        selector = next(m for m in prueba.multiselect if m.key == "iiep_series_provincial")
        self.assertEqual(selector.value, ["Nacional (agregado)", "CABA", "Partidos del GBA", "Córdoba", "Santa Fe",
                                          "Neuquén"])
        self.assertIn("Provincia de Buenos Aires (total)", selector.options)
        self.assertNotIn("Jurisdicciones por encima de junio 2022", selector.options)
        textos = " ".join(m.value for m in prueba.markdown)
        self.assertIn("Jurisdicciones con actividad por encima de junio 2022", textos)
        next(t for t in prueba.toggle if t.key == "iiep_base_provincial").set_value(False).run()
        next(r for r in prueba.radio if r.key == "iiep_ranking_provincial").set_value("Interanual").run()
        selector = next(m for m in prueba.multiselect if m.key == "iiep_series_provincial")
        selector.set_value([]).run()
        self.assertFalse(prueba.exception)
        self.assertTrue(any("al menos una jurisdicción" in info.value for info in prueba.info))

    def test_heymann_es_una_tarjeta_y_el_enlace_viejo_lleva_ahi(self):
        prueba = app(vista="other")
        self.assertFalse(prueba.exception)
        self.assertEqual(prueba.query_params.get("vista"), "iiep")
        self.assertEqual(prueba.query_params.get("grupo"), "heymann")
        textos = " ".join(m.value for m in prueba.markdown)
        self.assertIn("Daniel Heymann", textos)
        self.assertFalse(any(b.key == "nav_other" for b in prueba.button))

    def test_parametros_invalidos_no_rompen_ni_quedan_en_la_url(self):
        prueba = app(vista="iiep", grupo="zzz")
        self.assertFalse(prueba.exception)
        self.assertNotIn("grupo", prueba.query_params)
        prueba = app(vista="foo", grupo="reservas")
        self.assertFalse(prueba.exception)
        self.assertNotIn("vista", prueba.query_params)
        self.assertNotIn("grupo", prueba.query_params)


@unittest.skipUnless(os.path.exists(os.path.join(RAIZ, "bds", "BD.xlsx")), "falta la base publicada")
class BuscadorMacroTests(unittest.TestCase):
    def test_busqueda_con_parentesis_es_literal(self):
        # «PIB (» era una expresión regular inválida y tumbaba la vista.
        prueba = app()
        next(t for t in prueba.text_input if t.key == "s_text").set_value("PIB (").run()
        self.assertFalse(prueba.exception)
        self.assertTrue(any(b.label == "Limpiar filtros" for b in prueba.button))

    def test_indice_publicado_con_los_temas_nuevos(self):
        prueba = app()
        temas = next(s for s in prueba.selectbox if s.key == "s_tema").options
        self.assertIn("Actividad y producto", temas)
        self.assertNotIn("Actividad", temas)
        next(r for r in prueba.radio if r.key == "series_view_mode").set_value("Agrupado por tema").run()
        self.assertFalse(prueba.exception)
        self.assertTrue(any("Dinero y bancos" in b.label for b in prueba.button))

    def test_base_completa_con_y_sin_series_elegidas(self):
        prueba = app()
        self.assertEqual([b.label for b in prueba.download_button], ["Descargar Base (Completa)"])
        prueba.session_state["selected_ids"] = {"iiep::itcrb-eeuu-empalmado-importacion-m"}
        prueba.run()
        self.assertFalse(prueba.exception)
        self.assertEqual([b.label for b in prueba.download_button],
                         ["Descargar Datos (Filtrados)", "Descargar Base (Completa)"])


if __name__ == "__main__":
    unittest.main()
