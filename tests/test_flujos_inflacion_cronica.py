"""Flujos de las páginas «Inflaciones Crónicas» y «Programas de Estabilización» con la base publicada (bds/).

Cargan la base real, por lo que tardan alrededor de un minuto. Se saltean si la base todavía no trae las
hojas de los indicadores.
"""
import os
import unittest

from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

import view_inflacion_cronica as ic
import view_programas_estabilizacion as pe

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BD = os.path.join(RAIZ, "bds", "BD.xlsx")


def _hay_hojas():
    if not os.path.exists(BD):
        return False
    libro = load_workbook(BD, read_only=True)
    try:
        return {ic.HOJA_BROTES, pe.HOJA_PROGRAMAS} <= set(libro.sheetnames)
    finally:
        libro.close()


def app(**parametros):
    os.chdir(RAIZ)
    prueba = AppTest.from_file(os.path.join(RAIZ, "main.py"), default_timeout=600)
    for clave, valor in parametros.items():
        prueba.query_params[clave] = valor
    return prueba.run()


def textos(prueba):
    return " ".join(m.value for m in prueba.markdown)


@unittest.skipUnless(_hay_hojas(), "la base publicada no trae las hojas de los dos indicadores")
class FlujoInflacionCronicaTests(unittest.TestCase):
    def test_programas_filtros_y_vuelta_al_mosaico(self):
        prueba = app(vista="iiep", grupo="programas-estabilizacion")
        self.assertFalse(prueba.exception)
        contenido = textos(prueba)
        for texto in ("En cifras", "Qué encontraron", "Los programas, país por país", "Los 46 programas",
                      "Cómo citar:", "Plan Austral"):
            self.assertIn(texto, contenido)
        self.assertNotIn("brote", contenido.lower())
        self.assertEqual(len(prueba.get("plotly_chart")), 1)

        next(s for s in prueba.selectbox if s.key == "ic_pais").set_value("Argentina").run()
        self.assertFalse(prueba.exception)
        self.assertIn("Argentina · 12 programas", textos(prueba))
        next(b for b in prueba.button_group if b.key == "ic_periodo").set_value("1980–1995").run()
        next(b for b in prueba.button_group if b.key == "ic_resultado").set_value("Duradera").run()
        self.assertFalse(prueba.exception)
        self.assertIn("Convertibilidad", textos(prueba))
        self.assertNotIn("Plan Austral", textos(prueba).split("Los 46 programas")[1])
        self.assertRegex(textos(prueba), r"Argentina · duradera · \d+ programas?")
        botones = [b.proto.label for b in prueba.get("link_button")]
        self.assertIn("Artículo (Oxford Development Studies) ↗", botones)
        self.assertIn("Versión de trabajo (MPRA) ↗", botones)
        self.assertIn("la lupa 1980–1995 las separa", textos(prueba))

        next(b for b in prueba.button if b.key == "iiep_volver").click().run()
        self.assertNotIn("grupo", prueba.query_params)
        contenido = textos(prueba)
        self.assertIn(pe.META, contenido)
        self.assertIn(ic.META, contenido)
        for clave in ("inflacion-cronica", "programas-estabilizacion"):
            self.assertFalse(next(b for b in prueba.button if b.key == f"iiep_abrir_{clave}").disabled)

    def test_inflaciones_cronicas_con_sus_filtros(self):
        prueba = app(vista="iiep", grupo="inflacion-cronica")
        self.assertFalse(prueba.exception)
        contenido = textos(prueba)
        for texto in ("En cifras", "Qué encontró", "Cuándo empezaron", "País por país", "Los 286 brotes",
                      "Waldman, J. (2026)", "Ver el documento de trabajo (PDF)"):
            self.assertIn(texto, contenido)
        for texto in ("Palazzo", "Waldman (2024)", "AAEP", "programas de estabilización"):
            self.assertNotIn(texto, contenido)
        self.assertEqual(len(prueba.get("plotly_chart")), 1)
        next(s for s in prueba.selectbox if s.key == "ic_brotes_region").set_value("América Latina y el Caribe").run()
        next(b for b in prueba.button_group if b.key == "ic_brotes_clase").set_value("Crónico").run()
        self.assertFalse(prueba.exception)
        self.assertIn("América Latina y el Caribe · Crónicos · 30 brotes", textos(prueba))
        next(s for s in prueba.selectbox if s.key == "ic_brotes_pais").set_value("Argentina").run()
        self.assertFalse(prueba.exception)
        self.assertIn("Argentina · Crónicos · 3 brotes", textos(prueba))


if __name__ == "__main__":
    unittest.main()
