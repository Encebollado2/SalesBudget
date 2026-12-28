from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from empresas.models import Empresa, UsuarioEmpresa
from empresas.roles import asignar_rol

from presupuestos.models import (
    Escenario,
    Calculo,
    Distribucion,
)


class CalculosAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()

        cls.analista = User.objects.create_user(
            username="analista_calculos"
        )

        cls.gerente = User.objects.create_user(
            username="gerente_calculos"
        )

        cls.analista_externo = User.objects.create_user(
            username="analista_externo"
        )

        asignar_rol(cls.analista, "analista")
        asignar_rol(cls.gerente, "gerente")
        asignar_rol(cls.analista_externo, "analista")

        cls.empresa = Empresa.objects.create(
            nombre="Calzados Andinos",
            unidad_medida="Pares"
        )

        cls.empresa_externa = Empresa.objects.create(
            nombre="Empresa externa",
            unidad_medida="Unidades"
        )

        UsuarioEmpresa.objects.create(
            usuario=cls.analista,
            empresa=cls.empresa
        )

        UsuarioEmpresa.objects.create(
            usuario=cls.gerente,
            empresa=cls.empresa
        )

        UsuarioEmpresa.objects.create(
            usuario=cls.analista_externo,
            empresa=cls.empresa_externa
        )

        cls.escenario = Escenario.objects.create(
            empresa=cls.empresa,
            nombre="Presupuesto 2027",
            tipo_periodo="mensual",
            horizonte=3
        )

    def setUp(self):
        self.autenticar(self.analista)

        self.historicos = [
            {"periodo_inicio": "2026-08-01", "unidades": 840},
            {"periodo_inicio": "2026-09-01", "unidades": 920},
            {"periodo_inicio": "2026-10-01", "unidades": 1000},
            {"periodo_inicio": "2026-11-01", "unidades": 1080},
            {"periodo_inicio": "2026-12-01", "unidades": 1160},
        ]

        self.lineas = [
            {
                "nombre": "Damas",
                "orden": 1,
                "participacion": "60.00",
                "precio": "25.50"
            },
            {
                "nombre": "Caballeros",
                "orden": 2,
                "participacion": "40.00",
                "precio": "20.00"
            }
        ]

        self.assertEqual(
            self.guardar_historicos(self.historicos).status_code,
            200
        )

        self.assertEqual(
            self.guardar_lineas(self.lineas).status_code,
            200
        )

    def autenticar(self, usuario):
        token, _ = Token.objects.get_or_create(
            user=usuario
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}"
        )

    def revision(self):
        self.escenario.refresh_from_db()
        return self.escenario.revision_entradas

    def url_calculos(self):
        return reverse(
            "api:calculos-lista",
            args=[self.escenario.pk]
        )

    def url_detalle(self, calculo_id):
        return reverse(
            "api:calculos-detalle",
            args=[calculo_id]
        )

    def url_resumen(self, calculo_id):
        return reverse(
            "api:calculos-resumen",
            args=[calculo_id]
        )

    def guardar_historicos(self, historicos):
        return self.client.put(
            reverse(
                "api:historicos",
                args=[self.escenario.pk]
            ),
            {
                "revision_entradas": self.revision(),
                "historicos": historicos
            },
            format="json"
        )

    def guardar_lineas(self, lineas):
        return self.client.put(
            reverse(
                "api:lineas",
                args=[self.escenario.pk]
            ),
            {
                "revision_entradas": self.revision(),
                "lineas": lineas
            },
            format="json"
        )

    def generar(self, revision=None):
        return self.client.post(
            self.url_calculos(),
            {
                "revision_entradas": (
                    self.revision()
                    if revision is None else revision
                )
            },
            format="json"
        )

    def generar_exitoso(self):
        response = self.generar()

        self.assertEqual(
            response.status_code,
            201,
            response.data
        )

        return response.data["datos"]["id"]

    # -----------------------------------------
    # GENERACIÓN Y PERSISTENCIA
    # -----------------------------------------

    def test_generar_calculo_y_persistir_resultados(self):
        revision = self.revision()
        calculo_id = self.generar_exitoso()

        calculo = Calculo.objects.get(pk=calculo_id)

        self.assertEqual(calculo.escenario, self.escenario)
        self.assertEqual(calculo.total_proyectado, 3960)
        self.assertEqual(calculo.periodos.count(), 3)
        self.assertEqual(calculo.lineas.count(), 2)

        self.assertEqual(
            Distribucion.objects.filter(
                periodo_proyectado__calculo=calculo
            ).count(),
            6
        )

        self.assertEqual(self.revision(), revision)

    def test_historial_vacio(self):
        response = self.client.get(
            self.url_calculos()
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["datos"], [])

    def test_generar_varios_calculos_conserva_historial(self):
        primero = self.generar_exitoso()
        segundo = self.generar_exitoso()

        self.assertNotEqual(primero, segundo)

        response = self.client.get(
            self.url_calculos()
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["datos"]), 2)

        self.assertEqual(
            {item["id"] for item in response.data["datos"]},
            {primero, segundo}
        )

    def test_consultar_detalle_calculo(self):
        calculo_id = self.generar_exitoso()

        response = self.client.get(
            self.url_detalle(calculo_id)
        )

        self.assertEqual(response.status_code, 200)

        datos = response.data["datos"]

        self.assertEqual(datos["id"], calculo_id)
        self.assertEqual(Decimal(str(datos["a"])), Decimal("760"))
        self.assertEqual(Decimal(str(datos["b"])), Decimal("80"))
        self.assertEqual(Decimal(str(datos["r2"])), Decimal("1"))

        self.assertEqual(
            [periodo["unidades"] for periodo in datos["periodos"]],
            [1240, 1320, 1400]
        )

    def test_resumen_ventas_brutas(self):
        calculo_id = self.generar_exitoso()

        response = self.client.get(
            self.url_resumen(calculo_id)
        )

        self.assertEqual(response.status_code, 200)

        datos = response.data["datos"]

        self.assertEqual(datos["total_unidades"], 3960)

        self.assertEqual(
            Decimal(str(datos["total_ventas_brutas"])),
            Decimal("92268.00")
        )

        self.assertEqual(datos["moneda"], "USD")

    # -----------------------------------------
    # VALIDACIONES
    # -----------------------------------------

    def test_rechaza_historicos_insuficientes(self):
        response = self.guardar_historicos(
            self.historicos[:4]
        )

        self.assertEqual(response.status_code, 200)

        response = self.generar()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Calculo.objects.count(), 0)

    def test_rechaza_participaciones_incompletas(self):
        lineas = [
            dict(self.lineas[0]),
            dict(self.lineas[1])
        ]

        lineas[1]["participacion"] = "30.00"

        response = self.guardar_lineas(lineas)

        self.assertEqual(response.status_code, 200)

        response = self.generar()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Calculo.objects.count(), 0)

    def test_rechaza_revision_desactualizada(self):
        response = self.generar(
            revision=self.revision() + 1
        )

        self.assertEqual(response.status_code, 409)

        self.assertEqual(
            response.data["codigo"],
            "REVISION_DESACTUALIZADA"
        )

        self.assertEqual(Calculo.objects.count(), 0)

    def test_rechaza_payload_invalido(self):
        for datos in (
            {},
            {"revision_entradas": True},
            {"revision_entradas": -1},
            {
                "revision_entradas": self.revision(),
                "campo_desconocido": 123
            }
        ):
            with self.subTest(datos=datos):
                response = self.client.post(
                    self.url_calculos(),
                    datos,
                    format="json"
                )

                self.assertEqual(response.status_code, 400)

        self.assertEqual(Calculo.objects.count(), 0)

    # -----------------------------------------
    # SEGURIDAD Y PERMISOS
    # -----------------------------------------

    def test_gerente_consulta_pero_no_calcula(self):
        calculo_id = self.generar_exitoso()

        self.autenticar(self.gerente)

        for url in (
            self.url_calculos(),
            self.url_detalle(calculo_id),
            self.url_resumen(calculo_id)
        ):
            self.assertEqual(
                self.client.get(url).status_code,
                200
            )

        self.assertEqual(
            self.generar().status_code,
            403
        )

    def test_aislamiento_entre_empresas(self):
        calculo_id = self.generar_exitoso()

        self.autenticar(self.analista_externo)

        for url in (
            self.url_calculos(),
            self.url_detalle(calculo_id),
            self.url_resumen(calculo_id)
        ):
            self.assertEqual(
                self.client.get(url).status_code,
                404
            )

        self.assertEqual(
            self.generar().status_code,
            404
        )

    def test_requiere_autenticacion(self):
        self.client.credentials()

        response = self.client.get(
            self.url_calculos()
        )

        self.assertEqual(response.status_code, 401)

    def test_usuario_sin_rol_no_accede(self):
        usuario = get_user_model().objects.create_user(
            username="usuario_sin_rol"
        )

        UsuarioEmpresa.objects.create(
            usuario=usuario,
            empresa=self.empresa
        )

        self.autenticar(usuario)

        response = self.client.get(
            self.url_calculos()
        )

        self.assertEqual(response.status_code, 403)

    # -----------------------------------------
    # CONSERVACIÓN DE RESULTADOS HISTÓRICOS
    # -----------------------------------------

    def test_calculo_anterior_conserva_precios_y_resultados(self):
        anterior_id = self.generar_exitoso()

        lineas = [
            dict(self.lineas[0]),
            dict(self.lineas[1])
        ]

        lineas[0]["precio"] = "30.00"

        response = self.guardar_lineas(lineas)
        self.assertEqual(response.status_code, 200)

        nuevo_id = self.generar_exitoso()

        anterior = self.client.get(
            self.url_resumen(anterior_id)
        ).data["datos"]

        nuevo = self.client.get(
            self.url_resumen(nuevo_id)
        ).data["datos"]

        self.assertFalse(anterior["vigente"])
        self.assertTrue(nuevo["vigente"])

        self.assertEqual(
            Decimal(str(anterior["total_ventas_brutas"])),
            Decimal("92268.00")
        )

        self.assertEqual(
            Decimal(str(nuevo["total_ventas_brutas"])),
            Decimal("102960.00")
        )

        self.assertEqual(Calculo.objects.count(), 2)