from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from empresas.models import Empresa, UsuarioEmpresa
from empresas.roles import asignar_rol
from presupuestos.models import Escenario


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(username="planificador")
        asignar_rol(cls.usuario, "administrador")
        empresa = Empresa.objects.create(nombre="Empresa de prueba", unidad_medida="Pares")
        Empresa.objects.create(nombre="Segunda empresa", unidad_medida="Cajas")
        Escenario.objects.create(empresa=empresa, nombre="Mensual de prueba", tipo_periodo="mensual")
        Escenario.objects.create(empresa=empresa, nombre="Trimestral de prueba", tipo_periodo="trimestral")

    def test_requiere_sesion(self):
        response = self.client.get(reverse("inicio"))
        self.assertRedirects(response, f"{reverse('empresas:ingresar')}?next=/")

    def test_indicadores_reales(self):
        self.client.force_login(self.usuario)
        response = self.client.get(reverse("inicio"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_empresas"], 2)
        self.assertEqual(response.context["total_escenarios"], 2)
        self.assertEqual(response.context["empresas_con_escenarios"], 1)
        self.assertEqual([f["cantidad"] for f in response.context["frecuencias"]], [0, 1, 1, 0])
        self.assertContains(response, "Mensual de prueba")
        self.assertContains(response, "Ver empresas")

    def test_respeta_permisos(self):
        otro = get_user_model().objects.create_user(username="sin_acceso")
        self.client.force_login(otro)
        response = self.client.get(reverse("inicio"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Empresa de prueba")
        self.assertNotIn("total_empresas", response.context)
        self.assertNotIn("recientes", response.context)
        self.assertContains(response, "Aún no tienes acceso")

    def test_solo_permiso_empresas(self):
        otro = get_user_model().objects.create_user(username="solo_empresas")
        otro.user_permissions.add(Permission.objects.get(
            content_type__app_label="empresas", codename="view_empresa"))
        self.client.force_login(otro)
        response = self.client.get(reverse("inicio"))
        self.assertEqual(response.context["total_empresas"], 0)
        self.assertNotIn("total_escenarios", response.context)
        self.assertNotContains(response, "Mensual de prueba")

    def test_estado_sin_escenarios(self):
        Escenario.objects.all().delete()
        self.client.force_login(self.usuario)
        response = self.client.get(reverse("inicio"))
        self.assertEqual(response.context["total_escenarios"], 0)
        self.assertEqual([f["porcentaje"] for f in response.context["frecuencias"]], [0, 0, 0, 0])
        self.assertContains(response, "No hay escenarios registrados")

    def test_dashboard_empresa_asignada(self):
        for rol in ("analista", "gerente"):
            with self.subTest(rol=rol):
                usuario = get_user_model().objects.create_user(username=rol)
                asignar_rol(usuario, rol)
                empresa = Empresa.objects.get(nombre="Segunda empresa")
                UsuarioEmpresa.objects.create(usuario=usuario, empresa=empresa)
                self.client.force_login(usuario)
                response = self.client.get(reverse("inicio"))
                self.assertEqual(response.context["total_empresas"], 1)
                self.assertEqual(response.context["total_escenarios"], 0)
                self.assertNotContains(response, "Mensual de prueba")
