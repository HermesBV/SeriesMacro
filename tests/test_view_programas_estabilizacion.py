"""Programas de Estabilización: datos de la página, figura, tabla y descarga.

Con hojas chicas inventadas con la forma de las de la base (SeriesScraper:
semilla_IIEP_programas_estabilizacion.py y scraper_BM_inflacion_anual.py).
"""
import io
import unittest
from unittest import mock

import pandas as pd

import view_iiep
import view_programas_estabilizacion as ic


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
        self.inflacion = ic.preparar_inflacion(hoja_inflacion(), dict(zip(self.programas["pais"], self.programas["iso3"])))

    def test_preparar(self):
        self.assertEqual(self.programas["resultado"].tolist()[:3], ["transitoria", "duradera", "duradera"])
        self.assertAlmostEqual(self.programas.loc[0, "x"], 1985 + 5 / 12)
        self.assertEqual(self.programas.loc[4, "nombre"], "")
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

    def test_cifras(self):
        c = ic.cifras(self.programas)
        self.assertEqual((c["programas"], c["paises"], c["duradera"], c["fracaso"], c["transitoria"]), (6, 4, 2, 2, 2))
        self.assertEqual(c["sin_duradera"], ["Guatemala", "Nicaragua"])

    def test_tooltips(self):
        austral = self.programas.iloc[0]
        texto = ic.tooltip_programa(austral, self.inflacion)
        self.assertIn("<b>Plan Austral</b>", texto)
        self.assertIn("junio de 1985", texto)
        self.assertIn("Inflación de 1984 (promedio anual): 626,7\u00a0%", texto)
        nicaragua = ic.tooltip_programa(self.programas.iloc[4], self.inflacion)
        self.assertIn("13.109,5\u00a0%<br>", nicaragua)
        self.assertIn("Nicaragua 1986–1994: CEPAL", nicaragua)
        self.assertIn("◉ Estabilización transitoria", texto)
        self.assertIn("Programa sin nombre", ic.tooltip_programa(self.programas.iloc[4], self.inflacion))
        self.assertEqual(ic.texto_ancla(self.programas.iloc[4]), "Otra")
        self.assertEqual(ic.texto_ancla(self.programas.iloc[0]), "Tipo de cambio")
        self.assertIn("Ancla: otra", nicaragua)

    def test_figura(self):
        orden = ic.orden_paises(self.programas, "Estabilización duradera")
        fig = ic.figura_linea(self.programas, self.inflacion, orden, "1960–2025")
        mapa = next(t for t in fig.data if t.type == "heatmap")
        self.assertEqual(len(mapa.z), 4)
        self.assertIsNone(mapa.z[1][5])   # Argentina 1965: sin dato
        self.assertEqual(mapa.z[1][25], 3)   # Argentina 1985: 100 a 1.000 %
        duraderas = next(t for t in fig.data if t.name == "Estabilización duradera")
        self.assertEqual(list(duraderas.text), ["Convertibilidad", "Tablita"])
        triangulos = [t for t in fig.data if t.type == "scatter" and t.marker.symbol and "triangle" in t.marker.symbol]
        self.assertEqual(triangulos, [])   # los brotes son del otro indicador
        self.assertEqual(list(fig.layout.xaxis.range), list(ic.PERIODOS["1960–2025"]))
        lupa = ic.figura_linea(self.programas, {}, orden, "1980–1995", pais="Chile")
        self.assertFalse(any(t.type == "heatmap" for t in lupa.data))
        self.assertEqual(len([s for s in lupa.layout.shapes if s.layer == "above"]), 3)   # velo sobre 3 carriles
        self.assertEqual(lupa.layout.xaxis.dtick, 1)

    def test_tabla_filtrada(self):
        filtrados = ic.filtrar(self.programas, "Nicaragua", "Todos")
        html = ic.tabla_html(filtrados, self.inflacion, marcado=36)
        self.assertIn("13.109,5\u00a0%</td>", html)
        self.assertIn("No es la medida del paper", html)
        self.assertIn(ic.COLUMNA_ANTERIOR, html)
        self.assertIn("Nicaragua 1986–1994: CEPAL (IPC de Managua, promedio anual). 1981–1985 sin dato", html)
        self.assertIn("la asignación del resultado y el ancla a cada mes es de Series Macro", html)
        self.assertIn("<div class='ic-sub'>Ancla: tipo de cambio · Inflación de 1987: 13.109,5\u00a0%</div>", html)
        self.assertEqual(html.count("<tr class='ic-marcada'>"), 1)
        self.assertIn("sin nombre", html)
        self.assertIn("02/1988", html)
        self.assertEqual(len(ic.filtrar(self.programas, ic.TODOS, "Duradera")), 2)
        self.assertIn("No hay programas", ic.tabla_html(ic.filtrar(self.programas, "Chile", "Fracaso"), {}))

    def test_excel_con_las_hojas_y_columnas_de_la_v2(self):
        paises = dict(zip(self.programas["pais"], self.programas["iso3"]))
        libro = pd.read_excel(io.BytesIO(ic.excel(self.programas, self.inflacion, paises, "2026-12-01")),
                              sheet_name=None, dtype={"Mes": str})
        self.assertEqual(list(libro), ["Programas", "Inflación anual", "Definiciones"])
        self.assertEqual(list(libro["Programas"].columns), ["N.º", "País", "ISO3", "Mes", "Programa", "Resultado", "Ancla",
                                                            f"{ic.COLUMNA_ANTERIOR} (%)"])
        programas = libro["Programas"].set_index("N.º")
        self.assertEqual(programas.loc[1, "Mes"], "1985-06")
        self.assertEqual(programas.loc[1, f"{ic.COLUMNA_ANTERIOR} (%)"], 626.7)
        self.assertEqual(programas.loc[35, "Ancla"], "Otra")
        inflacion = libro["Inflación anual"]
        self.assertEqual(list(inflacion.columns), ["País", "ISO3", "Año", "Inflación anual (%)", "Fuente", "Nota"])
        self.assertEqual(inflacion[(inflacion["ISO3"] == "CHL") & (inflacion["Año"] == 1965)]["Fuente"].iloc[0],
                         "WDI (Banco Mundial)")
        self.assertEqual(inflacion[(inflacion["ISO3"] == "NIC") & (inflacion["Año"] == 1987)]["Nota"].iloc[0],
                         ic.NOTA_NICARAGUA)
        definiciones = libro["Definiciones"].set_index("Concepto")["Definición"]
        self.assertIn("Oxford Development Studies", definiciones["Cómo citar"])
        self.assertNotIn("Brote de inflación alta", definiciones.index)
        self.assertEqual(definiciones["Armado"], "2026-12-01")
        self.assertNotIn("excluye", " ".join(libro["Definiciones"]["Definición"].dropna()))

    def test_csv_como_la_v2(self):
        programas = ic.csv_programas(self.programas, self.inflacion).decode("utf-8")
        self.assertTrue(programas.startswith("﻿n,pais,iso3,mes,programa,resultado,ancla,"
                                             "inflacion_anio_anterior_promedio\n"))
        self.assertIn("1,Argentina,ARG,1985-06,Plan Austral,transitoria,cambiaria,626.7\n", programas)
        self.assertIn("35,Nicaragua,NIC,1988-02,,fracaso,otra,13109.5\n", programas)

    def test_nada_de_lo_publico_lleva_marcas_internas(self):
        """Página, tooltips, notas, descargas y definiciones: sin anotaciones de trabajo."""
        paises = dict(zip(self.programas["pais"], self.programas["iso3"]))
        orden = ic.orden_paises(self.programas, "Estabilización duradera")
        figura = ic.figura_linea(self.programas, self.inflacion, orden, "1960–2025")
        textos = [ic.tabla_html(self.programas, self.inflacion),
                  ic.DESCRIPCION, ic.RESUMEN, ic.META, ic.NOTA_TABLA,
                  " ".join(a + b for a, b in ic.HALLAZGOS), " ".join(a + b for a, b in ic.DEFINICIONES),
                  ic.FUENTES_PROGRAMAS, ic.csv_programas(self.programas, self.inflacion).decode("utf-8")]
        textos += [str(t.customdata) + str(t.text) for t in figura.data]
        textos += [ic.tooltip_programa(p, self.inflacion) for _, p in self.programas.iterrows()]
        libro = pd.read_excel(io.BytesIO(ic.excel(self.programas, self.inflacion, paises)), sheet_name=None)
        textos += [" ".join(map(str, hoja.columns)) + hoja.astype(str).to_string() for hoja in libro.values()]
        texto = " ".join(textos)
        for marca in ("inferid", "parece", "†", "provisori", "confirmar", "332", "no documentada", "corrida", "brote",
                      "Brote", "Waldman (2024)", "Waldman (2026)", "AAEP", "4771"):
            self.assertNotIn(marca, texto, marca)

    def test_textos_comunes_con_la_v2(self):
        grupo = view_iiep.GRUPOS_POR_CLAVE["programas-estabilizacion"]
        self.assertEqual(grupo.titulo, "Programas de Estabilización")
        self.assertEqual(grupo.color, ic.ACENTO)
        self.assertEqual(grupo.meta, "46 programas en 13 países · 1970\u2060–\u20602020")
        self.assertEqual(ic.HALLAZGOS[1][0], "El tipo de cambio hace de ancla.")
        self.assertEqual(ic.PERIODO_PAPER, "1970–2020")

    def test_subtitulo_con_los_dos_filtros(self):
        self.assertEqual(ic.texto_filtro("Argentina", "Fracaso", 7, 46), "Argentina · fracaso · 7 programas")
        self.assertEqual(ic.texto_filtro(ic.TODOS, "Duradera", 13, 46), "todos los países · duradera · 13 programas")
        self.assertEqual(ic.texto_filtro("Chile", "Todos", 1, 46), "Chile · 1 programa")
        self.assertEqual(ic.texto_filtro(ic.TODOS, "Todos", 46, 46), "todos los países")

    def test_mpra_en_la_linea_del_articulo(self):
        with mock.patch.object(ic.st, "markdown") as markdown:
            ic._definiciones()
        html = markdown.call_args.args[0]
        fuentes = html.split("<dt>Fuentes</dt>")[1]
        articulo, _, inflacion = fuentes.split("<br>")
        self.assertIn(ic.MPRA, articulo)
        self.assertIn(ic.DOI, articulo)
        self.assertNotIn(ic.MPRA, inflacion)

    def test_lupa_sin_marcas_de_afuera_y_sin_dato_rayado(self):
        orden = ic.orden_paises(self.programas, "Estabilización duradera")
        lupa = ic.figura_linea(self.programas, self.inflacion, orden, "1980–1995")
        puntos = [x for t in lupa.data if t.type == "scatter" and t.mode and "markers" in t.mode for x in (t.x or ())]
        self.assertTrue(all(1979.9 <= x < 1996 for x in puntos if x is not None))
        self.assertNotIn(1978 + 1 / 12, puntos)   # la Tablita de Chile queda afuera
        rayado = [t for t in lupa.data if t.type == "scatter" and t.fill == "toself"]
        self.assertEqual(len(rayado), 1)
        self.assertEqual(lupa.layout.xaxis.range[1] < 1996, True)


class GrupoTests(unittest.TestCase):
    def test_los_dos_grupos_van_antes_de_provincial_e_itcrb(self):
        claves = [g.clave for g in view_iiep.GRUPOS]
        self.assertEqual(claves[-3:], ["provincial", "itcrb", "heymann"])
        self.assertLess(claves.index("inflacion-cronica"), claves.index("programas-estabilizacion"))
        self.assertLess(claves.index("programas-estabilizacion"), claves.index("provincial"))

    def test_programas_con_la_cita_del_paper_y_pagina_propia(self):
        grupo = view_iiep.GRUPOS_POR_CLAVE["programas-estabilizacion"]
        self.assertEqual(grupo.pagina, "programas-estabilizacion")
        self.assertIn("10.1080/13600818.2025.2544259", grupo.cita)
        self.assertEqual(grupo.autores, "Gabriel Palazzo, Martín Rapetti y Joaquín Waldman")
        self.assertEqual(grupo.codigos_fuente, ("bm-inflacion",))
        colores = {g.clave: g.color for g in view_iiep.GRUPOS}
        self.assertEqual(len(set(colores.values()) & {grupo.color}), 1)
        self.assertNotEqual(grupo.color, colores["inflacion-cronica"])

    def test_los_demas_grupos_no_usan_meta(self):
        for grupo in view_iiep.GRUPOS:
            if grupo.clave not in ("inflacion-cronica", "programas-estabilizacion", "heymann"):
                self.assertEqual(grupo.meta, "")


if __name__ == "__main__":
    unittest.main()
