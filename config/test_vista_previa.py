import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client, TestCase
from django.urls import reverse

from empresas.models import Empresa
from presupuestos.models import Escenario


class VistaPreviaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.editor = get_user_model().objects.create_user(username="previa-editor")
        cls.editor.user_permissions.set(Permission.objects.filter(
            content_type__app_label="presupuestos",
            codename__in=["view_escenario", "change_escenario"],
        ))
        cls.lector = get_user_model().objects.create_user(username="previa-lector")
        cls.lector.user_permissions.add(Permission.objects.get(
            content_type__app_label="presupuestos", codename="view_escenario",
        ))
        empresa = Empresa.objects.create(nombre="Empresa de cálculo", unidad_medida="Pares")
        cls.escenario = Escenario.objects.create(empresa=empresa, nombre="Presupuesto", tipo_periodo="mensual", horizonte=3)
        cls.url = reverse("vista_previa_presupuesto")

    def setUp(self):
        self.client.force_login(self.editor)
        self.payload = {
            "escenario": str(self.escenario.pk), "tipo_periodo": "mensual", "horizonte": "3",
            "historicos": [{"periodo_inicio": f"2027-{i:02d}-01", "unidades": str(ventas)}
                           for i, ventas in enumerate([840, 920, 1000, 1080, 1160], 1)],
            "lineas": [
                {"nombre": "Damas", "participacion": "60.00", "precio": "25.50"},
                {"nombre": "Caballeros", "participacion": "40.00", "precio": "20.00"},
            ],
        }

    def enviar(self, **kwargs):
        return self.client.post(self.url, json.dumps(self.payload), content_type="application/json", **kwargs)

    def test_contrato_ejemplo_y_sin_escritura(self):
        antes = list(Escenario.objects.values())
        response = self.enviar()
        self.assertEqual(response.status_code, 200, response.content)
        datos = response.json()["datos"]
        detalle, resumen = datos["detalle"], datos["resumen"]
        self.assertEqual(detalle["a"], "760")
        self.assertEqual(detalle["b"], "80")
        self.assertEqual(detalle["r2"], "1")
        self.assertEqual([p["unidades"] for p in detalle["periodos"]], ["1240", "1320", "1400"])
        self.assertEqual(resumen["total_unidades"], "3960")
        self.assertEqual(resumen["total_ventas_brutas"], "92268.00")
        self.assertEqual(list(Escenario.objects.values()), antes)
        self.assertNotIn("id", detalle)
        self.assertNotIn("vigente", resumen)

    def test_sesion(self):
        self.client.logout()
        self.assertEqual(self.enviar().status_code, 302)

    def test_lector_sin_edicion(self):
        self.client.force_login(self.lector)
        self.assertEqual(self.enviar().status_code, 403)

    def test_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.editor)
        self.assertEqual(client.post(self.url, self.payload, content_type="application/json").status_code, 403)

    def test_solo_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_escenario_no_autorizado(self):
        with patch("config.entradas.empresas_permitidas", return_value=Empresa.objects.none()):
            self.assertEqual(self.enviar().status_code, 404)
            self.assertContains(self.client.get(reverse("preparar_entradas")), "No hay escenarios registrados")

    def test_configuracion_cambiada(self):
        self.payload["horizonte"] = "2"
        self.assertEqual(self.enviar().status_code, 409)

    def test_historicos_insuficientes(self):
        self.payload["historicos"].pop()
        self.assertEqual(self.enviar().status_code, 400)

    def test_fecha_duplicada(self):
        self.payload["historicos"][1]["periodo_inicio"] = "2027-01-01"
        self.assertEqual(self.enviar().status_code, 400)

    def test_proyeccion_negativa(self):
        for fila, cantidad in zip(self.payload["historicos"], [500,400,300,200,100]):
            fila["unidades"] = str(cantidad)
        respuesta = self.enviar()
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("negativa", respuesta.json()["mensaje"])

    def test_participaciones_invalidas(self):
        self.payload["lineas"][1]["participacion"] = "39.99"
        self.assertEqual(self.enviar().status_code, 400)

    def test_nombres_duplicados(self):
        self.payload["lineas"][1]["nombre"] = " damas "
        self.assertEqual(self.enviar().status_code, 400)

    def test_unidades_no_enteras(self):
        self.payload["historicos"][0]["unidades"] = "2.5"
        self.assertEqual(self.enviar().status_code, 400)

    def test_limite_monetario(self):
        for fila in self.payload["historicos"]:
            fila["unidades"] = "1000000000000"
        self.payload["lineas"][0]["precio"] = "9999999999.99"
        self.assertEqual(self.enviar().status_code, 400)

    def test_constante_r2_no_definido(self):
        for fila in self.payload["historicos"]:
            fila["unidades"] = "100"
        respuesta = self.enviar()
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(respuesta.json()["datos"]["detalle"]["r2"])
