from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "pruebas-auth-salesbudget",
        }
    }
)
class AutenticacionTests(APITestCase):

    def setUp(self):
        cache.clear()

        self.usuario = get_user_model().objects.create_user(
            username="usuario_prueba",
            password="PruebaSales2026!"
        )

        self.credenciales = {
            "username": "usuario_prueba",
            "password": "PruebaSales2026!"
        }

        self.login_url = reverse("api:login")
        self.perfil_url = reverse("api:perfil")
        self.logout_url = reverse("api:logout")

    def autenticar(self):
        token = Token.objects.create(user=self.usuario)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {token.key}"
        )

        return token

    def test_login_correcto(self):
        respuesta = self.client.post(
            self.login_url,
            self.credenciales,
            format="json"
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )
        self.assertTrue(respuesta.data["exito"])
        self.assertEqual(
            respuesta.data["codigo"],
            "LOGIN_EXITOSO"
        )
        self.assertIn("token", respuesta.data)
        self.assertIn("expira", respuesta.data)

    def test_login_credenciales_invalidas(self):
        respuesta = self.client.post(
            self.login_url,
            {
                "username": "usuario_prueba",
                "password": "incorrecta"
            },
            format="json"
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_login_campos_obligatorios(self):
        respuesta = self.client.post(
            self.login_url,
            {},
            format="json"
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_400_BAD_REQUEST
        )

    def test_login_usuario_inactivo(self):
        self.usuario.is_active = False
        self.usuario.save()

        respuesta = self.client.post(
            self.login_url,
            self.credenciales,
            format="json"
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_perfil_sin_token(self):
        respuesta = self.client.get(self.perfil_url)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_perfil_autenticado(self):
        self.autenticar()

        respuesta = self.client.get(self.perfil_url)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )
        self.assertEqual(
            respuesta.data["usuario"]["username"],
            self.usuario.username
        )
        self.assertNotIn(
            "password",
            respuesta.data["usuario"]
        )

    def test_perfil_con_rol(self):
        grupo, _ = Group.objects.get_or_create(name="analista")
        self.usuario.groups.add(grupo)

        self.autenticar()

        respuesta = self.client.get(self.perfil_url)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )
        self.assertIn(
            "analista",
            respuesta.data["usuario"]["roles"]
        )

    def test_logout_invalida_token(self):
        token = self.autenticar()

        respuesta = self.client.post(self.logout_url)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )
        self.assertFalse(
            Token.objects.filter(key=token.key).exists()
        )

        respuesta = self.client.get(self.perfil_url)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_token_expirado(self):
        token = self.autenticar()

        Token.objects.filter(key=token.key).update(
            created=timezone.now() - timedelta(hours=25)
        )

        respuesta = self.client.get(self.perfil_url)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_401_UNAUTHORIZED
        )

    def test_login_renueva_token_expirado(self):
        token = Token.objects.create(user=self.usuario)
        token_anterior = token.key

        Token.objects.filter(key=token_anterior).update(
            created=timezone.now() - timedelta(hours=25)
        )

        respuesta = self.client.post(
            self.login_url,
            self.credenciales,
            format="json"
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK
        )
        self.assertNotEqual(
            respuesta.data["token"],
            token_anterior
        )
        self.assertFalse(
            Token.objects.filter(key=token_anterior).exists()
        )