"""Inflaciones crónicas y programas de estabilización: datos de la página, figura, tabla y descarga.

Con hojas chicas inventadas con la forma de las de la base (SeriesScraper:
semilla_IIEP_inflacion_cronica.py y scraper_BM_inflacion_anual.py).
"""
import io
import unittest

import pandas as pd

import view_iiep
import view_inflacion_cronica as ic


def hoja_programas():
    filas = [
        (1, "Argentina", "ARG", "1985-06", "Plan Austral", "Transitoria", "Cambiaria"),
        (2, "Argentina", "ARG", "1991-04", "Convertibilidad", "Duradera", "Cambiaria"),
        (3, "Chile", "CHL", "1978-02", "Tablita", "Duradera", "Cambiaria"),
        (4, "Guatemala", "GTM", "1986-06", "", "Transitoria", "Cambiaria"),
        (5, "Nicaragua", "NIC", "1988-02", None, "Fracaso", "Otra"),
        (6, "Nicaragua", "NIC", "1988-06", None, "Fracaso", "Cambiaria"),
    ]
    datos = pd.DataFrame(filas, columns=["N.º", "País", "ISO3", "Mes", "Programa", "Resultado", "Ancla"])
    datos.insert(0, "fecha", pd.to_datetime(datos["Mes"] + "-01"))
    return datos


def hoja_brotes():
    filas = [("1962-04", "Argentina", "ARG", "Crónico"), ("2002-05", "Argentina", "ARG", "No crónico"),
             ("1994-02", "Togo", "TGO", "Sin clasificar"), ("2022-06", "Pakistán", "PAK", "Sin clasificar"),
             ("1974-04", "Burkina Faso", "BFA", "Crónico")]
    datos = pd.DataFrame(filas, columns=["Mes", "País", "ISO3", "Clasificación"])
    datos["País en la planilla"] = datos["País"]
    datos["Región"] = "x"
    return datos


def hoja_inflacion():
    return pd.DataFrame({
        "fecha": pd.to_datetime(["1965-01-01", "1984-01-01", "1985-01-01", "1987-01-01", "1990-01-01"]),
        "Argentina": [None, 626.7, 672.2, 131.3, 2314.0], "Chile": [25.0, 19.9, 30.7, 19.9, 26.0],
        "Nicaragua": [None, 141.3, 571.4, 13109.5, 3004.1], "Guatemala": [None, 3.4, 18.7, 12.3, 41.2],
        "Fuente": ["WDI", "HKO", "HKO", "HKO", "HKO"],
    })


class DatosTests(unittest.TestCase):
    def setUp(self):
        self.programas = ic.preparar_programas(hoja_programas())
        self.brotes = ic.preparar_brotes(hoja_brotes())
        self.inflacion = ic.preparar_inflacion(hoja_inflacion(), dict(zip(self.programas["pais"], self.programas["iso3"])))

    def test_preparar(self):
        self.assertEqual(self.programas["resultado"].tolist()[:3], ["transitoria", "duradera", "duradera"])
        self.assertAlmostEqual(self.programas.loc[0, "x"], 1985 + 5 / 12)
        self.assertEqual(self.programas.loc[4, "nombre"], "")
        self.assertTrue(pd.isna(self.brotes.loc[self.brotes["pais"].eq("Togo"), "cronica"]).all())
        self.assertEqual(self.inflacion[("ARG", 1985)], (672.2, "HKO"))
        self.assertNotIn(("ARG", 1965), self.inflacion)   # sin dato: no se rellena

    def test_clases_de_inflacion(self):
        self.assertEqual([ic.clase(v) for v in (19.9, 20, 50, 99.9, 100, 1000, 13109.5)], [0, 1, 2, 2, 3, 4, 4])
        self.assertIsNone(ic.clase(None))
        self.assertIsNone(ic.clase(float("nan")))

    def test_orden_por_duradera_y_sin_duradera_al_final(self):
        self.assertEqual(ic.orden_paises(self.programas, "Estabilización duradera"), ["CHL", "ARG", "GTM", "NIC"])
        self.assertEqual(ic.orden_paises(self.programas, "Cantidad")[:2], ["ARG", "NIC"])
        self.assertEqual(ic.orden_paises(self.programas, "Nombre"), ["ARG", "CHL", "GTM", "NIC"])

    def test_cifras_y_decadas(self):
        c = ic.cifras(self.programas, self.brotes)
        self.assertEqual((c["programas"], c["paises"], c["duradera"], c["fracaso"]), (6, 4, 2, 2))
        self.assertEqual(c["sin_duradera"], ["Guatemala", "Nicaragua"])
        self.assertEqual((c["brotes"], c["cronicos"], c["desde_brotes"], c["hasta_brotes"]), (5, 2, 1962, 2022))
        decadas = ic.por_decada(self.brotes)
        self.assertEqual(decadas.loc[2020, "etiqueta"], "2020–22")
        self.assertEqual(decadas.loc[1990, "sin_clasificar"], 1)
        self.assertEqual(int(decadas["total"].sum()), 5)

    def test_tooltips(self):
        austral = self.programas.iloc[0]
        texto = ic.tooltip_programa(austral, self.inflacion)
        self.assertIn("<b>Plan Austral</b>", texto)
        self.assertIn("junio de 1985", texto)
        self.assertIn("Inflación de 1984: 626,7 %", texto)
        self.assertIn("◉ Estabilización transitoria", texto)
        self.assertIn("Programa sin nombre", ic.tooltip_programa(self.programas.iloc[4], self.inflacion))
        self.assertEqual(ic.texto_ancla(self.programas.iloc[4]), "otra (no cambiaria) · inferida")
        self.assertEqual(ic.texto_ancla(self.programas.iloc[0]), "tipo de cambio")
        self.assertIn("se volvió crónico", ic.tooltip_brote(self.brotes.iloc[0]))
        self.assertIn("sin clasificar", ic.tooltip_brote(self.brotes[self.brotes["pais"].eq("Togo")].iloc[0]))

    def test_figura(self):
        orden = ic.orden_paises(self.programas, "Estabilización duradera")
        fig = ic.figura_linea(self.programas, self.brotes, self.inflacion, orden, "1960–2025")
        mapa = next(t for t in fig.data if t.type == "heatmap")
        self.assertEqual(len(mapa.z), 4)
        self.assertIsNone(mapa.z[1][5])   # Argentina 1965: sin dato
        self.assertEqual(mapa.z[1][25], 3)   # Argentina 1985: 100 a 1.000 %
        duraderas = next(t for t in fig.data if t.name == "Estabilización duradera")
        self.assertEqual(list(duraderas.text), ["Convertibilidad", "Tablita"])
        brotes = [t for t in fig.data if t.type == "scatter" and t.marker.symbol and "triangle" in t.marker.symbol]
        self.assertEqual(sum(len(t.x) for t in brotes), 2)   # sólo los de países con programas
        self.assertEqual(list(fig.layout.xaxis.range), list(ic.PERIODOS["1960–2025"]))
        lupa = ic.figura_linea(self.programas, self.brotes, {}, orden, "1980–1995", pais="Chile")
        self.assertFalse(any(t.type == "heatmap" for t in lupa.data))
        self.assertEqual(len([s for s in lupa.layout.shapes if s.layer == "above"]), 3)   # velo sobre 3 carriles
        self.assertEqual(lupa.layout.xaxis.dtick, 1)

    def test_tabla_filtrada(self):
        filtrados = ic.filtrar(self.programas, "Nicaragua", "Todos")
        html = ic.tabla_html(filtrados, self.inflacion, marcado=6)
        self.assertEqual(html.count("<tr class='ic-marcada'>"), 1)
        self.assertIn("sin nombre", html)
        self.assertIn("02/1988", html)
        self.assertEqual(len(ic.filtrar(self.programas, ic.TODOS, "Duradera")), 2)
        self.assertIn("No hay programas", ic.tabla_html(ic.filtrar(self.programas, "Chile", "Fracaso"), {}))

    def test_grilla(self):
        html = ic.grilla_html(self.brotes, {"Argentina"})
        self.assertIn("<b>Argentina</b>", html)
        self.assertIn("<th>2020–22</th>", html)
        self.assertEqual(html.count("ic-g sc"), 2)

    def test_excel_con_cuatro_hojas_y_meses_como_texto(self):
        paises = dict(zip(self.programas["pais"], self.programas["iso3"]))
        libro = pd.read_excel(io.BytesIO(ic.excel(self.programas, self.brotes, self.inflacion, paises)), sheet_name=None,
                              dtype={"Mes": str})
        self.assertEqual(list(libro), ["Programas", "Brotes", "Inflación anual", "Definiciones"])
        self.assertEqual(libro["Programas"]["Mes"].iloc[0], "1985-06")
        self.assertEqual(libro["Programas"]["Inflación del año previo (%)"].iloc[0], 626.7)
        self.assertEqual(libro["Brotes"]["Clasificación"].tolist().count("Sin clasificar"), 2)
        self.assertEqual(libro["Inflación anual"]["Fuente"].tolist()[0], "WDI")
        self.assertIn("Oxford Development Studies", libro["Definiciones"]["Definición"].iloc[0])


class GrupoTests(unittest.TestCase):
    def test_el_grupo_va_antes_del_itcrb_y_tiene_pagina_propia(self):
        claves = [g.clave for g in view_iiep.GRUPOS]
        self.assertEqual(claves[-2:], ["inflacion-cronica", "itcrb"])
        grupo = view_iiep.GRUPOS_POR_CLAVE["inflacion-cronica"]
        self.assertIs(grupo.vista, ic.mostrar)
        self.assertIn("286 brotes", grupo.meta)
        self.assertIn("10.1080/13600818.2025.2544259", grupo.cita)
        self.assertEqual(grupo.codigos_fuente, (ic.CODIGO,))

    def test_los_demas_grupos_siguen_con_su_flujo(self):
        for grupo in view_iiep.GRUPOS:
            if grupo.clave != "inflacion-cronica":
                self.assertIsNone(grupo.vista)
                self.assertEqual(grupo.meta, "")


if __name__ == "__main__":
    unittest.main()
