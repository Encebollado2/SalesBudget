"""Pruebas de los reportes PDF (S3-02 y S3-03) con el caso Calzados Andinos.

Ventas ene-may 2027: 850, 920, 980, 1080, 1170 -> Y = 760 + 80X.
Proyección jun-ago: 1240, 1320, 1400 (3960 pares) y USD 152 262,00.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from empresas.models import Empresa
from empresas.roles import asignar_rol

from .models import Calculo, Escenario
from .services.calculos import generar_calculo
from .services.entradas import reemplazar_historicos, reemplazar_lineas
from .services.reportes import (
    datos_reporte,
    generar_reporte_ejecutivo,
    generar_reporte_empresarial,
    nombre_archivo_reporte,
    porcentaje,
    puede_ver_reporte_ejecutivo,
)

CASO_1 = [850, 920, 980, 1080, 1170]
HISTORICOS = [{"periodo_inicio": f"2027-0{mes}-01", "unidades": u} for mes, u in enumerate(CASO_1, start=1)]
LINEAS = [
    {"nombre": "Damas", "orden": 1, "participacion": "45.00", "precio": "38.00"},
    {"nombre": "Caballeros", "orden": 2, "participacion": "35.00", "precio": "45.00"},
    {"nombre": "Niños", "orden": 3, "participacion": "20.00", "precio": "28.00"},
]


def preparar_calculo(escenario, historicos=HISTORICOS, lineas=LINEAS):
    reemplazar_historicos(escenario, historicos, escenario.revision_entradas)
    reemplazar_lineas(escenario, lineas, escenario.revision_entradas)
    return generar_calculo(escenario, escenario.revision_entradas)


class ReportesTests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(nombre="Calzados Andinos", unidad_medida="Pares")
        self.escenario = Escenario.objects.create(empresa=self.empresa, nombre="Jun-Ago 2027", horizonte=3)
        self.calculo = Calculo.objects.get(pk=preparar_calculo(self.escenario).pk)
        self.usuario = get_user_model().objects.create_user(username="gerente_reportes", first_name="Ana", last_name="Pérez")

    def test_datos_del_caso(self):
        datos = datos_reporte(self.calculo, self.usuario)
        indicadores = datos["indicadores"]
        self.assertEqual(indicadores["total_unidades"], 3960)
        self.assertEqual(indicadores["total_ventas_brutas"], "152262.00")
        self.assertEqual(indicadores["linea_lider"], "Damas")
        self.assertEqual(indicadores["ventas_linea_lider"], "67716.00")
        self.assertEqual(indicadores["crecimiento"], Decimal("5.98"))  # (1240 - 1170) / 1170
        self.assertEqual(datos["a"], "760.0000000000")
        self.assertEqual(datos["usuario"], "Ana Pérez")
        self.assertTrue(datos["vigente"])
        self.assertEqual(
            [linea["participacion_ventas"] for linea in datos["resumen_lineas"]],
            [Decimal("44.47"), Decimal("40.96"), Decimal("14.56")],
        )

    def test_pdf_empresarial(self):
        pdf = generar_reporte_empresarial(self.calculo, self.usuario)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 5000)

    def test_pdf_ejecutivo(self):
        pdf = generar_reporte_ejecutivo(self.calculo, self.usuario)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 5000)

    def test_nombre_del_archivo(self):
        self.assertEqual(
            nombre_archivo_reporte("ejecutivo", self.calculo),
            f"reporte-ejecutivo-calculo-{self.calculo.pk}.pdf",
        )

    def test_desactualizado_usa_los_datos_guardados(self):
        # Se cambian las líneas después de calcular: el cálculo queda desactualizado.
        reemplazar_lineas(self.escenario, [dict(LINEAS[0], participacion="100.00")], self.escenario.revision_entradas)
        calculo = Calculo.objects.get(pk=self.calculo.pk)
        datos = datos_reporte(calculo)
        self.assertFalse(datos["vigente"])
        self.assertEqual(len(datos["lineas"]), 3)  # las del cálculo, no las nuevas
        self.assertEqual(datos["total_ventas_brutas"], "152262.00")
        self.assertTrue(generar_reporte_ejecutivo(calculo).startswith(b"%PDF"))
        self.assertTrue(generar_reporte_empresarial(calculo).startswith(b"%PDF"))

    def test_generar_reportes_no_modifica_nada(self):
        revision = Escenario.objects.get(pk=self.escenario.pk).revision_entradas
        generar_reporte_ejecutivo(self.calculo)
        generar_reporte_empresarial(self.calculo)
        self.assertEqual(Calculo.objects.count(), 1)
        self.assertEqual(Escenario.objects.get(pk=self.escenario.pk).revision_entradas, revision)

    def test_porcentaje_con_base_cero(self):
        self.assertIsNone(porcentaje(5, 0))
        self.assertEqual(porcentaje(70, 1170), Decimal("5.98"))
        self.assertEqual(porcentaje(-50, 200), Decimal("-25.00"))

    def test_crecimiento_no_aplica_si_ultimo_historico_es_cero(self):
        escenario = Escenario.objects.create(empresa=self.empresa, nombre="Base cero", horizonte=1)
        ventas = [{"periodo_inicio": f"2027-0{m}-01", "unidades": u} for m, u in enumerate([850, 920, 980, 1080, 0], 1)]
        calculo = Calculo.objects.get(pk=preparar_calculo(escenario, historicos=ventas).pk)
        datos = datos_reporte(calculo)
        self.assertEqual(datos["indicadores"]["ultimo_historico"], 0)
        self.assertIsNone(datos["indicadores"]["crecimiento"])
        self.assertTrue(generar_reporte_ejecutivo(calculo).startswith(b"%PDF"))


class PermisoReporteEjecutivoTests(TestCase):
    def test_roles(self):
        User = get_user_model()
        casos = {"administrador": True, "gerente": True, "analista": False}
        for rol, esperado in casos.items():
            usuario = User.objects.create_user(username=f"u_{rol}")
            asignar_rol(usuario, rol)
            with self.subTest(rol=rol):
                self.assertEqual(puede_ver_reporte_ejecutivo(usuario), esperado)
        sin_rol = User.objects.create_user(username="sin_rol")
        self.assertFalse(puede_ver_reporte_ejecutivo(sin_rol))
        superusuario = User.objects.create_superuser(username="root", password="x")
        self.assertTrue(puede_ver_reporte_ejecutivo(superusuario))
