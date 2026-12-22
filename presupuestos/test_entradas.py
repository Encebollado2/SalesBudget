from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from empresas.models import Empresa

from .models import Escenario, LineaProducto, VentaHistorica
from .services.entradas import (
    calcular_participaciones,
    validar_escenario_para_calculo,
    validar_historicos,
    validar_participaciones,
)

CASO_1 = [850, 920, 980, 1080, 1170]


class EntradasTests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(nombre="Calzados Andinos", unidad_medida="Pares")
        self.esc = Escenario.objects.create(empresa=self.empresa, nombre="Jun-Ago 2027", horizonte=3)

    def _ventas(self, valores=CASO_1, anio=2027):
        for mes, unidades in enumerate(valores, start=1):
            VentaHistorica.objects.create(escenario=self.esc, periodo_inicio=date(anio, mes, 1), unidades=unidades)

    def _lineas(self):
        LineaProducto.objects.create(escenario=self.esc, orden=1, nombre="Damas", participacion=Decimal("45"), precio=Decimal("38.00"))
        LineaProducto.objects.create(escenario=self.esc, orden=2, nombre="Caballeros", participacion=Decimal("35"), precio=Decimal("45.00"))
        LineaProducto.objects.create(escenario=self.esc, orden=3, nombre="Niños", participacion=Decimal("20"), precio=Decimal("28.00"))

    # --- Ventas históricas ---
    def test_registrar_ventas_caso_1(self):
        self._ventas()
        self.assertEqual(list(self.esc.ventas.values_list("unidades", flat=True)), CASO_1)

    def test_periodo_duplicado(self):
        self._ventas([850])
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                VentaHistorica.objects.create(escenario=self.esc, periodo_inicio=date(2027, 1, 1), unidades=10)

    def test_unidades_negativas(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                VentaHistorica.objects.create(escenario=self.esc, periodo_inicio=date(2027, 1, 1), unidades=-5)

    def test_inicio_de_periodo_segun_tipo(self):
        casos = [
            ("mensual", date(2027, 1, 15)),
            ("trimestral", date(2027, 2, 1)),
            ("anual", date(2027, 3, 1)),
            ("semanal", date(2027, 1, 5)),  # martes
        ]
        for tipo, fecha in casos:
            self.esc.tipo_periodo = tipo
            self.esc.save()
            venta = VentaHistorica(escenario=self.esc, periodo_inicio=fecha, unidades=10)
            with self.assertRaises(ValidationError, msg=tipo):
                venta.full_clean()

    def test_minimo_cinco_periodos(self):
        self._ventas(CASO_1[:4])
        self.assertIn("al menos 5", validar_historicos(self.esc)[0])

    def test_periodos_consecutivos(self):
        self._ventas()
        self.assertEqual(validar_historicos(self.esc), [])
        VentaHistorica.objects.create(escenario=self.esc, periodo_inicio=date(2027, 8, 1), unidades=1200)
        self.assertIn("no consecutivos", validar_historicos(self.esc)[0])

    # --- Líneas de producto ---
    def test_participacion_igual_a_100(self):
        self._lineas()
        self.assertEqual(validar_participaciones(self.esc), [])

    def test_participacion_distinta_de_100(self):
        LineaProducto.objects.create(escenario=self.esc, orden=1, nombre="Damas", participacion=Decimal("95"), precio=Decimal("38"))
        self.assertIn("95.00", validar_participaciones(self.esc)[0])

    def test_precio_debe_ser_positivo(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                LineaProducto.objects.create(escenario=self.esc, orden=1, nombre="Damas", precio=Decimal("0"))

    def test_participacion_mayor_a_100(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                LineaProducto.objects.create(escenario=self.esc, orden=1, nombre="Damas", participacion=Decimal("101"), precio=Decimal("1"))

    def test_orden_y_nombre_unicos(self):
        self._lineas()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                LineaProducto.objects.create(escenario=self.esc, orden=1, nombre="Otros", precio=Decimal("1"))
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                LineaProducto.objects.create(escenario=self.esc, orden=9, nombre=" damas ", precio=Decimal("1"))

    def test_participacion_desde_unidades_vendidas(self):
        for orden, (nombre, unidades) in enumerate([("Damas", 450), ("Caballeros", 350), ("Niños", 200)], start=1):
            LineaProducto.objects.create(escenario=self.esc, orden=orden, nombre=nombre, unidades_vendidas=unidades, precio=Decimal("10"))
        calcular_participaciones(self.esc)
        self.assertEqual(
            list(self.esc.lineas.values_list("participacion", flat=True)),
            [Decimal("45.00"), Decimal("35.00"), Decimal("20.00")],
        )

    def test_remanente_a_la_ultima_linea(self):
        for orden in (1, 2, 3):
            LineaProducto.objects.create(escenario=self.esc, orden=orden, nombre=f"L{orden}", unidades_vendidas=1, precio=Decimal("10"))
        calcular_participaciones(self.esc)
        valores = list(self.esc.lineas.values_list("participacion", flat=True))
        self.assertEqual(valores, [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")])
        self.assertEqual(sum(valores), Decimal("100.00"))

    def test_participacion_sin_unidades(self):
        LineaProducto.objects.create(escenario=self.esc, orden=1, nombre="Damas", precio=Decimal("10"))
        with self.assertRaises(ValueError):
            calcular_participaciones(self.esc)

    def test_escenario_listo_para_calcular(self):
        self._ventas()
        self._lineas()
        self.assertEqual(validar_escenario_para_calculo(self.esc), [])

    # --- revision_entradas ---
    def test_revision_aumenta_al_cambiar_entradas(self):
        inicial = self.esc.revision_entradas
        venta = VentaHistorica.objects.create(escenario=self.esc, periodo_inicio=date(2027, 1, 1), unidades=850)
        self.esc.refresh_from_db()
        self.assertEqual(self.esc.revision_entradas, inicial + 1)
        venta.delete()
        self.esc.refresh_from_db()
        self.assertEqual(self.esc.revision_entradas, inicial + 2)

    def test_revision_aumenta_al_cambiar_horizonte_no_nombre(self):
        inicial = self.esc.revision_entradas
        self.esc.nombre = "Otro nombre"
        self.esc.save()
        self.assertEqual(self.esc.revision_entradas, inicial)
        self.esc.horizonte = 6
        self.esc.save()
        self.assertEqual(self.esc.revision_entradas, inicial + 1)

    # --- Escenario ---
    def test_periodo_semanal_permitido(self):
        semanal = Escenario.objects.create(empresa=self.empresa, nombre="Semanal", tipo_periodo="semanal")
        self.assertEqual(semanal.get_tipo_periodo_display(), "Semanal")

    def test_duplicar_copia_ventas_y_lineas(self):
        self._ventas()
        self._lineas()
        copia = self.esc.duplicar()
        self.assertEqual(copia.ventas.count(), 5)
        self.assertEqual(copia.lineas.count(), 3)
        self.assertEqual(copia.revision_entradas, 1)
        linea = copia.lineas.get(orden=1)
        linea.precio = Decimal("99.00")
        linea.save()
        self.assertEqual(self.esc.lineas.get(orden=1).precio, Decimal("38.00"))
