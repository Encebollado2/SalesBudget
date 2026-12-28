from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Empresa, UsuarioEmpresa
from .roles import ROLES, asignar_rol, empresas_permitidas, rol_de


class RolesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.gerente = User.objects.create_user(username="gerente1")
        cls.analista = User.objects.create_user(username="analista1")
        cls.admin = User.objects.create_user(username="admin1")
        asignar_rol(cls.gerente, "gerente")
        asignar_rol(cls.analista, "analista")
        asignar_rol(cls.admin, "administrador")
        cls.andinos = Empresa.objects.create(nombre="Calzados Andinos", unidad_medida="Pares")
        cls.sierra = Empresa.objects.create(nombre="Distribuidora Sierra", unidad_medida="Unidades")
        UsuarioEmpresa.objects.create(usuario=cls.gerente, empresa=cls.andinos)

    def test_se_crean_los_tres_roles(self):
        self.assertEqual(set(Group.objects.filter(name__in=ROLES).values_list("name", flat=True)), set(ROLES))

    def test_gerente_solo_consulta(self):
        gerente = get_user_model().objects.get(pk=self.gerente.pk)
        self.assertTrue(gerente.has_perm("presupuestos.view_escenario"))
        self.assertTrue(gerente.has_perm("presupuestos.view_ventahistorica"))
        self.assertFalse(gerente.has_perm("presupuestos.add_escenario"))
        self.assertFalse(gerente.has_perm("presupuestos.change_lineaproducto"))

    def test_analista_registra_entradas(self):
        analista = get_user_model().objects.get(pk=self.analista.pk)
        self.assertTrue(analista.has_perm("presupuestos.add_ventahistorica"))
        self.assertTrue(analista.has_perm("presupuestos.change_lineaproducto"))
        self.assertTrue(analista.has_perm("empresas.add_empresa"))

    def test_un_solo_rol_por_usuario(self):
        asignar_rol(self.gerente, "analista")
        self.assertEqual(self.gerente.groups.count(), 1)
        self.assertEqual(rol_de(self.gerente), "analista")

    def test_rol_invalido(self):
        with self.assertRaises(ValueError):
            asignar_rol(self.gerente, "contador")

    def test_gerente_ve_solo_empresas_asignadas(self):
        self.assertEqual(list(empresas_permitidas(self.gerente)), [self.andinos])

    def test_administrador_ve_todas(self):
        self.assertEqual(empresas_permitidas(self.admin).count(), 2)

    def test_asignacion_duplicada(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                UsuarioEmpresa.objects.create(usuario=self.gerente, empresa=self.andinos)
