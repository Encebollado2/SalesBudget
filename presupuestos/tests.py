from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from empresas.models import Empresa

from .models import Escenario


class EscenarioTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="pruebas_escenarios", password="clave-solo-para-tests"
        )
        cls.usuario.user_permissions.set(
            Permission.objects.filter(
                content_type__app_label="presupuestos",
                codename__in=["view_escenario", "add_escenario", "change_escenario"],
            )
        )
        cls.empresa = Empresa.objects.create(nombre="Calzados Andinos", unidad_medida="Pares")
        cls.otra_empresa = Empresa.objects.create(nombre="Distribuidora Sierra", unidad_medida="Unidades")

    def setUp(self):
        self.client.force_login(self.usuario)

    def _crear(self, **datos):
        valores = {
            "empresa": self.empresa.pk,
            "nombre": "Junio a agosto 2027",
            "tipo_periodo": "mensual",
            "horizonte": 3,
        }
        valores.update(datos)
        return self.client.post(reverse("presupuestos:crear"), valores, follow=True)

    # PA-03.1: el escenario queda asociado a la empresa.
    def test_crear_escenario_asociado_a_empresa(self):
        response = self._crear()
        self.assertEqual(response.status_code, 200)
        escenario = Escenario.objects.get()
        self.assertEqual(escenario.empresa, self.empresa)
        self.assertEqual(escenario.tipo_periodo, "mensual")
        self.assertEqual(escenario.horizonte, 3)
        self.assertContains(response, "Escenario creado correctamente.")
        self.assertContains(response, "Junio a agosto 2027")

    def test_tipos_de_periodo(self):
        for numero, tipo in enumerate(["mensual", "trimestral", "anual"], start=1):
            self._crear(nombre=f"Escenario {numero}", tipo_periodo=tipo)
        self.assertEqual(
            sorted(Escenario.objects.values_list("tipo_periodo", flat=True)),
            ["anual", "mensual", "trimestral"],
        )

    # PA-03.2: dos escenarios de la misma empresa se conservan por separado.
    def test_dos_escenarios_independientes(self):
        self._crear(nombre="Escenario A", horizonte=3)
        self._crear(nombre="Escenario B", horizonte=6)
        self.assertEqual(self.empresa.escenarios.count(), 2)
        a = Escenario.objects.get(nombre="Escenario A")
        a.horizonte = 12
        a.save()
        self.assertEqual(Escenario.objects.get(nombre="Escenario B").horizonte, 6)

    # PA-03.3: horizonte inicial 3 y rango 1 a 12.
    def test_horizonte_inicial_es_3(self):
        escenario = Escenario.objects.create(empresa=self.empresa, nombre="Base")
        self.assertEqual(escenario.horizonte, 3)
        response = self.client.get(reverse("presupuestos:crear"))
        self.assertEqual(response.context["form"]["horizonte"].value(), 3)

    def test_horizonte_fuera_de_rango(self):
        for valor in (0, 13):
            response = self._crear(nombre=f"Fuera {valor}", horizonte=valor)
            self.assertIn("horizonte", response.context["form"].errors)
        self.assertEqual(Escenario.objects.count(), 0)

    def test_horizonte_en_los_limites(self):
        self._crear(nombre="Mínimo", horizonte=1)
        self._crear(nombre="Máximo", horizonte=12)
        self.assertEqual(Escenario.objects.count(), 2)

    def test_campos_obligatorios(self):
        response = self.client.post(reverse("presupuestos:crear"), {
            "empresa": "", "nombre": " ", "tipo_periodo": "", "horizonte": "",
        })
        errores = response.context["form"].errors
        for campo in ("empresa", "nombre", "tipo_periodo", "horizonte"):
            self.assertIn(campo, errores)
        self.assertEqual(Escenario.objects.count(), 0)

    def test_tipo_periodo_invalido(self):
        response = self._crear(tipo_periodo="diario")
        self.assertIn("tipo_periodo", response.context["form"].errors)
        self.assertEqual(Escenario.objects.count(), 0)

    def test_nombre_duplicado_en_la_misma_empresa(self):
        self._crear(nombre="Plan 2027")
        response = self._crear(nombre="  PLAN 2027  ")
        self.assertContains(response, "Ya existe un escenario con ese nombre en esta empresa.")
        self.assertEqual(Escenario.objects.count(), 1)

    def test_mismo_nombre_en_otra_empresa(self):
        self._crear(nombre="Plan 2027")
        self._crear(nombre="Plan 2027", empresa=self.otra_empresa.pk)
        self.assertEqual(Escenario.objects.count(), 2)

    def test_restriccion_duplicado_en_bd(self):
        Escenario.objects.create(empresa=self.empresa, nombre="Plan 2027")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Escenario.objects.create(empresa=self.empresa, nombre="plan 2027")

    def test_restriccion_horizonte_en_bd(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Escenario.objects.create(empresa=self.empresa, nombre="Malo", horizonte=20)

    def test_editar_escenario(self):
        escenario = Escenario.objects.create(empresa=self.empresa, nombre="Plan 2027")
        response = self.client.post(reverse("presupuestos:editar", args=[escenario.pk]), {
            "empresa": self.empresa.pk, "nombre": "Plan 2027",
            "tipo_periodo": "trimestral", "horizonte": 4,
        }, follow=True)
        escenario.refresh_from_db()
        self.assertEqual(escenario.tipo_periodo, "trimestral")
        self.assertEqual(escenario.horizonte, 4)
        self.assertContains(response, "Escenario actualizado correctamente.")

    # PA-03.3: duplicar crea una copia independiente.
    def test_duplicar_crea_copia_independiente(self):
        original = Escenario.objects.create(
            empresa=self.empresa, nombre="Plan 2027", tipo_periodo="trimestral", horizonte=4
        )
        response = self.client.post(reverse("presupuestos:duplicar", args=[original.pk]), follow=True)
        self.assertEqual(response.status_code, 200)
        copia = Escenario.objects.exclude(pk=original.pk).get()
        self.assertEqual(copia.nombre, "Plan 2027 (copia)")
        self.assertEqual(copia.empresa, self.empresa)
        self.assertEqual(copia.tipo_periodo, "trimestral")
        self.assertEqual(copia.horizonte, 4)
        copia.horizonte = 10
        copia.save()
        original.refresh_from_db()
        self.assertEqual(original.horizonte, 4)

    def test_duplicar_dos_veces_numera_las_copias(self):
        original = Escenario.objects.create(empresa=self.empresa, nombre="Plan 2027")
        url = reverse("presupuestos:duplicar", args=[original.pk])
        self.client.post(url)
        self.client.post(url)
        nombres = set(Escenario.objects.values_list("nombre", flat=True))
        self.assertEqual(nombres, {"Plan 2027", "Plan 2027 (copia)", "Plan 2027 (copia 2)"})

    def test_duplicar_solo_por_post(self):
        original = Escenario.objects.create(empresa=self.empresa, nombre="Plan 2027")
        response = self.client.get(reverse("presupuestos:duplicar", args=[original.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertEqual(Escenario.objects.count(), 1)

    def test_listado_y_filtro_por_empresa(self):
        Escenario.objects.create(empresa=self.empresa, nombre="De Calzados")
        Escenario.objects.create(empresa=self.otra_empresa, nombre="De Distribuidora")
        response = self.client.get(reverse("presupuestos:lista"), {"empresa": self.empresa.pk})
        self.assertContains(response, "De Calzados")
        self.assertNotContains(response, "De Distribuidora")

    def test_requiere_login(self):
        self.client.logout()
        response = self.client.get(reverse("presupuestos:lista"))
        self.assertRedirects(
            response, f"{reverse('empresas:ingresar')}?next={reverse('presupuestos:lista')}"
        )

    def test_usuario_sin_permisos(self):
        otro = get_user_model().objects.create_user(username="sin_permisos")
        self.client.force_login(otro)
        self.assertEqual(self.client.get(reverse("presupuestos:lista")).status_code, 403)
        self.assertEqual(self.client.get(reverse("presupuestos:crear")).status_code, 403)

    def test_editar_inexistente(self):
        response = self.client.get(reverse("presupuestos:editar", args=[999999]))
        self.assertEqual(response.status_code, 404)
