from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from empresas.models import Empresa, UsuarioEmpresa
from empresas.roles import asignar_rol
from presupuestos.models import Escenario


class EscrituraEscenariosTests(APITestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.analista = User.objects.create_user(
            username="analista_escritura"
        )

        cls.gerente = User.objects.create_user(
            username="gerente_escritura"
        )

        asignar_rol(cls.analista, "analista")
        asignar_rol(cls.gerente, "gerente")

        cls.empresa = Empresa.objects.create(
            nombre="Calzados Andinos",
            unidad_medida="Pares"
        )

        cls.ajena = Empresa.objects.create(
            nombre="Empresa Privada",
            unidad_medida="Unidades"
        )

        for usuario in (cls.analista, cls.gerente):

            UsuarioEmpresa.objects.create(
                usuario=usuario,
                empresa=cls.empresa
            )

        cls.escenario = Escenario.objects.create(
            empresa=cls.empresa,
            nombre="Plan Base",
            tipo_periodo="mensual",
            horizonte=3
        )

        cls.escenario_ajeno = Escenario.objects.create(
            empresa=cls.ajena,
            nombre="Plan Privado",
            tipo_periodo="mensual",
            horizonte=3
        )

    def setUp(self):

        self.autenticar(self.analista)

    def autenticar(self, usuario):

        token, _ = Token.objects.get_or_create(
            user=usuario
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}"
        )

    def crear(self, empresa=None, **datos):

        empresa = empresa or self.empresa

        valores = {
            "nombre": "Nuevo presupuesto",
            "tipo_periodo": "mensual",
            "horizonte": 3,
        }

        valores.update(datos)

        return self.client.post(
            reverse(
                "api:escenarios-lista",
                args=[empresa.pk]
            ),
            valores,
            format="json"
        )

    def editar(self, escenario=None, **datos):

        escenario = escenario or self.escenario

        return self.client.patch(
            reverse(
                "api:escenarios-detalle",
                args=[escenario.pk]
            ),
            datos,
            format="json"
        )

    def test_crear_escenario_autorizado(self):

        respuesta = self.crear()

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_201_CREATED
        )

        escenario = Escenario.objects.get(
            pk=respuesta.data["datos"]["id"]
        )

        self.assertEqual(escenario.empresa, self.empresa)
        self.assertEqual(escenario.nombre, "Nuevo presupuesto")

    def test_crear_en_empresa_ajena(self):

        respuesta = self.crear(empresa=self.ajena)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.assertEqual(
            self.ajena.escenarios.count(),
            1
        )

    def test_gerente_no_crea(self):

        self.autenticar(self.gerente)

        respuesta = self.crear()

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_horizonte_invalido(self):

        respuesta = self.crear(horizonte=13)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertIn(
            "horizonte",
            respuesta.data["errores"]
        )

    def test_nombre_duplicado(self):

        respuesta = self.crear(nombre="  plan base  ")

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertIn(
            "nombre",
            respuesta.data["errores"]
        )

    def test_editar_incrementa_revision(self):

        revision_anterior = self.escenario.revision_entradas

        respuesta = self.editar(horizonte=6)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )

        self.escenario.refresh_from_db()

        self.assertEqual(self.escenario.horizonte, 6)

        self.assertEqual(
            self.escenario.revision_entradas,
            revision_anterior + 1
        )

    def test_editar_escenario_ajeno(self):

        respuesta = self.editar(
            escenario=self.escenario_ajeno,
            horizonte=8
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.escenario_ajeno.refresh_from_db()

        self.assertEqual(
            self.escenario_ajeno.horizonte,
            3
        )

    def test_gerente_no_edita(self):

        self.autenticar(self.gerente)

        respuesta = self.editar(horizonte=6)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_403_FORBIDDEN
        )

    def test_no_permite_cambiar_empresa(self):

        respuesta = self.editar(
            empresa_id=self.ajena.pk,
            horizonte=6
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.escenario.refresh_from_db()

        self.assertEqual(
            self.escenario.empresa,
            self.empresa
        )

    def test_revision_no_coincide(self):

        respuesta = self.editar(
            horizonte=6,
            revision_entradas=(
                self.escenario.revision_entradas + 1
            )
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_409_CONFLICT
        )

        self.escenario.refresh_from_db()

        self.assertEqual(self.escenario.horizonte, 3)