import os
import unittest

import pandas as pd

import view_iiep
from view_mapa_datos import _bubble_html


def inventario():
    filas = [
        ("iiep-rin", "rin-netas-m", "Reservas internacionales netas", "IIEP Reservas M", "Reservas netas"),
        ("iiep-rin", "rin-brutas-m", "Reservas internacionales brutas", "IIEP Reservas M", "Reservas brutas"),
        ("iiep", "itcrb-eeuu-empalmado-importacion-m", "ITCRB Estados Unidos (mensual)", "IIEP ITCRB EEUU M", "ITCRB"),
        ("bcra-dmd", "246", "Reservas internacionales", "BCRA D", "Reservas"),
    ]
    df = pd.DataFrame(filas, columns=["Código fuente", "ID", "Nombre serie", "Pestaña", "Columna BD"])
    df["_Clave"] = df["Código fuente"] + "::" + df["ID"]
    return df


class IndicadoresIIEPTests(unittest.TestCase):
    def setUp(self):
        self.grupos = view_iiep.GRUPOS_POR_CLAVE

    def test_cada_grupo_toma_solo_sus_series_en_su_orden(self):
        reservas = view_iiep.series_del_grupo(self.grupos["reservas"], inventario())
        itcrb = view_iiep.series_del_grupo(self.grupos["itcrb"], inventario())
        self.assertEqual(reservas["ID"].tolist(), ["rin-brutas-m", "rin-netas-m"])
        self.assertEqual(reservas["Etiqueta"].tolist(), ["Brutas", "Netas"])
        self.assertEqual(itcrb["ID"].tolist(), ["itcrb-eeuu-empalmado-importacion-m"])

    def test_todas_las_paginas_iiep_leen_una_sola_entrada_de_cache(self):
        from unittest import mock
        with mock.patch("utils.load_sheet_names", return_value=("IIEP Reservas M", "IIEP ITCRB EEUU M", "BCRA D")):
            hojas = view_iiep.hojas_iiep(inventario())
        # Sólo las de los grupos IIEP y que existen en la base (la de eventos falta en este inventario).
        self.assertEqual(hojas, ("IIEP ITCRB EEUU M", "IIEP Reservas M"))

    def test_etiquetas_repetidas_se_distinguen_por_id(self):
        df = inventario()
        extra = df.iloc[[0]].assign(ID="rin-otra-m", **{"Nombre serie": "Netas"})
        df = pd.concat([df, extra, extra.assign(ID="rin-otra2-m")], ignore_index=True)
        filas = view_iiep.series_del_grupo(self.grupos["reservas"], df)
        self.assertEqual(filas["Etiqueta"].nunique(), len(filas))

    def test_resumen_muestra_ultimo_dato_y_mismo_mes_del_anio_anterior(self):
        fechas = pd.date_range("2025-07-01", "2026-08-01", freq="MS")
        hoja = pd.DataFrame({"fecha": fechas, "Reservas brutas": range(len(fechas))})
        filas = view_iiep.series_del_grupo(self.grupos["reservas"], inventario()).iloc[[0]]
        tabla = view_iiep.tabla_valores(filas, {"IIEP Reservas M": hoja})
        resumen = view_iiep.resumen_ultimos(tabla)
        self.assertEqual(resumen.loc[0, "Serie"], "Brutas")
        self.assertEqual(resumen.loc[0, "Fecha"], pd.Timestamp("2026-08-01"))
        self.assertEqual(resumen.loc[0, "Valor"], len(fechas) - 1)
        self.assertEqual(resumen.loc[0, "Un año antes"], len(fechas) - 13)

    def test_las_contribuciones_no_van_al_selector(self):
        df = pd.DataFrame([
            ("iiep-incertidumbre", "incertidumbre-z-m", "Índice", "IIEP Incertidumbre M", "Índice de incertidumbre (z)"),
            ("iiep-incertidumbre", "incertidumbre-contribucion-vix-m", "Contribución al índice de incertidumbre: VIX",
             "IIEP Incertidumbre M", "Contribución: VIX"),
        ], columns=["Código fuente", "ID", "Nombre serie", "Pestaña", "Columna BD"])
        grupo = self.grupos["incertidumbre"]
        visibles, ocultas = view_iiep.separar_ocultas(grupo, view_iiep.series_del_grupo(grupo, df))
        self.assertEqual(visibles["Etiqueta"].tolist(), ["Índice de incertidumbre"])
        self.assertEqual(ocultas["ID"].tolist(), ["incertidumbre-contribucion-vix-m"])
        self.assertEqual(view_iiep.separar_ocultas(self.grupos["reservas"], df)[1].shape[0], 0)

    def test_las_marcas_caen_en_los_meses_que_cambia_la_serie(self):
        fechas = pd.date_range("2012-05-01", periods=5, freq="MS")
        tabla = pd.DataFrame({"R": [50, 50, 100, 100, 91.67], "T": [0, 0, None, None, 20]}, index=fechas)
        self.assertEqual(view_iiep.meses_con_cambio(tabla), [fechas[2], fechas[4]])
        self.assertEqual(view_iiep.meses_con_cambio(pd.DataFrame()), [])

    def test_tabla_de_eventos(self):
        hoja = pd.DataFrame({"fecha": pd.to_datetime(["2025-04-14", "2026-01-01"]),
                             "Norma BCRA": ["Comunicación A 8226", None], "Vacía": [None, None],
                             "Puntaje de acceso (A)": [5.0, None], "Regla de acceso": ["Se levanta el cepo.", None],
                             "Cambio impositivo": [None, "Baja la percepción."]})
        tabla = view_iiep.tabla_eventos(hoja)
        self.assertEqual(tabla.columns.tolist(), ["Vigencia", "Norma", "Cambio", "Puntaje de acceso (A)"])
        self.assertEqual(tabla["Puntaje de acceso (A)"].tolist(), ["5", ""])
        self.assertEqual(tabla["Vigencia"].tolist(), ["14/04/2025", "01/01/2026"])
        self.assertEqual(tabla["Norma"].iloc[1], "")
        self.assertEqual(tabla["Cambio"].tolist(), ["Se levanta el cepo.", "Baja la percepción."])
        self.assertTrue(view_iiep.tabla_eventos(None).empty)

    def test_el_eje_y_rotula_con_los_decimales_que_pide_el_rango(self):
        self.assertEqual(view_iiep.formato_eje(pd.DataFrame({"a": [-1.2, 2.9]})), ",.1f")
        self.assertEqual(view_iiep.formato_eje(pd.DataFrame({"a": [0.1, 0.6]})), ",.2f")
        self.assertEqual(view_iiep.formato_eje(pd.DataFrame({"a": [0, 100]})), ",.0f")

    def test_los_indicadores_nuevos_citan_el_documento(self):
        for clave in ("incertidumbre", "restriccion"):
            self.assertIn("LXI Reunión Anual", self.grupos[clave].cita)
            self.assertEqual(self.grupos[clave].decimales, 2)
        self.assertTrue(self.grupos["restriccion"].escalonado)

    def test_autoria_del_indice_de_incertidumbre_y_titulo_del_de_restriccion(self):
        incertidumbre, restriccion = self.grupos["incertidumbre"], self.grupos["restriccion"]
        self.assertEqual(incertidumbre.autores_tarjeta, "Hermes Fernández")
        self.assertEqual(incertidumbre.autores, "Hermes Fernández en Mira, Montes Rojas y Fernández (2026)")
        self.assertIn("Mira, P. J., Montes Rojas, G. y Fernández, H. (2026)", incertidumbre.cita)
        self.assertEqual(restriccion.titulo, "Índice de Restricción a la Compra de Dólares para Atesoramiento")
        self.assertEqual(restriccion.autores_tarjeta, "")

    def test_formato_numerico_y_fechas(self):
        self.assertEqual(view_iiep.numero(46091.725), "46.091,7")
        self.assertEqual(view_iiep.numero(-2451.86), "−2.451,9")
        self.assertEqual(view_iiep.numero(-0.04), "0,0")
        self.assertEqual(view_iiep.numero(None), "s/d")
        self.assertEqual(view_iiep.mes_anio(pd.Timestamp("2026-09-01")), "sep-2026")
        self.assertEqual(view_iiep.mes_anio(pd.NaT), "s/d")
        self.assertEqual(view_iiep.unidad_corta(float("nan")), "")
        self.assertEqual(view_iiep.unidad_corta("Millones de dólares estadounidenses"), "M USD")

    def test_periodo_tolera_inventario_sin_fechas(self):
        filas = inventario().iloc[:2]
        self.assertEqual(view_iiep.periodo_y_frecuencia(filas), "2 series")
        con_fechas = filas.assign(Frecuencia="Mensual", **{"Fecha inicio": ["2000-09-01", None],
                                                          "Fecha fin": [None, None]})
        self.assertEqual(view_iiep.periodo_y_frecuencia(con_fechas), "2 series mensuales")

    def test_recorte_por_periodo_cuenta_desde_el_ultimo_dato(self):
        fechas = pd.date_range("2000-01-01", "2026-09-01", freq="MS")
        tabla = pd.DataFrame({"Brutas": range(len(fechas))}, index=fechas)
        self.assertEqual(view_iiep.recortar(tabla, 5).index.min(), pd.Timestamp("2021-09-01"))
        self.assertEqual(len(view_iiep.recortar(tabla, None)), len(tabla))

    def test_los_anexos_declarados_existen(self):
        for grupo in view_iiep.GRUPOS:
            for _, ruta in grupo.anexos:
                self.assertTrue(os.path.exists(ruta), ruta)


class ActividadProvincialTests(unittest.TestCase):
    def setUp(self):
        fechas = pd.date_range("2022-01-01", "2026-09-01", freq="MS")
        self.tabla = pd.DataFrame({
            "Nacional (agregado)": [100.0 + i for i in range(len(fechas))],
            "CABA": [50.0] * len(fechas),
        }, index=fechas)

    def test_base_junio_2022_vale_100(self):
        base = view_iiep.rebasar(self.tabla)
        self.assertEqual(base.loc["2022-06-01"].tolist(), [100.0, 100.0])
        self.assertAlmostEqual(base.loc["2022-07-01", "Nacional (agregado)"], 106 / 105 * 100)
        self.assertTrue(view_iiep.rebasar(self.tabla.loc["2023-01-01":]).empty)

    def test_variaciones_desde_la_base_e_interanuales_ordenadas(self):
        var = view_iiep.variaciones(self.tabla)
        self.assertEqual(var.index.tolist(), ["Nacional (agregado)", "CABA"])
        self.assertAlmostEqual(var["Nacional (agregado)"], (156 / 105 - 1) * 100)
        self.assertEqual(var["CABA"], 0.0)
        interanual = view_iiep.variaciones(self.tabla, "interanual")
        self.assertAlmostEqual(interanual["Nacional (agregado)"], (156 / 144 - 1) * 100)

    def test_porcentaje_con_signo(self):
        self.assertEqual(view_iiep.porcentaje(3.456), "+3,5 %")
        self.assertEqual(view_iiep.porcentaje(-2.06), "−2,1 %")
        self.assertEqual(view_iiep.porcentaje(-0.01), "0,0 %")
        self.assertEqual(view_iiep.porcentaje(None), "s/d")

    def test_ninguna_jurisdiccion_agregada_repite_el_color_de_una_destacada(self):
        grupo = view_iiep.GRUPOS_POR_CLAVE["provincial"]
        filas = pd.DataFrame({"ID": list(grupo.etiquetas), "Etiqueta": list(grupo.etiquetas.values())})
        todas = [n for n in grupo.etiquetas.values() if n != view_iiep.POR_ENCIMA]
        colores = view_iiep.colores_provincial(grupo, filas, todas)
        self.assertEqual(len(set(colores.values())), len(todas))

    def test_grupo_provincial_tiene_las_26_jurisdicciones_y_autoria_marcada(self):
        grupo = view_iiep.GRUPOS_POR_CLAVE["provincial"]
        # Antes de itcrb, que queda última.
        self.assertEqual([g.clave for g in view_iiep.GRUPOS[-3:]], ["provincial", "itcrb", "heymann"])
        self.assertEqual(grupo.pagina, "provincial")
        self.assertEqual(len(grupo.etiquetas), 28)   # 26 jurisdicciones, el total de Buenos Aires y la cuenta
        self.assertEqual(len(set(grupo.etiquetas.values())), 28)
        self.assertTrue(set(grupo.destacadas) <= set(grupo.etiquetas))
        self.assertEqual([grupo.etiquetas[i] for i in grupo.destacadas],
                         ["Nacional (agregado)", "CABA", "Partidos del GBA", "Córdoba", "Santa Fe", "Neuquén"])
        self.assertEqual(grupo.autores, "Joaquín Waldman (IIEP, UBA-CONICET)")


class MapaBurbujasTests(unittest.TestCase):
    def test_burbujas_con_punto_de_miles_y_sin_clasificar_gris(self):
        html = _bubble_html(pd.DataFrame({"Tema": ["Actividad", "Sin clasificar"], "Series": [5273, 12]}))
        self.assertIn("5.273 series", html)
        self.assertIn("--color:#5F6B73", html)
        self.assertEqual(html.count('class="topic-bubble"'), 2)


if __name__ == "__main__":
    unittest.main()
