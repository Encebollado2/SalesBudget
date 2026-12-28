from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Empresa, UsuarioEmpresa
from .roles import asignar_rol


class EmpresaTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="pruebas_empresas",
            password="clave-solo-para-tests"
        )

        asignar_rol(cls.usuario, "analista")

        cls.empresa = Empresa.objects.create(
            nombre="Calzados Andinos",
            unidad_medida="Pares"
        )

        UsuarioEmpresa.objects.create(
            usuario=cls.usuario,
            empresa=cls.empresa
        )

    def setUp(self):
        self.client.force_login(self.usuario)

    def test_listado_muestra_empresa(self):
        response = self.client.get(reverse("empresas:lista"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Calzados Andinos")
        self.assertContains(response, "Pares")
        self.assertContains(response, "USD")

    def test_formulario_registro(self):
        response = self.client.get(reverse("empresas:crear"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nombre de la empresa")

    def test_registro_y_persistencia(self):
        response = self.client.post(
            reverse("empresas:crear"),
            {
                "nombre": "  Distribuidora Sierra  ",
                "unidad_medida": "  Unidades  ",
                "moneda": "USD",
            },
            follow=True
        )

        self.assertRedirects(
            response,
            reverse("empresas:lista")
        )

        empresa = Empresa.objects.get(
            nombre="Distribuidora Sierra"
        )

        self.assertEqual(empresa.unidad_medida, "Unidades")
        self.assertEqual(empresa.moneda, "USD")

        self.assertTrue(
            UsuarioEmpresa.objects.filter(
                usuario=self.usuario,
                empresa=empresa
            ).exists()
        )

        self.assertContains(
            response,
            "Empresa registrada correctamente."
        )
        self.assertContains(response, "Distribuidora Sierra")

    def test_edicion_y_persistencia(self):
        response = self.client.post(
            reverse("empresas:editar", args=[self.empresa.pk]),
            {
                "nombre": "Calzados Andinos",
                "unidad_medida": "Cajas",
                "moneda": "USD",
            },
            follow=True
        )

        self.assertRedirects(response, reverse("empresas:lista"))

        self.empresa.refresh_from_db()

        self.assertEqual(self.empresa.unidad_medida, "Cajas")

        self.assertContains(
            response,
            "Empresa actualizada correctamente."
        )

    def test_campos_obligatorios(self):
        response = self.client.post(
            reverse("empresas:crear"),
            {
                "nombre": " ",
                "unidad_medida": "",
                "moneda": "",
            }
        )

        form = response.context["form"]

        self.assertIn("nombre", form.errors)
        self.assertIn("unidad_medida", form.errors)
        self.assertIn("moneda", form.errors)
        self.assertEqual(Empresa.objects.count(), 1)

    def test_nombre_duplicado(self):
        response = self.client.post(
            reverse("empresas:crear"),
            {
                "nombre": "  CALZADOS ANDINOS  ",
                "unidad_medida": "Pares",
                "moneda": "USD",
            }
        )

        self.assertContains(
            response,
            "Ya existe una empresa con ese nombre."
        )

        self.assertEqual(Empresa.objects.count(), 1)

    def test_moneda_invalida(self):
        response = self.client.post(
            reverse("empresas:crear"),
            {
                "nombre": "Empresa diferente",
                "unidad_medida": "Unidades",
                "moneda": "EUR",
            }
        )

        self.assertIn("moneda", response.context["form"].errors)
        self.assertEqual(Empresa.objects.count(), 1)

    def test_restriccion_duplicado_en_bd(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Empresa.objects.create(
                    nombre="calzados andinos",
                    unidad_medida="Pares"
                )

        self.assertEqual(Empresa.objects.count(), 1)

    def test_requiere_login(self):
        self.client.logout()

        response = self.client.get(reverse("empresas:lista"))

        self.assertRedirects(
            response,
            f"{reverse('empresas:ingresar')}?next="
            f"{reverse('empresas:lista')}"
        )

    def test_usuario_sin_permisos(self):
        otro = get_user_model().objects.create_user(
            username="sin_permisos"
        )

        self.client.force_login(otro)

        self.assertEqual(
            self.client.get(reverse("empresas:lista")).status_code,
            403
        )

        self.assertEqual(
            self.client.get(reverse("empresas:crear")).status_code,
            403
        )

    def test_editar_inexistente(self):
        response = self.client.get(
            reverse("empresas:editar", args=[999999])
        )

        self.assertEqual(response.status_code, 404)

    def test_login_permite_acceso(self):
        self.client.logout()

        response = self.client.post(
            reverse("empresas:ingresar"),
            {
                "username": "pruebas_empresas",
                "password": "clave-solo-para-tests",
            }
        )

        self.assertRedirects(response, reverse("empresas:lista"))

    # Nuevas pruebas de aislamiento y seguridad.

    def test_listado_oculta_empresa_no_asignada(self):
        Empresa.objects.create(
            nombre="Empresa Ajena",
            unidad_medida="Unidades"
        )

        response = self.client.get(reverse("empresas:lista"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Calzados Andinos")
        self.assertNotContains(response, "Empresa Ajena")

    def test_analista_no_edita_empresa_ajena(self):
        ajena = Empresa.objects.create(
            nombre="Empresa Ajena",
            unidad_medida="Unidades"
        )

        url = reverse("empresas:editar", args=[ajena.pk])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

        response = self.client.post(
            url,
            {
                "nombre": "Nombre modificado",
                "unidad_medida": "Cajas",
                "moneda": "USD",
            }
        )

        self.assertEqual(response.status_code, 404)

        ajena.refresh_from_db()

        self.assertEqual(ajena.nombre, "Empresa Ajena")

    def test_gerente_solo_consulta(self):
        gerente = get_user_model().objects.create_user(
            username="gerente_prueba"
        )

        asignar_rol(gerente, "gerente")

        UsuarioEmpresa.objects.create(
            usuario=gerente,
            empresa=self.empresa
        )

        self.client.force_login(gerente)

        response = self.client.get(reverse("empresas:lista"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Calzados Andinos")

        response = self.client.get(reverse("empresas:crear"))

        self.assertEqual(response.status_code, 403)

        response = self.client.post(
            reverse("empresas:editar", args=[self.empresa.pk]),
            {
                "nombre": "Empresa modificada",
                "unidad_medida": "Cajas",
                "moneda": "USD",
            }
        )

        self.assertEqual(response.status_code, 403)

        self.empresa.refresh_from_db()

        self.assertEqual(self.empresa.nombre, "Calzados Andinos")

    def test_administrador_consulta_todas(self):
        admin = get_user_model().objects.create_user(
            username="admin_prueba"
        )

        asignar_rol(admin, "administrador")

        Empresa.objects.create(
            nombre="Empresa Adicional",
            unidad_medida="Unidades"
        )

        self.client.force_login(admin)

        response = self.client.get(reverse("empresas:lista"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Calzados Andinos")
        self.assertContains(response, "Empresa Adicional")

    def test_usuario_sin_rol_con_permisos_directos(self):
        usuario = get_user_model().objects.create_user(
            username="usuario_sin_rol"
        )

        usuario.user_permissions.set(
            Permission.objects.filter(
                content_type__app_label="empresas",
                codename__in=[
                    "view_empresa",
                    "add_empresa",
                    "change_empresa"
                ]
            )
        )

        UsuarioEmpresa.objects.create(
            usuario=usuario,
            empresa=self.empresa
        )

        self.client.force_login(usuario)

        response = self.client.get(reverse("empresas:lista"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Calzados Andinos")

        response = self.client.get(reverse("empresas:crear"))

        self.assertEqual(response.status_code, 403)

        response = self.client.get(
            reverse("empresas:editar", args=[self.empresa.pk])
        )

        self.assertEqual(response.status_code, 403)