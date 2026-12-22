from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from empresas.models import Empresa
from presupuestos.models import Escenario


class EntradasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = get_user_model().objects.create_user(username="editor")
        cls.editor.user_permissions.set(Permission.objects.filter(
            content_type__app_label="presupuestos",
            codename__in=["view_escenario", "change_escenario"],
        ))
        cls.lector = get_user_model().objects.create_user(username="lector")
        cls.lector.user_permissions.add(Permission.objects.get(
            content_type__app_label="presupuestos", codename="view_escenario",
        ))
        empresa = Empresa.objects.create(nombre="Calzados", unidad_medida="Pares")
        cls.primero = Escenario.objects.create(empresa=empresa, nombre="A", tipo_periodo="mensual")
        cls.segundo = Escenario.objects.create(empresa=empresa, nombre="B", tipo_periodo="trimestral")
        cls.url = reverse("preparar_entradas")

    def test_requiere_sesion(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, f"{reverse('empresas:ingresar')}?next={self.url}")

    def test_requiere_permiso_de_edicion(self):
        self.client.force_login(self.lector)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertNotContains(self.client.get(reverse("inicio")), self.url)

    def test_contexto_real_y_plantilla(self):
        self.client.force_login(self.editor)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["escenarios"], [self.primero, self.segundo])
        self.assertEqual(response.context["seleccionado"], self.primero)
        self.assertContains(response, "Calzados")
        self.assertContains(response, "Pares")
        self.assertContains(response, "Borrador temporal")
        self.assertContains(response, 'data-periodo="trimestral"')
        self.assertContains(response, "Todavía no se guardan datos")

    def test_seleccion_desde_escenario(self):
        self.client.force_login(self.editor)
        response = self.client.get(self.url, {"escenario": self.segundo.pk})
        self.assertEqual(response.context["seleccionado"], self.segundo)

    def test_escenario_desconocido(self):
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get(self.url, {"escenario": "no-existe"}).status_code, 404)

    def test_no_acepta_registro_ni_modifica_escenarios(self):
        self.client.force_login(self.editor)
        antes = list(Escenario.objects.values())
        self.assertEqual(self.client.post(self.url, {"escenario": self.primero.pk}).status_code, 405)
        self.client.get(self.url)
        self.assertEqual(list(Escenario.objects.values()), antes)

    def test_sin_escenarios(self):
        self.client.force_login(self.editor)
        Escenario.objects.all().delete()
        self.assertContains(self.client.get(self.url), "No hay escenarios registrados")

    def test_enlace_en_lista(self):
        self.client.force_login(self.editor)
        self.assertContains(
            self.client.get(reverse("presupuestos:lista")),
            f"{self.url}?escenario={self.primero.pk}#historicos",
        )
