"""Prueba de contrato con el motor; se habilita cuando se integra feature/motor."""
from decimal import Decimal
from unittest import TestCase

from empresas.services.distribucion import ErrorDistribucion, distribuir_proyecciones
from empresas.test_distribucion import LINEAS


class IntegracionDistribucionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        try:
            from motor.services.calculo import ejecutar_calculo_con_periodos
        except ModuleNotFoundError as error:
            if error.name not in ("motor", "motor.services", "motor.services.calculo"):
                raise
            from unittest import SkipTest
            raise SkipTest("Pendiente integrar feature/motor.") from error
        cls.calcular = staticmethod(ejecutar_calculo_con_periodos)

    def test_caso_contabilidad_motor_real(self):
        historicos = [
            {"periodo_inicio": f"2026-0{i}-01", "unidades": u}
            for i, u in enumerate([850, 920, 980, 1080, 1170], 1)
        ]
        respuesta = self.calcular(historicos, "mensual", 3)
        self.assertTrue(respuesta["exito"], respuesta.get("mensaje"))
        r = distribuir_proyecciones(respuesta, LINEAS)
        self.assertEqual([p["total_unidades"] for p in r["periodos"]], [1240, 1320, 1400])
        self.assertEqual([p["periodo_inicio"] for p in r["periodos"]],
                         ["2026-06-01", "2026-07-01", "2026-08-01"])
        self.assertEqual([f["unidades"] for f in r["periodos"][0]["lineas"]], [558, 434, 248])
        self.assertEqual(r["total_unidades"], 3960)
        self.assertEqual(r["ventas_brutas"], Decimal("152262.00"))

    def test_motor_real_rechaza_negativos(self):
        historicos = [
            {"periodo_inicio": f"2026-0{i}-01", "unidades": u}
            for i, u in enumerate([50, 40, 30, 20, 10], 1)
        ]
        respuesta = self.calcular(historicos, "mensual", 2)
        self.assertFalse(respuesta["exito"])
        with self.assertRaises(ErrorDistribucion):
            distribuir_proyecciones(respuesta, LINEAS)
