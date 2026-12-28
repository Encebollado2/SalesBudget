from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Empresa
from .roles import asignar_rol


class AdminAccesoTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        User = get_user_model()

        cls.analista = User.objects.create_user(
            username="analista_staff",
            is_staff=True
        )

        cls.gerente = User.objects.create_user(
            username="gerente_staff",
            is_staff=True
        )

        cls.administrador = User.objects.create_user(
            username="administrador_staff",
            is_staff=True
        )

        cls.administrador_sin_staff = User.objects.create_user(
            username="administrador_normal",
            is_staff=False
        )

        cls.sin_rol = User.objects.create_user(
            username="staff_sin_rol",
            is_staff=True
        )

        cls.superusuario = User.objects.create_superuser(
            username="superusuario_prueba",
            password="clave-solo-para-tests"
        )

        asignar_rol(cls.analista, "analista")
        asignar_rol(cls.gerente, "gerente")
        asignar_rol(cls.administrador, "administrador")
        asignar_rol(
            cls.administrador_sin_staff,
            "administrador"
        )

        cls.empresa = Empresa.objects.create(
            nombre="Empresa Privada",
            unidad_medida="Unidades"
        )

    def comprobar_acceso_denegado(self, usuario, url):
        self.client.force_login(usuario)

        response = self.client.get(url)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            response.url.startswith(reverse("admin:login"))
        )

    def test_analista_staff_no_accede_admin(self):

        urls = [
            reverse("admin:index"),
            reverse("admin:empresas_empresa_changelist"),
            reverse(
                "admin:empresas_empresa_change",
                args=[self.empresa.pk]
            ),
        ]

        for url in urls:
            self.comprobar_acceso_denegado(
                self.analista,
                url
            )

    def test_gerente_staff_no_accede_admin(self):

        self.comprobar_acceso_denegado(
            self.gerente,
            reverse("admin:presupuestos_escenario_changelist")
        )

    def test_usuario_staff_sin_rol_no_accede_admin(self):

        self.comprobar_acceso_denegado(
            self.sin_rol,
            reverse("admin:index")
        )

    def test_administrador_staff_accede_admin(self):

        self.client.force_login(self.administrador)

        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, 200)

        response = self.client.get(
            reverse("admin:empresas_empresa_changelist")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Empresa Privada")

    def test_administrador_sin_staff_no_accede_admin(self):

        self.comprobar_acceso_denegado(
            self.administrador_sin_staff,
            reverse("admin:index")
        )

    def test_superusuario_accede_admin(self):

        self.client.force_login(self.superusuario)

        response = self.client.get(
            reverse("admin:index")
        )

        self.assertEqual(response.status_code, 200)