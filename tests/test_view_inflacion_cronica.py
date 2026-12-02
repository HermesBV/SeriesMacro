"""Inflaciones Crónicas: el catálogo de brotes de Waldman (2026) en la página.

Con una hoja de brotes chica inventada con la forma de la de la base (SeriesScraper:
semilla_IIEP_inflacion_cronica.py).
"""
import io
import unittest

import pandas as pd

import view_iiep
import view_inflacion_cronica as ic

PROHIBIDAS = ("inferid", "parece", "†", "provisori", "confirmar", "332", "Waldman (2024)", "AAEP", "4771",
              "planilla de los autores", "Palazzo", "Rapetti", "Oxford", "programa de estabilización")


def hoja_brotes():
    filas = [("1962-04", "Argentina", "ARG", "América Latina y el Caribe", "Crónico", "No"),
             ("2007-08", "Argentina", "ARG", "América Latina y el Caribe", "Crónico", "Sí"),
             ("1994-02", "Togo", "TGO", "África subsahariana", "Sin clasificar", "No"),
             ("2022-06", "Pakistán", "PAK", "Oriente Medio, Norte de África, Afganistán y Pakistán", "Sin clasificar", "Sí"),
             ("1974-04", "Burkina Faso", "BFA", "África subsahariana", "Crónico", "No"),
             ("1994-02", "Benín", "BEN", "África subsahariana", "No crónico", "No")]
    datos = pd.DataFrame(filas, columns=["Mes", "País", "ISO3", "Región", "Clasificación", "En curso a fines de 2025"])
    datos.insert(0, "fecha", pd.to_datetime(datos["Mes"] + "-01"))
    datos["País en la planilla"] = datos["País"]
    return datos


class BrotesTests(unittest.TestCase):
    def setUp(self):
        self.brotes = ic.preparar_brotes(hoja_brotes())

    def test_preparar_y_cifras(self):
        self.assertTrue(pd.isna(self.brotes.loc[self.brotes["pais"].eq("Togo"), "cronica"]).all())
        c = ic.cifras(self.brotes)
        self.assertEqual((c["brotes"], c["paises"], c["cronicos"], c["no_cronicos"], c["sin_clasificar"]), (6, 5, 3, 1, 2))
        self.assertEqual((c["en_curso"], c["cronicos_en_curso"], c["desde"], c["hasta"]), (2, 1, 1962, 2022))

    def test_sin_la_columna_en_curso_no_rompe(self):
        viejo = ic.preparar_brotes(hoja_brotes().drop(columns="En curso a fines de 2025"))
        self.assertFalse(viejo["en_curso"].any())

    def test_decadas_y_anios(self):
        decadas = ic.por_decada(self.brotes)
        self.assertEqual(decadas.loc[2020, "etiqueta"], "2020–22")
        self.assertEqual(decadas.loc[1990, "sin_clasificar"], 1)
        anios = ic.por_anio(self.brotes).set_index("Año")
        self.assertEqual((anios.index.min(), anios.index.max()), (1962, 2022))
        self.assertEqual(anios.loc[1994, "Brotes de inflación alta"], 2)
        self.assertEqual(anios.loc[1963, "Brotes de inflación alta"], 0)

    def test_filtros(self):
        self.assertEqual(len(ic.filtrar(self.brotes, region="África subsahariana")), 3)
        self.assertEqual(len(ic.filtrar(self.brotes, pais="Argentina")), 2)
        self.assertEqual(len(ic.filtrar(self.brotes, clasificacion="Sin clasificar")), 2)
        self.assertEqual(len(ic.filtrar(self.brotes, region="África subsahariana", clasificacion="Crónico")), 1)
        self.assertIn("No hay brotes", ic.tabla_html(ic.filtrar(self.brotes, pais="Togo", clasificacion="Crónico")))

    def test_grilla_y_tabla(self):
        grilla = ic.grilla_html(self.brotes)
        self.assertIn("<th>1960<span class='ic-dec'>–69</span></th>", grilla)
        self.assertIn("<th>2020<span class='ic-dec'>–22</span></th>", grilla)
        self.assertIn("data-t='Togo: 02/1994 (sin clasificar)'", grilla)
        self.assertIn("data-t='Argentina: 08/2007 (crónico, en curso)'", grilla)
        self.assertEqual(grilla.count("ic-g cr ec"), 1)
        tabla = ic.tabla_html(self.brotes)
        self.assertEqual(tabla.count("<tr>"), 7)
        self.assertIn("08/2007", tabla)

    def test_excel_y_csv(self):
        libro = pd.read_excel(io.BytesIO(ic.excel(self.brotes, "2026-12-01")), sheet_name=None, dtype={"Mes": str})
        self.assertEqual(list(libro), ["Brotes", "Brotes por año", "Definiciones"])
        self.assertEqual(list(libro["Brotes"].columns), ["País", "ISO3", "País en la planilla", "Región", "Mes",
                                                         "Clasificación", "En curso a fines de 2025"])
        self.assertEqual(libro["Brotes"]["Clasificación"].tolist().count("Sin clasificar"), 2)
        definiciones = libro["Definiciones"].set_index("Concepto")["Definición"]
        self.assertIn("Waldman, J. (2026)", definiciones["Cómo citar"])
        self.assertTrue(definiciones["Documento"].startswith("https://drive.google.com/"))
        csv = ic.csv_brotes(self.brotes).decode("utf-8")
        self.assertTrue(csv.startswith("﻿mes,pais,iso3,pais_planilla,region,cronica,en_curso\n"))
        self.assertIn("1994-02,Togo,TGO,Togo,África subsahariana,,0\n", csv)
        self.assertIn("2007-08,Argentina,ARG,Argentina,América Latina y el Caribe,1,1\n", csv)

    def test_textos_iguales_a_la_v2(self):
        self.assertIn("no está predeterminado por las condiciones iniciales sino que depende de la reacción de la política",
                      ic.HALLAZGOS[1][1])
        import inspect
        fuente = inspect.getsource(ic.mostrar)
        self.assertIn('"IIEP_inflaciones_cronicas_brotes.csv"', fuente)
        self.assertIn('"Ver el documento de trabajo (PDF) ↗"', fuente)

    def test_nada_de_lo_publico_lleva_marcas_ni_el_otro_paper(self):
        libro = pd.read_excel(io.BytesIO(ic.excel(self.brotes)), sheet_name=None)
        textos = [ic.grilla_html(self.brotes), ic.tabla_html(self.brotes), ic.DESCRIPCION, ic.RESUMEN, ic.META, ic.CITA,
                  " ".join(a + b for a, b in ic.HALLAZGOS), " ".join(a + b for a, b in ic.DEFINICIONES),
                  ic.csv_brotes(self.brotes).decode("utf-8"),
                  str(ic.figura_decadas(ic.por_decada(self.brotes)).to_dict())]
        textos += [" ".join(map(str, hoja.columns)) + hoja.astype(str).to_string() for hoja in libro.values()]
        texto = " ".join(textos)
        for marca in PROHIBIDAS:
            self.assertNotIn(marca, texto, marca)


class TextosTests(unittest.TestCase):
    def test_subtitulo_dice_que_se_filtro(self):
        self.assertEqual(ic.texto_filtro("América Latina", ic.TODOS_PAISES, "Crónico", 30),
                         "América Latina · Crónicos · 30 brotes")
        self.assertEqual(ic.texto_filtro("América Latina", "Argentina", "Crónico", 3), "Argentina · Crónicos · 3 brotes")
        self.assertEqual(ic.texto_filtro(ic.TODAS_REGIONES, ic.TODOS_PAISES, "Sin clasificar", 1),
                         "Sin clasificar · 1 brote")
        self.assertEqual(ic.texto_filtro("Asia", ic.TODOS_PAISES, "Todos", 20), "Asia · 20 brotes")

    def test_encabezado_corto_en_celular(self):
        brotes = ic.preparar_brotes(hoja_brotes())
        self.assertIn("<th>En curso<span class='ic-largo'> a fines de 2025</span></th>", ic.tabla_html(brotes))

    def test_brotes_posteriores_de_los_cuatro(self):
        texto = dict(ic.DEFINICIONES)["Qué brotes se cuentan"]
        self.assertIn("no cuentan los episodios que ya estaban en curso en 1960; sí los brotes posteriores, cuando "
                      "volvieron a tener inflación baja (Argentina 1962, Chile 1962, Uruguay 1963…).", texto)

    def test_decadas_horizontales(self):
        fig = ic.figura_decadas(ic.por_decada(ic.preparar_brotes(hoja_brotes())))
        self.assertEqual(fig.layout.xaxis.tickangle, 0)
        self.assertIn("1960<br>–69", fig.layout.xaxis.ticktext)
        self.assertGreater(fig.layout.margin.r, 0)


class GrupoTests(unittest.TestCase):
    def test_grupo_con_autor_cita_y_documento(self):
        grupo = view_iiep.GRUPOS_POR_CLAVE["inflacion-cronica"]
        self.assertEqual(grupo.titulo, "Inflaciones Crónicas")
        self.assertEqual(grupo.autores, "Joaquín Waldman")
        self.assertIn("IIEP-Baires", grupo.cita)
        self.assertEqual(grupo.documento, ic.DOCUMENTO)
        self.assertEqual(grupo.pagina, "inflacion-cronica")
        self.assertEqual(grupo.codigos_fuente, ("iiep-inflacion-cronica",))
        self.assertEqual(grupo.meta, "286 brotes de inflación alta en 105 países · 1961\u2060–\u20602022")
        self.assertNotEqual(grupo.color, view_iiep.GRUPOS_POR_CLAVE["restriccion"].color)


if __name__ == "__main__":
    unittest.main()
