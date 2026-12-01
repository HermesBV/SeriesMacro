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
        (35, "Nicaragua", "NIC", "1988-02", None, "Fracaso", "Otra"),
        (36, "Nicaragua", "NIC", "1988-06", None, "Fracaso", "Cambiaria"),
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
        "Fuente: Argentina": [None, "Ha, Kose y Ohnsorge (Banco Mundial)", "Ha, Kose y Ohnsorge (Banco Mundial)",
                              "Ha, Kose y Ohnsorge (Banco Mundial)", "Ha, Kose y Ohnsorge (Banco Mundial)"],
        "Fuente: Chile": ["WDI (Banco Mundial)"] + ["Ha, Kose y Ohnsorge (Banco Mundial)"] * 4,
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
        self.assertEqual(self.inflacion[("ARG", 1985)], (672.2, "Ha, Kose y Ohnsorge (Banco Mundial)"))
        self.assertEqual(self.inflacion[("CHL", 1965)][1], "WDI (Banco Mundial)")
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
        self.assertIn("Inflación de 1984 (promedio anual): 626,7 %", texto)
        nicaragua = ic.tooltip_programa(self.programas.iloc[4], self.inflacion)
        self.assertIn("13.109,5 %<br>", nicaragua)
        self.assertIn("valores del FMI", nicaragua)
        self.assertIn("◉ Estabilización transitoria", texto)
        self.assertIn("Programa sin nombre", ic.tooltip_programa(self.programas.iloc[4], self.inflacion))
        self.assertEqual(ic.texto_ancla(self.programas.iloc[4]), "Otra")
        self.assertEqual(ic.texto_ancla(self.programas.iloc[0]), "Tipo de cambio")
        self.assertIn("Ancla: otra", nicaragua)
        self.assertIn("que se vuelve crónico", ic.tooltip_brote(self.brotes.iloc[0]))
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
        html = ic.tabla_html(filtrados, self.inflacion, marcado=36)
        self.assertIn("13.109,5 %</td>", html)
        self.assertIn("No es la medida del paper", html)
        self.assertIn(ic.COLUMNA_ANTERIOR, html)
        self.assertIn("La CEPAL ubica el pico", html)
        self.assertEqual(html.count("<tr class='ic-marcada'>"), 1)
        self.assertIn("sin nombre", html)
        self.assertIn("02/1988", html)
        self.assertEqual(len(ic.filtrar(self.programas, ic.TODOS, "Duradera")), 2)
        self.assertIn("No hay programas", ic.tabla_html(ic.filtrar(self.programas, "Chile", "Fracaso"), {}))

    def test_grilla(self):
        html = ic.grilla_html(self.brotes, {"Argentina"})
        self.assertIn("<b>Argentina</b>", html)
        self.assertIn("<th>2020–22</th>", html)
        self.assertIn("<th>1960–69</th>", html)
        self.assertIn("data-t='Togo: 02/1994 (sin clasificar)'", html)
        self.assertEqual(html.count("ic-g sc"), 2)

    def test_excel_con_las_hojas_y_columnas_de_la_v2(self):
        paises = dict(zip(self.programas["pais"], self.programas["iso3"]))
        libro = pd.read_excel(io.BytesIO(ic.excel(self.programas, self.brotes, self.inflacion, paises, "2026-12-01")),
                              sheet_name=None, dtype={"Mes": str})
        self.assertEqual(list(libro), ["Programas", "Brotes", "Inflación anual", "Definiciones"])
        self.assertEqual(list(libro["Programas"].columns), ["N.º", "País", "ISO3", "Mes", "Programa", "Resultado", "Ancla",
                                                            f"{ic.COLUMNA_ANTERIOR} (%)"])
        programas = libro["Programas"].set_index("N.º")
        self.assertEqual(programas.loc[1, "Mes"], "1985-06")
        self.assertEqual(programas.loc[1, f"{ic.COLUMNA_ANTERIOR} (%)"], 626.7)
        self.assertEqual(programas.loc[35, "Ancla"], "Otra")
        self.assertEqual(list(libro["Brotes"].columns), ["País", "ISO3", "País en la planilla", "Región", "Mes", "Clasificación"])
        self.assertEqual(libro["Brotes"]["Clasificación"].tolist().count("Sin clasificar"), 2)
        inflacion = libro["Inflación anual"]
        self.assertEqual(list(inflacion.columns), ["País", "ISO3", "Año", "Inflación anual (%)", "Fuente", "Nota"])
        self.assertEqual(inflacion[(inflacion["ISO3"] == "CHL") & (inflacion["Año"] == 1965)]["Fuente"].iloc[0],
                         "WDI (Banco Mundial)")
        self.assertEqual(inflacion[(inflacion["ISO3"] == "NIC") & (inflacion["Año"] == 1987)]["Nota"].iloc[0],
                         ic.NOTA_NICARAGUA)
        definiciones = libro["Definiciones"].set_index("Concepto")["Definición"]
        self.assertIn("Oxford Development Studies", definiciones["Cómo citar"])
        self.assertIn("Anales de la LIX Reunión Anual", definiciones["Planilla de brotes"])
        self.assertIn("con el criterio de Waldman (2024).", definiciones["Brote de inflación alta"])
        self.assertEqual(definiciones["Armado"], "2026-12-01")
        self.assertNotIn("excluye", " ".join(libro["Definiciones"]["Definición"].dropna()))

    def test_csv_como_la_v2(self):
        programas = ic.csv_programas(self.programas, self.inflacion).decode("utf-8")
        self.assertTrue(programas.startswith("﻿n,pais,iso3,mes,programa,resultado,ancla,"
                                             "inflacion_anio_anterior_promedio\n"))
        self.assertIn("1,Argentina,ARG,1985-06,Plan Austral,transitoria,cambiaria,626.7\n", programas)
        self.assertIn("35,Nicaragua,NIC,1988-02,,fracaso,otra,13109.5\n", programas)
        brotes = ic.csv_brotes(self.brotes).decode("utf-8")
        self.assertTrue(brotes.startswith("﻿mes,pais,iso3,pais_planilla,region,cronica\n"))
        self.assertIn("1994-02,Togo,TGO,Togo,x,\n", brotes)

    def test_nada_de_lo_publico_lleva_marcas_internas(self):
        """Página, tooltips, notas, descargas y definiciones: sin anotaciones de trabajo."""
        paises = dict(zip(self.programas["pais"], self.programas["iso3"]))
        orden = ic.orden_paises(self.programas, "Estabilización duradera")
        figura = ic.figura_linea(self.programas, self.brotes, self.inflacion, orden, "1960–2025")
        textos = [ic.tabla_html(self.programas, self.inflacion), ic.grilla_html(self.brotes, set(paises)),
                  ic.DESCRIPCION, ic.RESUMEN, ic.META, ic.NOTA_TABLA, ic.ORIGEN_BROTES, ic.CITA_WALDMAN,
                  " ".join(a + b for a, b in ic.HALLAZGOS), " ".join(a + b for a, b in ic.DEFINICIONES),
                  ic.FUENTES_PROGRAMAS, ic.FUENTE_BROTES_EXCEL,
                  ic.csv_programas(self.programas, self.inflacion).decode("utf-8"), ic.csv_brotes(self.brotes).decode("utf-8")]
        textos += [str(t.customdata) + str(t.text) for t in figura.data]
        textos += [ic.tooltip_programa(p, self.inflacion) for _, p in self.programas.iterrows()]
        textos += [ic.tooltip_brote(b) for _, b in self.brotes.iterrows()]
        libro = pd.read_excel(io.BytesIO(ic.excel(self.programas, self.brotes, self.inflacion, paises)), sheet_name=None)
        textos += [" ".join(map(str, hoja.columns)) + hoja.astype(str).to_string() for hoja in libro.values()]
        texto = " ".join(textos)
        for marca in ("inferid", "parece", "†", "provisori", "confirmar", "332", "no documentada", "corrida"):
            self.assertNotIn(marca, texto, marca)

    def test_textos_comunes_con_la_v2(self):
        grupo = view_iiep.GRUPOS_POR_CLAVE["inflacion-cronica"]
        self.assertEqual(grupo.titulo, "Inflaciones Crónicas y Programas de Estabilización")
        self.assertEqual(grupo.color, "#8a5a2b")
        self.assertEqual(grupo.meta, "46 programas en 13 países · 286 brotes de inflación alta en 105 países")
        self.assertEqual(ic.HALLAZGOS[1][0], "El tipo de cambio hace de ancla.")
        self.assertEqual(ic.PERIODO_PAPER, "1970–2020")

    def test_lupa_sin_marcas_de_afuera_y_sin_dato_rayado(self):
        orden = ic.orden_paises(self.programas, "Estabilización duradera")
        lupa = ic.figura_linea(self.programas, self.brotes, self.inflacion, orden, "1980–1995")
        puntos = [x for t in lupa.data if t.type == "scatter" and t.mode and "markers" in t.mode for x in (t.x or ())]
        self.assertTrue(all(1979.9 <= x < 1996 for x in puntos if x is not None))
        self.assertNotIn(1978 + 1 / 12, puntos)   # la Tablita de Chile queda afuera
        rayado = [t for t in lupa.data if t.type == "scatter" and t.fill == "toself"]
        self.assertEqual(len(rayado), 1)
        self.assertEqual(lupa.layout.xaxis.range[1] < 1996, True)


class GrupoTests(unittest.TestCase):
    def test_el_grupo_va_antes_del_itcrb_y_tiene_pagina_propia(self):
        claves = [g.clave for g in view_iiep.GRUPOS]
        self.assertLess(claves.index("inflacion-cronica"), claves.index("itcrb"))
        self.assertEqual(claves[-1], "itcrb")
        grupo = view_iiep.GRUPOS_POR_CLAVE["inflacion-cronica"]
        self.assertEqual(grupo.pagina, "inflacion-cronica")
        self.assertIn("286 brotes", grupo.meta)
        self.assertNotEqual(grupo.color, view_iiep.GRUPOS_POR_CLAVE["restriccion"].color)
        self.assertIn("10.1080/13600818.2025.2544259", grupo.cita)
        self.assertEqual(grupo.codigos_fuente, (ic.CODIGO,))

    def test_los_demas_grupos_no_usan_meta(self):
        for grupo in view_iiep.GRUPOS:
            if grupo.clave != "inflacion-cronica":
                self.assertEqual(grupo.meta, "")


if __name__ == "__main__":
    unittest.main()
