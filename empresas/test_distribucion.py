from copy import deepcopy
from decimal import Decimal, localcontext
from unittest import TestCase

from empresas.services.distribucion import (
    ErrorDistribucion, distribuir_proyecciones, distribuir_unidades,
)

LINEAS = [
    {"nombre": "Damas", "participacion": "45", "precio": "38.00"},
    {"nombre": "Caballeros", "participacion": "35", "precio": "45.00"},
    {"nombre": "Niños", "participacion": "20", "precio": "28.00"},
]


def respuesta_simulada():
    """Contrato de salida real del motor; datos del caso de Contabilidad."""
    return {
        "exito": True,
        "datos": {
            "horizonte": 3, "total_proyectado": 3960,
            "proyecciones": [
                {"periodo": i, "x": i + 5, "periodo_inicio": f"2026-0{i+5}-01",
                 "valor_proyectado": str(u), "unidades": u}
                for i, u in enumerate((1240, 1320, 1400), 1)
            ],
        },
    }


class DistribucionTests(TestCase):
    def test_junio_cuadra(self):
        r = distribuir_unidades(1240, LINEAS)
        self.assertEqual([f["unidades"] for f in r["lineas"]], [558, 434, 248])
        self.assertEqual(r["ventas_brutas"], Decimal("47678.00"))

    def test_trimestre_contabilidad(self):
        r = distribuir_proyecciones(respuesta_simulada(), LINEAS)
        self.assertEqual(r["total_unidades"], 3960)
        self.assertEqual(r["ventas_brutas"], Decimal("152262.00"))
        self.assertEqual([p["total_unidades"] for p in r["periodos"]], [1240, 1320, 1400])
        self.assertEqual([f["ventas_brutas"] for f in r["totales_por_linea"]],
                         list(map(Decimal, ["67716", "62370", "22176"])))
        for p in r["periodos"]:
            self.assertEqual(sum(f["unidades"] for f in p["lineas"]), p["total_unidades"])

    def test_redondeo_aritmetico_y_remanente(self):
        lineas = [{"nombre": "A", "participacion": "50", "precio": "2.50"},
                  {"nombre": "B", "participacion": "50", "precio": "3.00"}]
        r = distribuir_unidades(1, lineas)
        self.assertEqual([f["unidades"] for f in r["lineas"]], [1, 0])
        self.assertEqual(r["ventas_brutas"], Decimal("2.50"))

    def test_remanente_negativo(self):
        lineas = [{"nombre": n, "participacion": p, "precio": "1"}
                  for n, p in zip("ABC", ("50", "50", "0"))]
        with self.assertRaisesRegex(ErrorDistribucion, "remanente"):
            distribuir_unidades(1, lineas)

    def test_cero(self):
        r = distribuir_unidades(0, LINEAS)
        self.assertEqual(r["ventas_brutas"], Decimal("0.00"))
        self.assertTrue(all(f["unidades"] == 0 for f in r["lineas"]))

    def test_una_linea(self):
        r = distribuir_unidades(3, [{"nombre": "A", "participacion": 100, "precio": "0.01"}])
        self.assertEqual(r["lineas"][0]["unidades"], 3)
        self.assertEqual(r["ventas_brutas"], Decimal("0.03"))

    def test_cantidad_variable_lineas(self):
        lineas = [{"nombre": f"L{i}", "participacion": "10", "precio": "1"} for i in range(10)]
        r = distribuir_unidades(100, lineas)
        self.assertEqual(len(r["lineas"]), 10)
        self.assertEqual(r["ventas_brutas"], Decimal("100.00"))

    def test_participaciones_no_cuadran(self):
        for p in ["19.99", "20.01"]:
            with self.subTest(p=p):
                lineas = deepcopy(LINEAS)
                lineas[-1]["participacion"] = p
                with self.assertRaisesRegex(ErrorDistribucion, "100"):
                    distribuir_unidades(100, lineas)

    def test_porcentaje_invalido(self):
        for p in ["-1", "101", "NaN", "Infinity", "4.001", "abc", 0.1, True]:
            with self.subTest(p=p):
                lineas = deepcopy(LINEAS)
                lineas[0]["participacion"] = p
                with self.assertRaises(ErrorDistribucion):
                    distribuir_unidades(100, lineas)

    def test_precio_invalido(self):
        for precio in ["0", "-1", "0.001", "NaN", "Infinity", "10000000000", "", None, True]:
            with self.subTest(precio=precio):
                lineas = deepcopy(LINEAS)
                lineas[0]["precio"] = precio
                with self.assertRaises(ErrorDistribucion):
                    distribuir_unidades(100, lineas)

    def test_nombre_obligatorio(self):
        for nombre in [" ", None, "x" * 101]:
            lineas = deepcopy(LINEAS)
            lineas[0]["nombre"] = nombre
            with self.assertRaises(ErrorDistribucion):
                distribuir_unidades(100, lineas)

    def test_lineas_vacias(self):
        with self.assertRaises(ErrorDistribucion):
            distribuir_unidades(100, [])

    def test_unidades_invalidas(self):
        for valor in [-1, 1.5, True, "1", 2**63]:
            with self.subTest(valor=valor), self.assertRaises(ErrorDistribucion):
                distribuir_unidades(valor, LINEAS)

    def test_motor_error_bloquea(self):
        with self.assertRaisesRegex(ErrorDistribucion, "negativa"):
            distribuir_proyecciones({"exito": False, "mensaje": "Proyección negativa"}, LINEAS)

    def test_proyeccion_original_negativa_aunque_redondee_cero(self):
        r = respuesta_simulada()
        r["datos"]["proyecciones"][0].update(valor_proyectado="-0.1", unidades=0)
        with self.assertRaises(ErrorDistribucion):
            distribuir_proyecciones(r, LINEAS)

    def test_fechas_duplicadas(self):
        r = respuesta_simulada()
        r["datos"]["proyecciones"][1]["periodo_inicio"] = "2026-06-01"
        with self.assertRaisesRegex(ErrorDistribucion, "fechas"):
            distribuir_proyecciones(r, LINEAS)

    def test_total_motor_inconsistente(self):
        r = respuesta_simulada()
        r["datos"]["total_proyectado"] = 1
        with self.assertRaisesRegex(ErrorDistribucion, "total"):
            distribuir_proyecciones(r, LINEAS)

    def test_redondeo_motor_inconsistente(self):
        r = respuesta_simulada()
        r["datos"]["proyecciones"][0]["valor_proyectado"] = "1240.5"
        with self.assertRaisesRegex(ErrorDistribucion, "redondeadas"):
            distribuir_proyecciones(r, LINEAS)

    def test_no_muta_entradas(self):
        lineas = deepcopy(LINEAS)
        respuesta = respuesta_simulada()
        anterior = deepcopy(respuesta)
        r = distribuir_proyecciones(respuesta, lineas)
        self.assertEqual(lineas, LINEAS)
        self.assertEqual(respuesta, anterior)
        r["periodos"][0]["lineas"][0]["nombre"] = "Cambiado"
        self.assertEqual(r["periodos"][1]["lineas"][0]["nombre"], "Damas")
        self.assertEqual(lineas, LINEAS)

    def test_contexto_decimal_independiente(self):
        with localcontext() as contexto:
            contexto.prec = 3
            self.assertEqual(distribuir_unidades(1240, LINEAS)["ventas_brutas"], Decimal("47678.00"))
