"""Integración de la sesión web con el contrato REST definitivo del Sprint 2."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from rest_framework.authtoken.models import Token

from empresas.models import Empresa, UsuarioEmpresa
from empresas.roles import asignar_rol
from presupuestos.models import Calculo, Escenario


class IntegracionFrontendTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.empresa = Empresa.objects.create(nombre="Sierra", unidad_medida="Cajas")
        otra = Empresa.objects.create(nombre="Privada", unidad_medida="Unidades")
        cls.esc = Escenario.objects.create(empresa=cls.empresa, nombre="Presupuesto")
        cls.externo = Escenario.objects.create(empresa=otra, nombre="Secreto")
        cls.analista = get_user_model().objects.create_user("analista_web")
        cls.gerente = get_user_model().objects.create_user("gerente_web")
        for usuario, rol in ((cls.analista, "analista"), (cls.gerente, "gerente")):
            asignar_rol(usuario, rol)
            UsuarioEmpresa.objects.create(usuario=usuario, empresa=cls.empresa)
        cls.historicos = [
            {"periodo_inicio": f"2026-{mes:02d}-01", "unidades": 840 + i * 80}
            for i, mes in enumerate(range(8, 13))
        ]
        cls.lineas = [
            {"nombre": "A", "orden": 1, "participacion": "60.00", "precio": "25.50"},
            {"nombre": "B", "orden": 2, "participacion": "40.00", "precio": "20.00"},
        ]

    def setUp(self):
        self.web = self.sesion(self.analista)

    def sesion(self, usuario):
        web = Client(enforce_csrf_checks=True)
        web.force_login(usuario)
        self.assertEqual(web.get(reverse("preparar_entradas")).status_code, 200)
        return web

    def url(self, recurso, pk=None):
        return reverse("api:" + recurso, args=[pk or self.esc.pk])

    def revision(self):
        self.esc.refresh_from_db()
        return self.esc.revision_entradas

    def peticion(self, metodo, recurso, datos, web=None, csrf=True, pk=None):
        web = web or self.web
        cabecera = {"HTTP_X_CSRFTOKEN": web.cookies["csrftoken"].value} if csrf else {}
        return getattr(web, metodo)(self.url(recurso, pk), datos,
                                    content_type="application/json", **cabecera)

    def guardar(self, recurso, datos, revision=None, **kwargs):
        return self.peticion("put", recurso, {
            "revision_entradas": self.revision() if revision is None else revision,
            recurso: datos,
        }, **kwargs)

    def entradas(self):
        self.assertEqual(self.guardar("historicos", self.historicos).status_code, 200)
        self.assertEqual(self.guardar("lineas", self.lineas).status_code, 200)

    def generar(self, revision=None, **kwargs):
        return self.peticion("post", "calculos-lista", {
            "revision_entradas": self.revision() if revision is None else revision
        }, **kwargs)

    def calculo(self):
        self.entradas()
        r = self.generar()
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["datos"]["id"]

    def test_sesion_consulta_empresa_escenario_y_entradas(self):
        for recurso, pk in (("empresas-detalle", self.empresa.pk),
                            ("escenarios-detalle", self.esc.pk),
                            ("historicos", self.esc.pk), ("lineas", self.esc.pk),
                            ("calculos-lista", self.esc.pk)):
            with self.subTest(recurso=recurso):
                self.assertEqual(self.web.get(self.url(recurso, pk)).status_code, 200)

    def test_persistencia_y_totales_del_caso_de_control(self):
        pk = self.calculo()
        nueva = self.sesion(self.analista)
        self.assertEqual(nueva.get(self.url("historicos")).json()["datos"]["historicos"],
                         self.historicos)
        self.assertEqual(len(nueva.get(self.url("lineas")).json()["datos"]["lineas"]), 2)
        detalle = nueva.get(self.url("calculos-detalle", pk)).json()["datos"]
        resumen = nueva.get(self.url("calculos-resumen", pk)).json()["datos"]
        self.assertEqual(detalle["total_proyectado"], 3960)
        self.assertEqual([p["unidades"] for p in detalle["periodos"]], [1240, 1320, 1400])
        self.assertEqual(Decimal(resumen["total_ventas_brutas"]), Decimal("92268.00"))
        self.assertEqual(resumen["total_unidades"], 3960)
        self.assertTrue(detalle["vigente"])
        self.assertEqual(detalle["periodos"][0]["distribucion"][0]["linea"], "A")

    def test_actualizacion_conserva_resultados_anteriores(self):
        pk = self.calculo()
        lineas = [{**self.lineas[0], "precio": "30.00"}, self.lineas[1]]
        self.assertEqual(self.guardar("lineas", lineas).status_code, 200)
        anterior = self.web.get(self.url("calculos-resumen", pk)).json()["datos"]
        self.assertFalse(anterior["vigente"])
        self.assertEqual(Decimal(anterior["total_ventas_brutas"]), Decimal("92268.00"))
        nuevo = self.generar().json()["datos"]["id"]
        self.assertNotEqual(nuevo, pk)
        lista = self.web.get(self.url("calculos-lista")).json()["datos"]
        self.assertEqual([r["id"] for r in lista], [nuevo, pk])
        self.assertTrue(lista[0]["vigente"])
        self.assertFalse(lista[1]["vigente"])

    def test_conflicto_no_sobrescribe(self):
        vieja = self.revision()
        self.entradas()
        for recurso in ("historicos", "lineas"):
            self.assertEqual(self.guardar(recurso, [], vieja).status_code, 409)
        self.assertEqual(self.generar(vieja).status_code, 409)
        self.assertEqual(len(self.web.get(self.url("historicos")).json()["datos"]["historicos"]), 5)
        self.assertEqual(len(self.web.get(self.url("lineas")).json()["datos"]["lineas"]), 2)
        self.assertEqual(Calculo.objects.count(), 0)

    def test_csrf_exigido_para_put(self):
        self.assertEqual(self.guardar("historicos", self.historicos, csrf=False).status_code, 403)

    def test_csrf_exigido_para_post(self):
        self.entradas()
        self.assertEqual(self.generar(csrf=False).status_code, 403)
        self.assertEqual(Calculo.objects.count(), 0)

    def test_token_sigue_funcionando_sin_cookie(self):
        token = Token.objects.create(user=self.analista)
        web = Client(enforce_csrf_checks=True)
        response = web.put(self.url("historicos"), {
            "revision_entradas": self.revision(), "historicos": self.historicos
        }, content_type="application/json", HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(response.status_code, 200, response.content)

    def test_token_invalido_no_es_sustituido_por_sesion(self):
        self.assertEqual(self.web.get(self.url("historicos"),
                                     HTTP_AUTHORIZATION="Token invalido").status_code, 401)

    def test_sin_autenticacion(self):
        self.assertEqual(Client().get(self.url("historicos")).status_code, 401)

    def test_gerente_consulta_pero_no_escribe(self):
        pk = self.calculo()
        gerente = self.sesion(self.gerente)
        for recurso, id_ in (("historicos", self.esc.pk), ("lineas", self.esc.pk),
                             ("calculos-lista", self.esc.pk), ("calculos-detalle", pk),
                             ("calculos-resumen", pk)):
            self.assertEqual(gerente.get(self.url(recurso, id_)).status_code, 200)
        for recurso in ("historicos", "lineas"):
            self.assertEqual(self.guardar(recurso, [], web=gerente).status_code, 403)
        self.assertEqual(self.generar(web=gerente).status_code, 403)
        self.assertEqual(Calculo.objects.count(), 1)

    def test_aislamiento_empresa_y_escenario(self):
        for usuario in (self.analista, self.gerente):
            web = self.sesion(usuario)
            for recurso in ("escenarios-detalle", "historicos", "lineas", "calculos-lista"):
                self.assertEqual(web.get(self.url(recurso, self.externo.pk)).status_code, 404)

    def test_aislamiento_calculo_ajeno(self):
        pk = self.calculo()
        UsuarioEmpresa.objects.filter(usuario=self.gerente).delete()
        gerente = self.sesion(self.gerente)
        for recurso in ("calculos-detalle", "calculos-resumen"):
            self.assertEqual(gerente.get(self.url(recurso, pk)).status_code, 404)

    def test_guardado_parcial_no_es_presupuesto_valido(self):
        self.assertEqual(self.guardar("historicos", self.historicos[:2]).status_code, 200)
        self.assertEqual(self.guardar("lineas", self.lineas).status_code, 200)
        self.assertEqual(self.generar().status_code, 400)
        self.assertEqual(Calculo.objects.count(), 0)

    def test_participacion_automatica_se_obtiene_del_backend(self):
        lineas = [{"nombre": str(i), "orden": i, "precio": "1.00", "unidades_vendidas": 1}
                  for i in (1, 2, 3)]
        respuesta = self.guardar("lineas", lineas)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()["datos"]
        self.assertEqual(datos["modo"], "automatico")
        self.assertEqual([Decimal(l["participacion"]) for l in datos["lineas"]],
                         [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")])
        self.assertEqual(self.web.get(self.url("lineas")).json()["datos"], datos)

    def test_modo_mixto_rechazado(self):
        lineas = [self.lineas[0], {"nombre": "B", "orden": 2, "precio": "20.00", "unidades_vendidas": 4}]
        self.assertEqual(self.guardar("lineas", lineas).status_code, 400)
