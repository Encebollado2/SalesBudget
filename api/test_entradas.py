from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from empresas.models import Empresa, UsuarioEmpresa
from empresas.roles import asignar_rol
from presupuestos.models import Escenario


class EntradasAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()

        cls.analista = User.objects.create_user(
            username="analista_entradas"
        )

        cls.gerente = User.objects.create_user(
            username="gerente_entradas"
        )

        asignar_rol(cls.analista, "analista")
        asignar_rol(cls.gerente, "gerente")

        cls.empresa = Empresa.objects.create(
            nombre="Calzados Andinos",
            unidad_medida="Pares"
        )

        cls.otra_empresa = Empresa.objects.create(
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

        cls.escenario = Escenario.objects.create(
            empresa=cls.empresa,
            nombre="Presupuesto 2027",
            tipo_periodo="mensual",
            horizonte=3
        )

        cls.escenario_externo = Escenario.objects.create(
            empresa=cls.otra_empresa,
            nombre="Presupuesto externo",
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

    def autenticar(self, usuario):
        token, _ = Token.objects.get_or_create(
            user=usuario
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}"
        )

    def revision(self, escenario=None):
        escenario = escenario or self.escenario
        escenario.refresh_from_db()
        return escenario.revision_entradas

    def url_historicos(self, escenario=None):
        escenario = escenario or self.escenario

        return reverse(
            "api:historicos",
            args=[escenario.pk]
        )

    def url_lineas(self, escenario=None):
        escenario = escenario or self.escenario

        return reverse(
            "api:lineas",
            args=[escenario.pk]
        )

    def guardar_historicos(
        self, historicos, revision=None, escenario=None
    ):
        escenario = escenario or self.escenario

        return self.client.put(
            self.url_historicos(escenario),
            {
                "revision_entradas": (
                    self.revision(escenario)
                    if revision is None else revision
                ),
                "historicos": historicos
            },
            format="json"
        )

    def guardar_lineas(
        self, lineas, revision=None, escenario=None
    ):
        escenario = escenario or self.escenario

        return self.client.put(
            self.url_lineas(escenario),
            {
                "revision_entradas": (
                    self.revision(escenario)
                    if revision is None else revision
                ),
                "lineas": lineas
            },
            format="json"
        )

    # -----------------------------------------
    # VENTAS HISTÓRICAS
    # -----------------------------------------

    def test_consultar_historicos_vacios(self):
        response = self.client.get(
            self.url_historicos()
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["datos"]["historicos"], []
        )

    def test_guardar_y_reemplazar_historicos(self):
        revision = self.revision()

        response = self.guardar_historicos(
            self.historicos[:2]
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.escenario.ventas.count(), 2)
        self.assertEqual(self.revision(), revision + 1)

        response = self.guardar_historicos(
            self.historicos
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.escenario.ventas.count(), 5)
        self.assertEqual(self.revision(), revision + 2)

    def test_historicos_invalidos_no_modifican_datos(self):
        self.assertEqual(
            self.guardar_historicos(
                self.historicos
            ).status_code,
            200
        )

        revision = self.revision()

        invalidos = [
            {
                "periodo_inicio": "2026-08-01",
                "unidades": -100
            }
        ]

        response = self.guardar_historicos(invalidos)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.escenario.ventas.count(), 5)
        self.assertEqual(self.revision(), revision)

    def test_historicos_revision_desactualizada(self):
        revision = self.revision()

        response = self.guardar_historicos(
            self.historicos,
            revision=revision + 1
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.data["codigo"],
            "REVISION_DESACTUALIZADA"
        )
        self.assertEqual(self.escenario.ventas.count(), 0)
        self.assertEqual(self.revision(), revision)

    def test_historicos_de_empresa_no_asignada(self):
        response = self.client.get(
            self.url_historicos(self.escenario_externo)
        )

        self.assertEqual(response.status_code, 404)

        response = self.guardar_historicos(
            self.historicos,
            escenario=self.escenario_externo
        )

        self.assertEqual(response.status_code, 404)

    def test_gerente_solo_consulta_historicos(self):
        self.autenticar(self.gerente)

        response = self.client.get(
            self.url_historicos()
        )

        self.assertEqual(response.status_code, 200)

        response = self.guardar_historicos(
            self.historicos
        )

        self.assertEqual(response.status_code, 403)

    # -----------------------------------------
    # LÍNEAS DE PRODUCTO
    # -----------------------------------------

    def test_consultar_lineas_vacias(self):
        response = self.client.get(
            self.url_lineas()
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["datos"]["lineas"], []
        )

    def test_guardar_lineas_modo_manual(self):
        revision = self.revision()

        response = self.guardar_lineas(self.lineas)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["datos"]["modo"], "manual"
        )
        self.assertEqual(self.escenario.lineas.count(), 2)
        self.assertEqual(self.revision(), revision + 1)

        linea = self.escenario.lineas.get(nombre="Damas")

        self.assertEqual(
            linea.participacion, Decimal("60.00")
        )
        self.assertEqual(
            linea.precio, Decimal("25.50")
        )

    def test_guardar_lineas_modo_automatico(self):
        lineas = [
            {
                "nombre": "Damas",
                "orden": 1,
                "unidades_vendidas": 600,
                "precio": "25.50"
            },
            {
                "nombre": "Caballeros",
                "orden": 2,
                "unidades_vendidas": 400,
                "precio": "20.00"
            }
        ]

        response = self.guardar_lineas(lineas)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["datos"]["modo"],
            "automatico"
        )

        damas = self.escenario.lineas.get(nombre="Damas")
        caballeros = self.escenario.lineas.get(
            nombre="Caballeros"
        )

        self.assertEqual(
            damas.participacion, Decimal("60.00")
        )

        self.assertEqual(
            caballeros.participacion, Decimal("40.00")
        )

    def test_lineas_modo_mixto_no_modifica_datos(self):
        self.assertEqual(
            self.guardar_lineas(self.lineas).status_code,
            200
        )

        revision = self.revision()

        mixtas = [
            self.lineas[0],
            {
                "nombre": "Caballeros",
                "orden": 2,
                "unidades_vendidas": 400,
                "precio": "20.00"
            }
        ]

        response = self.guardar_lineas(mixtas)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.escenario.lineas.count(), 2)
        self.assertEqual(self.revision(), revision)

    def test_lineas_revision_desactualizada(self):
        revision = self.revision()

        response = self.guardar_lineas(
            self.lineas,
            revision=revision + 1
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.data["codigo"],
            "REVISION_DESACTUALIZADA"
        )
        self.assertEqual(self.escenario.lineas.count(), 0)
        self.assertEqual(self.revision(), revision)

    def test_lineas_de_empresa_no_asignada(self):
        response = self.client.get(
            self.url_lineas(self.escenario_externo)
        )

        self.assertEqual(response.status_code, 404)

        response = self.guardar_lineas(
            self.lineas,
            escenario=self.escenario_externo
        )

        self.assertEqual(response.status_code, 404)

    def test_gerente_solo_consulta_lineas(self):
        self.autenticar(self.gerente)

        response = self.client.get(self.url_lineas())

        self.assertEqual(response.status_code, 200)

        response = self.guardar_lineas(self.lineas)

        self.assertEqual(response.status_code, 403)

    def test_revision_obligatoria(self):
        revision = self.revision()

        response = self.client.put(
            self.url_historicos(),
            {"historicos": self.historicos},
            format="json"
        )

        self.assertEqual(response.status_code, 400)

        response = self.client.put(
            self.url_lineas(),
            {"lineas": self.lineas},
            format="json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.revision(), revision)