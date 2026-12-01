"""Flujo de la página de inflaciones crónicas con la base publicada (bds/).

Carga la base real, por lo que tarda alrededor de un minuto. Se saltea si la base todavía no trae las
hojas del indicador (las suma el teniente al integrar la rama de SeriesScraper).
"""
import os
import unittest

from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

import view_inflacion_cronica as ic

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BD = os.path.join(RAIZ, "bds", "BD.xlsx")


def _hay_hojas():
    if not os.path.exists(BD):
        return False
    libro = load_workbook(BD, read_only=True)
    try:
        return {ic.HOJA_PROGRAMAS, ic.HOJA_BROTES} <= set(libro.sheetnames)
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


@unittest.skipUnless(_hay_hojas(), "la base publicada no trae las hojas de inflación crónica")
class FlujoInflacionCronicaTests(unittest.TestCase):
    def test_pagina_filtros_y_vuelta_al_mosaico(self):
        prueba = app(vista="iiep", grupo="inflacion-cronica")
        self.assertFalse(prueba.exception)
        contenido = textos(prueba)
        for texto in ("En cifras", "Qué encontraron", "Los programas, país por país", "Los 46 programas",
                      "La inflación alta en el mundo", "Cómo citar:", "Plan Austral"):
            self.assertIn(texto, contenido)
        self.assertEqual(len(prueba.get("plotly_chart")), 2)

        pais = next(s for s in prueba.selectbox if s.key == "ic_pais")
        pais.set_value("Argentina").run()
        self.assertFalse(prueba.exception)
        self.assertIn("Argentina · 12 programas", textos(prueba))

        next(b for b in prueba.button_group if b.key == "ic_periodo").set_value("1980–1995").run()
        next(b for b in prueba.button_group if b.key == "ic_resultado").set_value("Duradera").run()
        self.assertFalse(prueba.exception)
        self.assertIn("Convertibilidad", textos(prueba))
        self.assertNotIn("Plan Austral", textos(prueba).split("Los 46 programas")[1])

        next(b for b in prueba.button if b.key == "iiep_volver").click().run()
        self.assertNotIn("grupo", prueba.query_params)
        self.assertIn(ic.META, textos(prueba))
        abrir = next(b for b in prueba.button if b.key == "iiep_abrir_inflacion-cronica")
        self.assertFalse(abrir.disabled)


if __name__ == "__main__":
    unittest.main()
