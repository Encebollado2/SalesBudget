
import json

from decimal import Decimal
from django.test import SimpleTestCase

from motor.services.validaciones import (
    validar_datos_historicos,
    validar_horizonte
)
from motor.services.minimos_cuadrados import (
    calcular_minimos_cuadrados
)
from motor.services.proyecciones import (
    generar_proyecciones
)
from motor.services.calculo import ejecutar_calculo


class ValidacionesTest(SimpleTestCase):

    def test_historicos_validos(self):
        self.assertTrue(
            validar_datos_historicos(
                [850, 920, 980, 1080, 1170]
            )
        )

    def test_historicos_insuficientes(self):
        with self.assertRaises(ValueError):
            validar_datos_historicos([100, 200])

    def test_historicos_vacios(self):
        with self.assertRaises(ValueError):
            validar_datos_historicos([])

    def test_ventas_negativas(self):
        with self.assertRaises(ValueError):
            validar_datos_historicos(
                [100, 200, -300, 400, 500]
            )

    def test_ventas_decimales(self):
        with self.assertRaises(ValueError):
            validar_datos_historicos(
                [100, 200, 300.5, 400, 500]
            )

    def test_ventas_texto(self):
        with self.assertRaises(ValueError):
            validar_datos_historicos(
                [100, 200, "300", 400, 500]
            )

    def test_ventas_booleanas(self):
        with self.assertRaises(ValueError):
            validar_datos_historicos(
                [100, 200, True, 400, 500]
            )

    def test_horizonte_minimo(self):
        self.assertTrue(validar_horizonte(1))

    def test_horizonte_maximo(self):
        self.assertTrue(validar_horizonte(12))

    def test_horizonte_cero(self):
        with self.assertRaises(ValueError):
            validar_horizonte(0)

    def test_horizonte_superior(self):
        with self.assertRaises(ValueError):
            validar_horizonte(13)

    def test_horizonte_decimal(self):
        with self.assertRaises(ValueError):
            validar_horizonte(2.5)


class MinimosCuadradosTest(SimpleTestCase):

    def setUp(self):
        self.ventas = [850, 920, 980, 1080, 1170]

    def test_coeficientes(self):
        resultado = calcular_minimos_cuadrados(
            self.ventas
        )

        self.assertEqual(resultado["a"], Decimal("760"))
        self.assertEqual(resultado["b"], Decimal("80"))

    def test_sumatorias(self):
        resultado = calcular_minimos_cuadrados(
            self.ventas
        )

        self.assertEqual(resultado["n"], 5)
        self.assertEqual(resultado["suma_x"], 15)
        self.assertEqual(resultado["suma_y"], 5000)
        self.assertEqual(resultado["suma_x2"], 55)
        self.assertEqual(resultado["suma_xy"], 15800)
        self.assertEqual(resultado["suma_y2"], 5064600)

    def test_coeficiente_determinacion(self):
        resultado = calcular_minimos_cuadrados(
            self.ventas
        )

        self.assertAlmostEqual(
            resultado["r2"],
            Decimal("0.9907120743"),
            places=10
        )

    def test_tendencia_lineal_perfecta(self):
        resultado = calcular_minimos_cuadrados(
            [100, 200, 300, 400, 500]
        )

        self.assertEqual(resultado["a"], Decimal("0"))
        self.assertEqual(resultado["b"], Decimal("100"))
        self.assertEqual(resultado["r2"], Decimal("1"))

    def test_ventas_constantes(self):
        resultado = calcular_minimos_cuadrados(
            [100, 100, 100, 100, 100]
        )

        self.assertEqual(resultado["a"], Decimal("100"))
        self.assertEqual(resultado["b"], Decimal("0"))
        self.assertIsNone(resultado["r2"])

    def test_tabla_calculo(self):
        resultado = calcular_minimos_cuadrados(
            self.ventas
        )

        self.assertEqual(len(resultado["tabla"]), 5)

        self.assertEqual(
            resultado["tabla"][0]["y_estimada"],
            Decimal("840")
        )


class ProyeccionesTest(SimpleTestCase):

    def setUp(self):
        self.ventas = [850, 920, 980, 1080, 1170]

    def test_proyecciones_referencia(self):
        resultado = generar_proyecciones(
            self.ventas, 3
        )

        unidades = [
            p["unidades"]
            for p in resultado["proyecciones"]
        ]

        self.assertEqual(unidades, [1240, 1320, 1400])

    def test_total_proyectado(self):
        resultado = generar_proyecciones(
            self.ventas, 3
        )

        self.assertEqual(
            resultado["total_proyectado"], 3960
        )

    def test_horizonte_maximo(self):
        resultado = generar_proyecciones(
            self.ventas, 12
        )

        self.assertEqual(
            len(resultado["proyecciones"]), 12
        )

    def test_proyeccion_negativa(self):
        with self.assertRaises(ValueError):
            generar_proyecciones(
                [500, 400, 300, 200, 100], 3
            )

    def test_proyeccion_constante(self):
        resultado = generar_proyecciones(
            [100, 100, 100, 100, 100], 3
        )

        self.assertEqual(
            resultado["total_proyectado"], 300
        )

    def test_proyeccion_cero(self):
        resultado = generar_proyecciones(
            [500, 400, 300, 200, 100], 1
        )

        self.assertEqual(
            resultado["proyecciones"][0]["unidades"],
            0
        )

    def test_redondeo_aritmetico(self):
        resultado = generar_proyecciones(
            [1, 2, 2, 2, 3], 1
        )

        proyeccion = resultado["proyecciones"][0]

        self.assertEqual(
            proyeccion["valor_proyectado"],
            Decimal("3.2")
        )

        self.assertEqual(proyeccion["unidades"], 3)


class ServicioCalculoTest(SimpleTestCase):

    def test_calculo_exitoso(self):
        resultado = ejecutar_calculo(
            [850, 920, 980, 1080, 1170], 3
        )

        self.assertTrue(resultado["exito"])

        self.assertEqual(
            resultado["codigo"],
            "CALCULO_EXITOSO"
        )

    def test_calculo_error(self):
        resultado = ejecutar_calculo([100, 200], 3)

        self.assertFalse(resultado["exito"])

        self.assertEqual(
            resultado["codigo"],
            "ERROR_VALIDACION"
        )

        self.assertIsNone(resultado["datos"])

    def test_serializacion_json(self):
        resultado = ejecutar_calculo(
            [850, 920, 980, 1080, 1170], 3
        )

        contenido = json.dumps(resultado)
        recuperado = json.loads(contenido)

        self.assertEqual(
            recuperado["datos"]["a"], "760"
        )

        self.assertEqual(
            recuperado["datos"]["total_proyectado"],
            3960
        )


from django.urls import reverse
from types import SimpleNamespace
from rest_framework.test import APIClient

from motor.services.periodos import (
    validar_periodos,
    generar_fechas_futuras
)

from motor.services.calculo import (
    ejecutar_calculo_con_periodos
)


class PeriodosTest(SimpleTestCase):

    def setUp(self):
        self.fechas = [
            "2026-01-01",
            "2026-02-01",
            "2026-03-01",
            "2026-04-01",
            "2026-05-01"
        ]

    def test_periodos_mensuales(self):
        self.assertTrue(
            validar_periodos(self.fechas, "mensual")
        )

    def test_periodos_duplicados(self):
        self.fechas[2] = "2026-02-01"

        with self.assertRaises(ValueError):
            validar_periodos(self.fechas, "mensual")

    def test_periodos_no_consecutivos(self):
        self.fechas[2] = "2026-07-01"

        with self.assertRaises(ValueError):
            validar_periodos(self.fechas, "mensual")

    def test_fecha_invalida(self):
        self.fechas[0] = "2026-02-30"

        with self.assertRaises(ValueError):
            validar_periodos(self.fechas, "mensual")

    def test_fechas_futuras_mensuales(self):
        resultado = generar_fechas_futuras(
            "2026-05-01", "mensual", 3
        )

        self.assertEqual(resultado, [
            "2026-06-01",
            "2026-07-01",
            "2026-08-01"
        ])

    def test_fechas_futuras_semanales(self):
        resultado = generar_fechas_futuras(
            "2026-12-07", "semanal", 2
        )

        self.assertEqual(resultado, [
            "2026-12-14",
            "2026-12-21"
        ])

    def test_fechas_futuras_trimestrales(self):
        resultado = generar_fechas_futuras(
            "2026-10-01", "trimestral", 2
        )

        self.assertEqual(resultado, [
            "2027-01-01",
            "2027-04-01"
        ])

    def test_fechas_futuras_anuales(self):
        resultado = generar_fechas_futuras(
            "2026-01-01", "anual", 2
        )

        self.assertEqual(resultado, [
            "2027-01-01",
            "2028-01-01"
        ])

    def test_cambio_de_anio(self):
        resultado = generar_fechas_futuras(
            "2026-12-01", "mensual", 1
        )

        self.assertEqual(resultado, [
            "2027-01-01"
        ])


class MotorAPITest(SimpleTestCase):

    def setUp(self):
        self.client = APIClient()

        self.usuario = SimpleNamespace(
            is_authenticated=True,
            is_active=True,
            username="usuario_pruebas"
        )

        self.client.force_authenticate(
            user=self.usuario
        )

        self.url = reverse("motor:calcular")

        self.datos = {
            "historicos": [
                {
                    "periodo_inicio": "2026-01-01",
                    "unidades": 850
                },
                {
                    "periodo_inicio": "2026-02-01",
                    "unidades": 920
                },
                {
                    "periodo_inicio": "2026-03-01",
                    "unidades": 980
                },
                {
                    "periodo_inicio": "2026-04-01",
                    "unidades": 1080
                },
                {
                    "periodo_inicio": "2026-05-01",
                    "unidades": 1170
                }
            ],
            "tipo_periodo": "mensual",
            "horizonte": 3
        }

    def enviar_solicitud(self):
        return self.client.post(
            self.url,
            self.datos,
            format="json"
        )

    def test_calculo_exitoso(self):
        respuesta = self.enviar_solicitud()

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.data["exito"])

        datos = respuesta.data["datos"]

        self.assertEqual(datos["a"], "760")
        self.assertEqual(datos["b"], "80")
        self.assertEqual(datos["total_proyectado"], 3960)

        unidades = [
            p["unidades"]
            for p in datos["proyecciones"]
        ]

        self.assertEqual(
            unidades, [1240, 1320, 1400]
        )

    def test_historicos_insuficientes(self):
        self.datos["historicos"] = (
            self.datos["historicos"][:2]
        )

        respuesta = self.enviar_solicitud()

        self.assertEqual(respuesta.status_code, 400)
        self.assertFalse(respuesta.data["exito"])

    def test_periodos_no_consecutivos(self):
        self.datos["historicos"][2][
            "periodo_inicio"
        ] = "2026-07-01"

        respuesta = self.enviar_solicitud()

        self.assertEqual(respuesta.status_code, 400)

        self.assertEqual(
            respuesta.data["codigo"],
            "ERROR_VALIDACION"
        )

    def test_horizonte_invalido(self):
        self.datos["horizonte"] = 15

        respuesta = self.enviar_solicitud()

        self.assertEqual(respuesta.status_code, 400)

    def test_ventas_negativas(self):
        self.datos["historicos"][0]["unidades"] = -100

        respuesta = self.enviar_solicitud()

        self.assertEqual(respuesta.status_code, 400)

    def test_tipo_periodo_invalido(self):
        self.datos["tipo_periodo"] = "diario"

        respuesta = self.enviar_solicitud()

        self.assertEqual(respuesta.status_code, 400)

    def test_sin_autenticacion(self):
        cliente = APIClient()

        respuesta = cliente.post(
            self.url,
            self.datos,
            format="json"
        )

        self.assertIn(
            respuesta.status_code, [401, 403]
        )

    def test_metodo_get_no_permitido(self):
        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 405)

    def test_fechas_proyectadas(self):
        respuesta = self.enviar_solicitud()

        self.assertEqual(respuesta.status_code, 200)

        fechas = [
            p["periodo_inicio"]
            for p in respuesta.data["datos"]["proyecciones"]
        ]

        self.assertEqual(fechas, [
            "2026-06-01",
            "2026-07-01",
            "2026-08-01"
        ])

    def test_historicos_desordenados(self):
        self.datos["historicos"].reverse()

        respuesta = self.enviar_solicitud()

        self.assertEqual(respuesta.status_code, 200)

        self.assertEqual(
            respuesta.data["datos"]["total_proyectado"],
            3960
        )
