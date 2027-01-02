"""Pruebas de los endpoints de reportes PDF (S3-04): roles, empresas y respuesta."""
from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from empresas.models import Empresa, UsuarioEmpresa
from empresas.roles import asignar_rol

from presupuestos.models import Escenario
from presupuestos.test_reportes import preparar_calculo


class ReportesAPITests(APITestCase):

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.administrador = User.objects.create_user(username="admin_reportes")
        cls.analista = User.objects.create_user(username="analista_reportes")
        cls.gerente = User.objects.create_user(username="gerente_reportes")
        cls.gerente_externo = User.objects.create_user(username="gerente_externo")

        asignar_rol(cls.administrador, "administrador")
        asignar_rol(cls.analista, "analista")
        asignar_rol(cls.gerente, "gerente")
        asignar_rol(cls.gerente_externo, "gerente")

        cls.empresa = Empresa.objects.create(nombre="Calzados Andinos", unidad_medida="Pares")
        empresa_externa = Empresa.objects.create(nombre="Empresa externa", unidad_medida="Unidades")

        UsuarioEmpresa.objects.create(usuario=cls.analista, empresa=cls.empresa)
        UsuarioEmpresa.objects.create(usuario=cls.gerente, empresa=cls.empresa)
        UsuarioEmpresa.objects.create(usuario=cls.gerente_externo, empresa=empresa_externa)

        escenario = Escenario.objects.create(empresa=cls.empresa, nombre="Jun-Ago 2027", horizonte=3)
        cls.calculo = preparar_calculo(escenario)

    def autenticar(self, usuario):
        token, _ = Token.objects.get_or_create(user=usuario)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def url(self, tipo, calculo_id=None):
        return reverse(f"api:reporte-{tipo}", args=[calculo_id or self.calculo.pk])

    def assertPdf(self, response, tipo, modo="attachment"):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertEqual(
            response["Content-Disposition"],
            f'{modo}; filename="reporte-{tipo}-calculo-{self.calculo.pk}.pdf"',
        )

    def test_gerente_descarga_ejecutivo(self):
        self.autenticar(self.gerente)
        self.assertPdf(self.client.get(self.url("ejecutivo")), "ejecutivo")

    def test_administrador_descarga_ejecutivo(self):
        self.autenticar(self.administrador)
        self.assertPdf(self.client.get(self.url("ejecutivo")), "ejecutivo")

    def test_analista_no_descarga_ejecutivo(self):
        self.autenticar(self.analista)
        response = self.client.get(self.url("ejecutivo"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["codigo"], "PERMISO_DENEGADO")
        self.assertFalse(response.data["exito"])

    def test_tres_roles_descargan_empresarial(self):
        for usuario in (self.administrador, self.analista, self.gerente):
            with self.subTest(usuario=usuario.username):
                self.autenticar(usuario)
                self.assertPdf(self.client.get(self.url("empresarial")), "empresarial")

    def test_ver_en_navegador(self):
        self.autenticar(self.gerente)
        self.assertPdf(self.client.get(self.url("empresarial"), {"ver": "1"}), "empresarial", modo="inline")

    def test_empresa_no_asignada_responde_404(self):
        self.autenticar(self.gerente_externo)
        for tipo in ("ejecutivo", "empresarial"):
            with self.subTest(tipo=tipo):
                self.assertEqual(self.client.get(self.url(tipo)).status_code, 404)

    def test_calculo_inexistente_responde_404(self):
        self.autenticar(self.administrador)
        self.assertEqual(self.client.get(self.url("empresarial", 999999)).status_code, 404)

    def test_sin_autenticacion_responde_401(self):
        for tipo in ("ejecutivo", "empresarial"):
            with self.subTest(tipo=tipo):
                self.assertEqual(self.client.get(self.url(tipo)).status_code, 401)
