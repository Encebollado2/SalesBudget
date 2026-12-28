from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from empresas.models import Empresa, UsuarioEmpresa
from empresas.roles import asignar_rol
from presupuestos.models import Escenario


class EmpresasEscenariosAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.analista = User.objects.create_user(
            username="analista_api"
        )

        cls.gerente = User.objects.create_user(
            username="gerente_api"
        )

        cls.admin = User.objects.create_user(
            username="admin_api"
        )

        cls.sin_rol = User.objects.create_user(
            username="sin_rol_api"
        )

        cls.superusuario = User.objects.create_superuser(
            username="superusuario_api",
            password="clave-solo-para-tests"
        )

        asignar_rol(cls.analista, "analista")
        asignar_rol(cls.gerente, "gerente")
        asignar_rol(cls.admin, "administrador")

        cls.empresa = Empresa.objects.create(
            nombre="Calzados Andinos",
            unidad_medida="Pares"
        )

        cls.empresa_ajena = Empresa.objects.create(
            nombre="Empresa Privada",
            unidad_medida="Unidades"
        )

        for usuario in (
            cls.analista,
            cls.gerente,
            cls.sin_rol
        ):
            UsuarioEmpresa.objects.create(
                usuario=usuario,
                empresa=cls.empresa
            )

        cls.escenario = Escenario.objects.create(
            empresa=cls.empresa,
            nombre="Presupuesto 2027",
            tipo_periodo="mensual",
            horizonte=3
        )

        cls.escenario_ajeno = Escenario.objects.create(
            empresa=cls.empresa_ajena,
            nombre="Presupuesto Privado",
            tipo_periodo="mensual",
            horizonte=6
        )

    def autenticar(self, usuario):

        token, _ = Token.objects.get_or_create(
            user=usuario
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}"
        )

        return token

    def test_empresas_sin_token(self):

        respuesta = self.client.get(
            reverse("api:empresas-lista")
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_empresas_token_expirado(self):

        token = self.autenticar(self.analista)

        Token.objects.filter(key=token.key).update(
            created=timezone.now() - timedelta(hours=25)
        )

        respuesta = self.client.get(
            reverse("api:empresas-lista")
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_analista_lista_empresas_asignadas(self):

        self.autenticar(self.analista)

        respuesta = self.client.get(
            reverse("api:empresas-lista")
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )

        self.assertTrue(respuesta.data["exito"])

        empresas = respuesta.data["datos"]

        self.assertEqual(len(empresas), 1)
        self.assertEqual(
            empresas[0]["id"],
            self.empresa.pk
        )

    def test_detalle_empresa_autorizada(self):

        self.autenticar(self.analista)

        respuesta = self.client.get(
            reverse(
                "api:empresas-detalle",
                args=[self.empresa.pk]
            )
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            respuesta.data["datos"]["nombre"],
            "Calzados Andinos"
        )

    def test_detalle_empresa_no_autorizada(self):

        self.autenticar(self.analista)

        respuesta = self.client.get(
            reverse(
                "api:empresas-detalle",
                args=[self.empresa_ajena.pk]
            )
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_gerente_solo_ve_empresas_asignadas(self):

        self.autenticar(self.gerente)

        respuesta = self.client.get(
            reverse("api:empresas-lista")
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            len(respuesta.data["datos"]),
            1
        )

        self.assertEqual(
            respuesta.data["datos"][0]["id"],
            self.empresa.pk
        )

    def test_administrador_ve_todas_las_empresas(self):

        self.autenticar(self.admin)

        respuesta = self.client.get(
            reverse("api:empresas-lista")
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )

        ids = {
            empresa["id"]
            for empresa in respuesta.data["datos"]
        }

        self.assertEqual(
            ids,
            {
                self.empresa.pk,
                self.empresa_ajena.pk
            }
        )

    def test_superusuario_ve_todas_las_empresas(self):

        self.autenticar(self.superusuario)

        respuesta = self.client.get(
            reverse("api:empresas-lista")
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            len(respuesta.data["datos"]),
            2
        )

    def test_usuario_sin_rol_no_accede(self):

        self.autenticar(self.sin_rol)

        respuesta = self.client.get(
            reverse("api:empresas-lista")
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_listar_escenarios_empresa_autorizada(self):

        self.autenticar(self.analista)

        respuesta = self.client.get(
            reverse(
                "api:escenarios-lista",
                args=[self.empresa.pk]
            )
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )

        escenarios = respuesta.data["datos"]

        self.assertEqual(len(escenarios), 1)

        self.assertEqual(
            escenarios[0]["id"],
            self.escenario.pk
        )

    def test_listar_escenarios_empresa_ajena(self):

        self.autenticar(self.analista)

        respuesta = self.client.get(
            reverse(
                "api:escenarios-lista",
                args=[self.empresa_ajena.pk]
            )
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_detalle_escenario_autorizado(self):

        self.autenticar(self.analista)

        respuesta = self.client.get(
            reverse(
                "api:escenarios-detalle",
                args=[self.escenario.pk]
            )
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )

        datos = respuesta.data["datos"]

        self.assertEqual(datos["id"], self.escenario.pk)
        self.assertEqual(datos["empresa_id"], self.empresa.pk)
        self.assertEqual(datos["horizonte"], 3)

        self.assertEqual(
            datos["revision_entradas"],
            self.escenario.revision_entradas
        )

    def test_detalle_escenario_ajeno(self):

        self.autenticar(self.analista)

        respuesta = self.client.get(
            reverse(
                "api:escenarios-detalle",
                args=[self.escenario_ajeno.pk]
            )
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_gerente_consulta_escenario_autorizado(self):

        self.autenticar(self.gerente)

        respuesta = self.client.get(
            reverse(
                "api:escenarios-detalle",
                args=[self.escenario.pk]
            )
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )

        respuesta = self.client.get(
            reverse(
                "api:escenarios-detalle",
                args=[self.escenario_ajeno.pk]
            )
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_404_NOT_FOUND
        )