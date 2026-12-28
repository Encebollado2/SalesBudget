from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from empresas.models import Empresa, UsuarioEmpresa
from empresas.roles import asignar_rol

from .models import Escenario


class EscenarioTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            username="pruebas_escenarios",
            password="clave-solo-para-tests"
        )

        asignar_rol(cls.usuario, "analista")

        cls.empresa = Empresa.objects.create(
            nombre="Calzados Andinos",
            unidad_medida="Pares"
        )

        cls.otra_empresa = Empresa.objects.create(
            nombre="Distribuidora Sierra",
            unidad_medida="Unidades"
        )

        cls.ajena = Empresa.objects.create(
            nombre="Empresa No Autorizada",
            unidad_medida="Unidades"
        )

        UsuarioEmpresa.objects.create(
            usuario=cls.usuario,
            empresa=cls.empresa
        )

        UsuarioEmpresa.objects.create(
            usuario=cls.usuario,
            empresa=cls.otra_empresa
        )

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

        return self.client.post(
            reverse("presupuestos:crear"),
            valores,
            follow=True
        )

    def test_crear_escenario_asociado_a_empresa(self):
        response = self._crear()

        self.assertEqual(response.status_code, 200)

        escenario = Escenario.objects.get()

        self.assertEqual(escenario.empresa, self.empresa)
        self.assertEqual(escenario.tipo_periodo, "mensual")
        self.assertEqual(escenario.horizonte, 3)

        self.assertContains(
            response,
            "Escenario creado correctamente."
        )

        self.assertContains(response, "Junio a agosto 2027")

    def test_tipos_de_periodo(self):
        tipos = [
            "semanal",
            "mensual",
            "trimestral",
            "anual"
        ]

        for numero, tipo in enumerate(tipos, start=1):
            self._crear(
                nombre=f"Escenario {numero}",
                tipo_periodo=tipo
            )

        self.assertEqual(
            sorted(
                Escenario.objects.values_list(
                    "tipo_periodo",
                    flat=True
                )
            ),
            sorted(tipos),
        )

    def test_dos_escenarios_independientes(self):
        self._crear(nombre="Escenario A", horizonte=3)
        self._crear(nombre="Escenario B", horizonte=6)

        self.assertEqual(self.empresa.escenarios.count(), 2)

        a = Escenario.objects.get(nombre="Escenario A")

        a.horizonte = 12
        a.save()

        self.assertEqual(
            Escenario.objects.get(nombre="Escenario B").horizonte,
            6
        )

    def test_horizonte_inicial_es_3(self):
        escenario = Escenario.objects.create(
            empresa=self.empresa,
            nombre="Base"
        )

        self.assertEqual(escenario.horizonte, 3)

        response = self.client.get(
            reverse("presupuestos:crear")
        )

        self.assertEqual(
            response.context["form"]["horizonte"].value(),
            3
        )

    def test_horizonte_fuera_de_rango(self):
        for valor in (0, 13):
            response = self._crear(
                nombre=f"Fuera {valor}",
                horizonte=valor
            )

            self.assertIn(
                "horizonte",
                response.context["form"].errors
            )

        self.assertEqual(Escenario.objects.count(), 0)

    def test_horizonte_en_los_limites(self):
        self._crear(nombre="Mínimo", horizonte=1)
        self._crear(nombre="Máximo", horizonte=12)

        self.assertEqual(Escenario.objects.count(), 2)

    def test_campos_obligatorios(self):
        response = self.client.post(
            reverse("presupuestos:crear"),
            {
                "empresa": "",
                "nombre": " ",
                "tipo_periodo": "",
                "horizonte": "",
            }
        )

        errores = response.context["form"].errors

        for campo in (
            "empresa",
            "nombre",
            "tipo_periodo",
            "horizonte"
        ):
            self.assertIn(campo, errores)

        self.assertEqual(Escenario.objects.count(), 0)

    def test_tipo_periodo_invalido(self):
        response = self._crear(tipo_periodo="diario")

        self.assertIn(
            "tipo_periodo",
            response.context["form"].errors
        )

        self.assertEqual(Escenario.objects.count(), 0)

    def test_nombre_duplicado_en_la_misma_empresa(self):
        self._crear(nombre="Plan 2027")

        response = self._crear(nombre="  PLAN 2027  ")

        self.assertContains(
            response,
            "Ya existe un escenario con ese nombre en esta empresa."
        )

        self.assertEqual(Escenario.objects.count(), 1)

    def test_mismo_nombre_en_otra_empresa(self):
        self._crear(nombre="Plan 2027")

        self._crear(
            nombre="Plan 2027",
            empresa=self.otra_empresa.pk
        )

        self.assertEqual(Escenario.objects.count(), 2)

    def test_restriccion_duplicado_en_bd(self):
        Escenario.objects.create(
            empresa=self.empresa,
            nombre="Plan 2027"
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Escenario.objects.create(
                    empresa=self.empresa,
                    nombre="plan 2027"
                )

    def test_restriccion_horizonte_en_bd(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Escenario.objects.create(
                    empresa=self.empresa,
                    nombre="Malo",
                    horizonte=20
                )

    def test_editar_escenario(self):
        escenario = Escenario.objects.create(
            empresa=self.empresa,
            nombre="Plan 2027"
        )

        response = self.client.post(
            reverse(
                "presupuestos:editar",
                args=[escenario.pk]
            ),
            {
                "empresa": self.empresa.pk,
                "nombre": "Plan 2027",
                "tipo_periodo": "trimestral",
                "horizonte": 4,
            },
            follow=True
        )

        escenario.refresh_from_db()

        self.assertEqual(escenario.tipo_periodo, "trimestral")
        self.assertEqual(escenario.horizonte, 4)

        self.assertContains(
            response,
            "Escenario actualizado correctamente."
        )

    def test_duplicar_crea_copia_independiente(self):
        original = Escenario.objects.create(
            empresa=self.empresa,
            nombre="Plan 2027",
            tipo_periodo="trimestral",
            horizonte=4
        )

        response = self.client.post(
            reverse(
                "presupuestos:duplicar",
                args=[original.pk]
            ),
            follow=True
        )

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
        original = Escenario.objects.create(
            empresa=self.empresa,
            nombre="Plan 2027"
        )

        url = reverse(
            "presupuestos:duplicar",
            args=[original.pk]
        )

        self.client.post(url)
        self.client.post(url)

        nombres = set(
            Escenario.objects.values_list(
                "nombre",
                flat=True
            )
        )

        self.assertEqual(
            nombres,
            {
                "Plan 2027",
                "Plan 2027 (copia)",
                "Plan 2027 (copia 2)"
            }
        )

    def test_duplicar_solo_por_post(self):
        original = Escenario.objects.create(
            empresa=self.empresa,
            nombre="Plan 2027"
        )

        response = self.client.get(
            reverse(
                "presupuestos:duplicar",
                args=[original.pk]
            )
        )

        self.assertEqual(response.status_code, 405)
        self.assertEqual(Escenario.objects.count(), 1)

    def test_listado_y_filtro_por_empresa(self):
        Escenario.objects.create(
            empresa=self.empresa,
            nombre="De Calzados"
        )

        Escenario.objects.create(
            empresa=self.otra_empresa,
            nombre="De Distribuidora"
        )

        response = self.client.get(
            reverse("presupuestos:lista"),
            {"empresa": self.empresa.pk}
        )

        self.assertContains(response, "De Calzados")
        self.assertNotContains(response, "De Distribuidora")

    def test_requiere_login(self):
        self.client.logout()

        response = self.client.get(
            reverse("presupuestos:lista")
        )

        self.assertRedirects(
            response,
            f"{reverse('empresas:ingresar')}?next="
            f"{reverse('presupuestos:lista')}"
        )

    def test_usuario_sin_permisos(self):
        otro = get_user_model().objects.create_user(
            username="sin_permisos"
        )

        self.client.force_login(otro)

        self.assertEqual(
            self.client.get(
                reverse("presupuestos:lista")
            ).status_code,
            403
        )

        self.assertEqual(
            self.client.get(
                reverse("presupuestos:crear")
            ).status_code,
            403
        )

    def test_editar_inexistente(self):
        response = self.client.get(
            reverse("presupuestos:editar", args=[999999])
        )

        self.assertEqual(response.status_code, 404)

    # Nuevas pruebas de aislamiento y seguridad.

    def test_listado_oculta_escenario_no_autorizado(self):
        Escenario.objects.create(
            empresa=self.empresa,
            nombre="Escenario Permitido"
        )

        Escenario.objects.create(
            empresa=self.ajena,
            nombre="Escenario Privado"
        )

        response = self.client.get(
            reverse("presupuestos:lista")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Escenario Permitido")
        self.assertNotContains(response, "Escenario Privado")
        self.assertNotContains(response, "Empresa No Autorizada")

    def test_filtro_empresa_no_autorizada(self):
        for vista in ("presupuestos:lista", "presupuestos:crear"):
            response = self.client.get(
                reverse(vista),
                {"empresa": self.ajena.pk}
            )

            self.assertEqual(response.status_code, 404)

    def test_creacion_en_empresa_no_autorizada(self):
        response = self._crear(
            empresa=self.ajena.pk,
            nombre="Escenario No Permitido"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "empresa",
            response.context["form"].errors
        )

        self.assertFalse(
            Escenario.objects.filter(empresa=self.ajena).exists()
        )

    def test_editar_escenario_ajeno(self):
        escenario = Escenario.objects.create(
            empresa=self.ajena,
            nombre="Escenario Privado"
        )

        url = reverse(
            "presupuestos:editar",
            args=[escenario.pk]
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

        response = self.client.post(
            url,
            {
                "empresa": self.ajena.pk,
                "nombre": "Nombre modificado",
                "tipo_periodo": "mensual",
                "horizonte": 6,
            }
        )

        self.assertEqual(response.status_code, 404)

        escenario.refresh_from_db()

        self.assertEqual(escenario.nombre, "Escenario Privado")

    def test_duplicar_escenario_ajeno(self):
        escenario = Escenario.objects.create(
            empresa=self.ajena,
            nombre="Escenario Privado"
        )

        response = self.client.post(
            reverse(
                "presupuestos:duplicar",
                args=[escenario.pk]
            )
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Escenario.objects.count(), 1)

    def test_editar_no_permite_cambiar_empresa(self):
        escenario = Escenario.objects.create(
            empresa=self.empresa,
            nombre="Escenario Original"
        )

        for empresa in (self.otra_empresa, self.ajena):
            response = self.client.post(
                reverse(
                    "presupuestos:editar",
                    args=[escenario.pk]
                ),
                {
                    "empresa": empresa.pk,
                    "nombre": "Escenario Original",
                    "tipo_periodo": "mensual",
                    "horizonte": 3,
                }
            )

            self.assertEqual(response.status_code, 200)

            self.assertIn(
                "empresa",
                response.context["form"].errors
            )

            escenario.refresh_from_db()

            self.assertEqual(escenario.empresa, self.empresa)

    def test_gerente_solo_consulta_escenarios(self):
        gerente = get_user_model().objects.create_user(
            username="gerente_escenarios"
        )

        asignar_rol(gerente, "gerente")

        UsuarioEmpresa.objects.create(
            usuario=gerente,
            empresa=self.empresa
        )

        escenario = Escenario.objects.create(
            empresa=self.empresa,
            nombre="Escenario Gerente"
        )

        self.client.force_login(gerente)

        response = self.client.get(
            reverse("presupuestos:lista")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Escenario Gerente")

        response = self.client.post(
            reverse("presupuestos:crear"),
            {
                "empresa": self.empresa.pk,
                "nombre": "Nuevo escenario",
                "tipo_periodo": "mensual",
                "horizonte": 3,
            }
        )

        self.assertEqual(response.status_code, 403)

        response = self.client.post(
            reverse(
                "presupuestos:editar",
                args=[escenario.pk]
            ),
            {
                "empresa": self.empresa.pk,
                "nombre": "Modificado",
                "tipo_periodo": "mensual",
                "horizonte": 6,
            }
        )

        self.assertEqual(response.status_code, 403)

        response = self.client.post(
            reverse(
                "presupuestos:duplicar",
                args=[escenario.pk]
            )
        )

        self.assertEqual(response.status_code, 403)

        escenario.refresh_from_db()

        self.assertEqual(escenario.nombre, "Escenario Gerente")
        self.assertEqual(Escenario.objects.count(), 1)