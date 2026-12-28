"""Pruebas de los servicios del Sprint 2 (parte 2): reemplazo de históricos y
líneas, control de revisión, cálculo guardado, distribución y resumen.

Caso base (Calzados Andinos): ventas ene-may 2027 = 850, 920, 980, 1080, 1170.
Motor: a = 760, b = 80 -> jun 1240, jul 1320, ago 1400 (total 3960 pares).
Líneas: Damas 45 % a $38, Caballeros 35 % a $45, Niños 20 % a $28.
"""
from decimal import Decimal

from django.contrib.auth.models import Group
from django.test import TestCase

from empresas.models import Empresa

from .models import Calculo, Distribucion, Escenario, LineaProducto, VentaHistorica
from .services.calculos import (
    calculos_de_escenario,
    datos_basicos_calculo,
    detalle_calculo,
    generar_calculo,
    resumen_calculo,
)
from .services.entradas import (
    ErrorDeDatos,
    RevisionDesactualizada,
    modo_de_lineas,
    participaciones_desde_unidades,
    reemplazar_historicos,
    reemplazar_lineas,
)

CASO_1 = [850, 920, 980, 1080, 1170]
HISTORICOS = [{"periodo_inicio": f"2027-0{mes}-01", "unidades": u} for mes, u in enumerate(CASO_1, start=1)]
LINEAS = [
    {"nombre": "Damas", "orden": 1, "participacion": "45.00", "precio": "38.00"},
    {"nombre": "Caballeros", "orden": 2, "participacion": "35.00", "precio": "45.00"},
    {"nombre": "Niños", "orden": 3, "participacion": "20.00", "precio": "28.00"},
]


class BaseServicios(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(nombre="Calzados Andinos", unidad_medida="Pares")
        self.esc = Escenario.objects.create(empresa=self.empresa, nombre="Jun-Ago 2027", horizonte=3)

    def preparar(self, historicos=HISTORICOS, lineas=LINEAS):
        reemplazar_historicos(self.esc, historicos, self.esc.revision_entradas)
        reemplazar_lineas(self.esc, lineas, self.esc.revision_entradas)


class HistoricosTests(BaseServicios):
    def test_guarda_y_sube_revision_una_sola_vez(self):
        resultado = reemplazar_historicos(self.esc, HISTORICOS, 1)
        self.assertEqual(resultado["revision_entradas"], 2)
        self.assertEqual(self.esc.revision_entradas, 2)
        self.assertEqual([h["unidades"] for h in resultado["historicos"]], CASO_1)
        self.assertEqual(Escenario.objects.get(pk=self.esc.pk).revision_entradas, 2)

    def test_put_reemplaza_los_anteriores(self):
        reemplazar_historicos(self.esc, HISTORICOS, 1)
        nuevos = [{"periodo_inicio": "2026-12-01", "unidades": 10}]
        reemplazar_historicos(self.esc, nuevos, 2)
        self.assertEqual(list(self.esc.ventas.values_list("unidades", flat=True)), [10])

    def test_revision_desactualizada_no_guarda(self):
        with self.assertRaises(RevisionDesactualizada) as error:
            reemplazar_historicos(self.esc, HISTORICOS, 7)
        self.assertEqual(error.exception.actual, 1)
        self.assertFalse(VentaHistorica.objects.exists())

    def test_revision_obligatoria(self):
        with self.assertRaises(ErrorDeDatos) as error:
            reemplazar_historicos(self.esc, HISTORICOS, "1")
        self.assertIn("revision_entradas", error.exception.errores)

    def test_fecha_no_alineada_con_el_tipo(self):
        datos = HISTORICOS[:4] + [{"periodo_inicio": "2027-05-15", "unidades": 1}]
        with self.assertRaises(ErrorDeDatos) as error:
            reemplazar_historicos(self.esc, datos, 1)
        self.assertIn("Fila 5", error.exception.errores["historicos"][0])
        self.assertFalse(VentaHistorica.objects.exists())

    def test_fecha_con_formato_invalido(self):
        with self.assertRaises(ErrorDeDatos):
            reemplazar_historicos(self.esc, [{"periodo_inicio": "01/05/2027", "unidades": 1}], 1)

    def test_periodo_repetido(self):
        with self.assertRaises(ErrorDeDatos) as error:
            reemplazar_historicos(self.esc, HISTORICOS + [HISTORICOS[0]], 1)
        self.assertIn("repetido", error.exception.errores["historicos"][0])

    def test_unidades_invalidas(self):
        for valor in (-1, "10", 10.5, True, None):
            with self.subTest(valor=valor), self.assertRaises(ErrorDeDatos):
                reemplazar_historicos(self.esc, [{"periodo_inicio": "2027-01-01", "unidades": valor}], 1)
        self.assertEqual(Escenario.objects.get(pk=self.esc.pk).revision_entradas, 1)


class LineasTests(BaseServicios):
    def test_modo_manual(self):
        resultado = reemplazar_lineas(self.esc, LINEAS, 1)
        self.assertEqual(resultado["modo"], "manual")
        self.assertEqual(resultado["revision_entradas"], 2)
        self.assertEqual([l["participacion"] for l in resultado["lineas"]], ["45.00", "35.00", "20.00"])
        self.assertEqual(modo_de_lineas(self.esc), "manual")

    def test_modo_automatico_desde_unidades(self):
        datos = [
            {"nombre": "Damas", "orden": 1, "unidades_vendidas": 450, "precio": "38.00"},
            {"nombre": "Caballeros", "orden": 2, "unidades_vendidas": 350, "precio": "45.00"},
            {"nombre": "Niños", "orden": 3, "unidades_vendidas": 200, "precio": "28.00"},
        ]
        resultado = reemplazar_lineas(self.esc, datos, 1)
        self.assertEqual(resultado["modo"], "automatico")
        self.assertEqual(
            list(self.esc.lineas.values_list("participacion", flat=True)),
            [Decimal("45.00"), Decimal("35.00"), Decimal("20.00")],
        )
        self.assertEqual(modo_de_lineas(self.esc), "automatico")

    def test_ajuste_del_redondeo_sin_negativos(self):
        valores = participaciones_desde_unidades([1, 1, 1, 1, 1, 1, 0])
        self.assertEqual(sum(valores), Decimal("100.00"))
        self.assertTrue(all(v >= 0 for v in valores))
        self.assertEqual(valores[-1], Decimal("0.00"))
        self.assertEqual(participaciones_desde_unidades([1, 1, 1])[-1], Decimal("33.34"))

    def test_no_mezclar_modos(self):
        datos = [
            {"nombre": "Damas", "orden": 1, "participacion": "60.00", "precio": "38.00"},
            {"nombre": "Caballeros", "orden": 2, "unidades_vendidas": 40, "precio": "45.00"},
        ]
        with self.assertRaises(ErrorDeDatos) as error:
            reemplazar_lineas(self.esc, datos, 1)
        self.assertIn("No mezcle", error.exception.errores["lineas"][0])
        self.assertFalse(LineaProducto.objects.exists())

    def test_unidades_vendidas_en_cero(self):
        datos = [
            {"nombre": "Damas", "orden": 1, "unidades_vendidas": 0, "precio": "38.00"},
            {"nombre": "Caballeros", "orden": 2, "unidades_vendidas": 0, "precio": "45.00"},
        ]
        with self.assertRaises(ErrorDeDatos) as error:
            reemplazar_lineas(self.esc, datos, 1)
        self.assertIn("mayor que cero", error.exception.errores["lineas"][0])

    def test_nombre_y_orden_repetidos(self):
        datos = LINEAS + [{"nombre": " damas ", "orden": 1, "participacion": "0", "precio": "1.00"}]
        with self.assertRaises(ErrorDeDatos) as error:
            reemplazar_lineas(self.esc, datos, 1)
        errores = " ".join(error.exception.errores["lineas"])
        self.assertIn("nombre", errores)
        self.assertIn("orden 1", errores)

    def test_precio_y_participacion_invalidos(self):
        for cambio in ({"precio": "0"}, {"precio": "10.555"}, {"precio": 10.5}, {"participacion": "101"}):
            datos = [dict(LINEAS[0], **cambio)]
            with self.subTest(cambio=cambio), self.assertRaises(ErrorDeDatos):
                reemplazar_lineas(self.esc, datos, 1)

    def test_puede_guardar_sin_sumar_100_pero_no_calcular(self):
        reemplazar_historicos(self.esc, HISTORICOS, 1)
        reemplazar_lineas(self.esc, [dict(LINEAS[0], participacion="95.00")], 2)
        with self.assertRaises(ErrorDeDatos) as error:
            generar_calculo(self.esc, 3)
        self.assertIn("95.00", error.exception.errores["lineas"][0])


class CalculoTests(BaseServicios):
    def test_calculo_caso_1(self):
        self.preparar()
        calculo = generar_calculo(self.esc, 3)
        calculo = Calculo.objects.get(pk=calculo.pk)
        self.assertEqual(calculo.revision_entradas, 3)
        self.assertEqual(calculo.a, Decimal("760"))
        self.assertEqual(calculo.b, Decimal("80"))
        self.assertEqual(calculo.r2, Decimal("0.9907120743"))
        self.assertEqual(calculo.total_proyectado, 3960)
        self.assertEqual(calculo.metodo, "minimos_cuadrados")
        self.assertTrue(calculo.vigente)
        self.assertEqual(
            [(p.x, p.periodo_inicio.isoformat(), p.unidades) for p in calculo.periodos.all()],
            [(6, "2027-06-01", 1240), (7, "2027-07-01", 1320), (8, "2027-08-01", 1400)],
        )
        self.assertEqual(calculo.lineas.count(), 3)
        self.assertEqual(Distribucion.objects.filter(periodo_proyectado__calculo=calculo).count(), 9)
        junio_damas = Distribucion.objects.get(
            periodo_proyectado__calculo=calculo, periodo_proyectado__x=6, linea_calculo__orden=1
        )
        self.assertEqual((junio_damas.unidades, junio_damas.ventas_brutas), (558, Decimal("21204.00")))
        # Calcular no cambia las entradas.
        self.assertEqual(Escenario.objects.get(pk=self.esc.pk).revision_entradas, 3)

    def test_unidades_distribuidas_igual_a_proyectadas(self):
        self.preparar()
        calculo = generar_calculo(self.esc, 3)
        for periodo in calculo.periodos.all():
            self.assertEqual(sum(d.unidades for d in periodo.distribuciones.all()), periodo.unidades)

    def test_resumen(self):
        self.preparar()
        resumen = resumen_calculo(generar_calculo(self.esc, 3))
        self.assertEqual(resumen["moneda"], "USD")
        self.assertEqual(resumen["unidad_medida"], "Pares")
        self.assertEqual(resumen["total_unidades"], 3960)
        self.assertEqual(resumen["total_ventas_brutas"], "152262.00")
        self.assertEqual(
            [(p["periodo_inicio"], p["unidades"], p["ventas_brutas"]) for p in resumen["periodos"]],
            [("2027-06-01", 1240, "47678.00"), ("2027-07-01", 1320, "50754.00"), ("2027-08-01", 1400, "53830.00")],
        )
        self.assertEqual(
            [(l["nombre"], l["unidades"], l["ventas_brutas"]) for l in resumen["lineas"]],
            [("Damas", 1782, "67716.00"), ("Caballeros", 1386, "62370.00"), ("Niños", 792, "22176.00")],
        )

    def test_detalle(self):
        self.preparar()
        calculo = Calculo.objects.get(pk=generar_calculo(self.esc, 3).pk)
        detalle = detalle_calculo(calculo)
        self.assertEqual(detalle["sumatorias"]["suma_y"], "5000")
        self.assertEqual(detalle["sumatorias"]["suma_xy"], "15800")
        self.assertEqual(detalle["a"], "760.0000000000")
        self.assertEqual(len(detalle["historicos"]), 5)
        self.assertEqual(detalle["tabla_historica"][0]["y_estimada"], "840")
        self.assertEqual(detalle["periodos"][0]["ventas_brutas"], "47678.00")
        self.assertEqual(detalle["periodos"][0]["distribucion"][0]["linea"], "Damas")

    def test_datos_basicos(self):
        self.preparar()
        datos = datos_basicos_calculo(generar_calculo(self.esc, 3))
        self.assertEqual(datos["escenario_id"], self.esc.pk)
        self.assertEqual(datos["version_motor"], "1.0")
        self.assertTrue(datos["vigente"])

    def test_cambiar_entradas_deja_desactualizado_sin_borrar(self):
        self.preparar()
        primero = generar_calculo(self.esc, 3)
        reemplazar_lineas(self.esc, [dict(LINEAS[0], participacion="100.00")], 3)
        self.assertFalse(Calculo.objects.get(pk=primero.pk).vigente)
        segundo = generar_calculo(self.esc, 4)
        self.assertEqual(Calculo.objects.filter(escenario=self.esc).count(), 2)
        self.assertEqual(Calculo.objects.get(pk=primero.pk).lineas.count(), 3)  # copia intacta
        lista = calculos_de_escenario(self.esc)
        self.assertEqual([c["id"] for c in lista], [segundo.pk, primero.pk])
        self.assertEqual([c["vigente"] for c in lista], [True, False])

    def test_faltan_periodos(self):
        self.preparar(historicos=HISTORICOS[:4])
        with self.assertRaises(ErrorDeDatos) as error:
            generar_calculo(self.esc, 3)
        self.assertIn("historicos", error.exception.errores)
        self.assertFalse(Calculo.objects.exists())

    def test_revision_desactualizada(self):
        self.preparar()
        with self.assertRaises(RevisionDesactualizada):
            generar_calculo(self.esc, 2)
        self.assertFalse(Calculo.objects.exists())

    def test_proyeccion_negativa(self):
        decrecientes = [{"periodo_inicio": f"2027-0{m}-01", "unidades": u} for m, u in enumerate([500, 400, 300, 200, 100], 1)]
        self.preparar(historicos=decrecientes)
        with self.assertRaises(ErrorDeDatos) as error:
            generar_calculo(self.esc, 3)
        self.assertIn("negativa", error.exception.errores["calculo"][0])
        self.assertFalse(Calculo.objects.exists())


class PermisosResultadosTests(TestCase):
    def test_permisos_de_los_resultados(self):
        analista = set(Group.objects.get(name="analista").permissions.values_list("codename", flat=True))
        gerente = set(Group.objects.get(name="gerente").permissions.values_list("codename", flat=True))
        self.assertIn("add_calculo", analista)
        self.assertNotIn("change_calculo", analista)
        self.assertIn("view_distribucion", gerente)
        self.assertNotIn("add_calculo", gerente)
