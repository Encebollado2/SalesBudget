from django.contrib.auth import authenticate, get_user_model
from django.db import transaction

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.throttling import AnonRateThrottle
from rest_framework.authtoken.models import Token

from drf_spectacular.utils import extend_schema
from drf_spectacular.types import OpenApiTypes

from .serializers import LoginSerializer
from .authentication import (
    TokenConExpiracionAuthentication,
    TOKEN_DURACION,
    token_expirado,
)


class LoginThrottle(AnonRateThrottle):
    rate = "10/min"


def datos_usuario(usuario):
    return {
        "id": usuario.pk,
        "username": usuario.get_username(),
        "roles": list(
            usuario.groups.values_list("name", flat=True)
        )
    }


@extend_schema(
    summary="Iniciar sesión",
    request=LoginSerializer,
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        429: OpenApiTypes.OBJECT,
    },
)
class LoginView(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):

        serializer = LoginSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {
                    "exito": False,
                    "codigo": "DATOS_INVALIDOS",
                    "errores": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        usuario = authenticate(
            request=request,
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"]
        )

        if usuario is None or not usuario.is_active:
            return Response(
                {
                    "exito": False,
                    "codigo": "CREDENCIALES_INVALIDAS",
                    "mensaje": "Usuario o contraseña incorrectos."
                },
                status=status.HTTP_401_UNAUTHORIZED
            )

        with transaction.atomic():

            usuario = (
                get_user_model().objects
                .select_for_update()
                .get(pk=usuario.pk)
            )

            token, _ = Token.objects.get_or_create(
                user=usuario
            )

            if token_expirado(token):
                token.delete()
                token = Token.objects.create(user=usuario)

        return Response(
            {
                "exito": True,
                "codigo": "LOGIN_EXITOSO",
                "mensaje": "Sesión iniciada correctamente.",
                "token": token.key,
                "expira": (
                    token.created + TOKEN_DURACION
                ).isoformat(),
                "usuario": datos_usuario(usuario)
            },
            status=status.HTTP_200_OK
        )


@extend_schema(
    summary="Consultar perfil del usuario",
    responses={
        200: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
    },
)
class PerfilView(APIView):

    authentication_classes = [
        TokenConExpiracionAuthentication
    ]

    permission_classes = [IsAuthenticated]

    def get(self, request):

        return Response({
            "exito": True,
            "usuario": datos_usuario(request.user)
        })


@extend_schema(
    summary="Cerrar sesión",
    request=None,
    responses={
        200: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
    },
)
class LogoutView(APIView):

    authentication_classes = [
        TokenConExpiracionAuthentication
    ]

    permission_classes = [IsAuthenticated]

    def post(self, request):

        Token.objects.filter(
            key=request.auth.key
        ).delete()

        return Response({
            "exito": True,
            "codigo": "LOGOUT_EXITOSO",
            "mensaje": "Sesión cerrada correctamente."
        })