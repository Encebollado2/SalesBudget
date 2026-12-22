from django.db import IntegrityError, transaction
from django.db.models.functions import Lower, Trim
from django.shortcuts import get_object_or_404

from drf_spectacular.utils import extend_schema
from drf_spectacular.types import OpenApiTypes

from .esquemas import EscenarioCreacionSchema

from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from empresas.models import Empresa
from empresas.roles import empresas_permitidas

from presupuestos.forms import EscenarioForm
from presupuestos.models import Escenario

from .authentication import TokenConExpiracionAuthentication
from .permisos import PermisoPresupuesto

from .serializers import (
    EmpresaSerializer,
    EscenarioSerializer,
    EscenarioEntradaSerializer,
)


class BasePresupuestoView(APIView):

    authentication_classes = [
        TokenConExpiracionAuthentication,
        SessionAuthentication,  # Web de mismo origen: sesión Django + CSRF.
    ]

    permission_classes = [
        IsAuthenticated,
        PermisoPresupuesto,
    ]


def obtener_empresa(usuario, empresa_id):

    return get_object_or_404(
        empresas_permitidas(usuario),
        pk=empresa_id
    )


def escenarios_permitidos(usuario):

    return Escenario.objects.select_related(
        "empresa"
    ).filter(
        empresa__in=empresas_permitidas(usuario)
    )


def obtener_escenario(usuario, escenario_id):

    return get_object_or_404(
        escenarios_permitidos(usuario),
        pk=escenario_id
    )


def error_datos(errores):

    return Response(
        {
            "exito": False,
            "codigo": "DATOS_INVALIDOS",
            "mensaje": "Revise los datos enviados.",
            "errores": errores,
        },
        status=status.HTTP_400_BAD_REQUEST
    )


def guardar_escenario(empresa, datos, escenario=None):

    es_nuevo = escenario is None

    valores = {
        "empresa": empresa.pk,
        "nombre": datos.get(
            "nombre",
            escenario.nombre if escenario else ""
        ),
        "tipo_periodo": datos.get(
            "tipo_periodo",
            escenario.tipo_periodo if escenario else "mensual"
        ),
        "horizonte": datos.get(
            "horizonte",
            escenario.horizonte if escenario else 3
        ),
    }

    form = EscenarioForm(
        data=valores,
        instance=escenario
    )

    form.fields["empresa"].queryset = Empresa.objects.filter(
        pk=empresa.pk
    )

    if not form.is_valid():

        errores = {
            campo: list(mensajes)
            for campo, mensajes in form.errors.items()
        }

        return error_datos(errores)

    try:

        with transaction.atomic():
            guardado = form.save()

    except IntegrityError:

        repetidos = Escenario.objects.annotate(
            nombre_normalizado=Lower(Trim("nombre"))
        ).filter(
            empresa=empresa,
            nombre_normalizado=(
                form.cleaned_data["nombre"].strip().lower()
            )
        )

        if escenario is not None:
            repetidos = repetidos.exclude(pk=escenario.pk)

        if not repetidos.exists():
            raise

        return error_datos({
            "nombre": [
                "Ya existe un escenario con ese nombre en esta empresa."
            ]
        })

    guardado.refresh_from_db()

    return Response(
        {
            "exito": True,
            "codigo": (
                "ESCENARIO_CREADO"
                if es_nuevo
                else "ESCENARIO_ACTUALIZADO"
            ),
            "mensaje": (
                "Escenario creado correctamente."
                if es_nuevo
                else "Escenario actualizado correctamente."
            ),
            "datos": EscenarioSerializer(guardado).data,
        },
        status=(
            status.HTTP_201_CREATED
            if es_nuevo
            else status.HTTP_200_OK
        )
    )


class EmpresaListaView(BasePresupuestoView):

    @extend_schema(
        operation_id="empresas_listar",
        summary="Listar empresas autorizadas",
        responses={200: OpenApiTypes.OBJECT},
    )

    def get(self, request):

        empresas = empresas_permitidas(
            request.user
        ).order_by("nombre", "pk")

        return Response({
            "exito": True,
            "datos": EmpresaSerializer(
                empresas,
                many=True
            ).data,
        })


class EmpresaDetalleView(BasePresupuestoView):

    @extend_schema(
        operation_id="empresas_detalle",
        summary="Consultar una empresa",
        responses={200: OpenApiTypes.OBJECT},
    )

    def get(self, request, empresa_id):

        empresa = obtener_empresa(
            request.user,
            empresa_id
        )

        return Response({
            "exito": True,
            "datos": EmpresaSerializer(empresa).data,
        })


class EscenariosEmpresaView(BasePresupuestoView):

    @extend_schema(
        summary="Listar escenarios de una empresa",
        responses={200: OpenApiTypes.OBJECT},
    )

    def get(self, request, empresa_id):

        empresa = obtener_empresa(
            request.user,
            empresa_id
        )

        escenarios = escenarios_permitidos(
            request.user
        ).filter(
            empresa=empresa
        ).order_by("nombre", "pk")

        return Response({
            "exito": True,
            "datos": EscenarioSerializer(
                escenarios,
                many=True
            ).data,
        })



    @extend_schema(
        summary="Crear un escenario",
        description="Registra un escenario dentro de una empresa autorizada.",
        request=EscenarioCreacionSchema,
        responses={
            201: OpenApiTypes.OBJECT,
            400: OpenApiTypes.OBJECT,
            403: OpenApiTypes.OBJECT,
            404: OpenApiTypes.OBJECT,
        },
    )
    def post(self, request, empresa_id):

        empresa = obtener_empresa(
            request.user,
            empresa_id
        )

        serializer = EscenarioEntradaSerializer(
            data=request.data
        )

        if not serializer.is_valid():
            return error_datos(serializer.errors)

        return guardar_escenario(
            empresa,
            serializer.validated_data
        )


class EscenarioDetalleView(BasePresupuestoView):

    @extend_schema(
        summary="Consultar detalle de un escenario",
        responses={200: OpenApiTypes.OBJECT},
    )

    def get(self, request, escenario_id):

        escenario = obtener_escenario(
            request.user,
            escenario_id
        )

        return Response({
            "exito": True,
            "datos": EscenarioSerializer(escenario).data,
        })

    @extend_schema(
        summary="Actualizar escenario de presupuesto",
        request=EscenarioEntradaSerializer,
        responses={
            200: OpenApiTypes.OBJECT,
            400: OpenApiTypes.OBJECT,
            401: OpenApiTypes.OBJECT,
            403: OpenApiTypes.OBJECT,
            404: OpenApiTypes.OBJECT,
            409: OpenApiTypes.OBJECT,
        },
    )

    def patch(self, request, escenario_id):

        with transaction.atomic():

            escenario = get_object_or_404(
                escenarios_permitidos(
                    request.user
                ).select_for_update(
                    of=("self",)
                ),
                pk=escenario_id
            )

            serializer = EscenarioEntradaSerializer(
                data=request.data,
                partial=True
            )

            if not serializer.is_valid():
                return error_datos(serializer.errors)

            datos = serializer.validated_data

            revision = datos.get("revision_entradas")

            if (
                revision is not None
                and revision != escenario.revision_entradas
            ):

                return Response(
                    {
                        "exito": False,
                        "codigo": "REVISION_DESACTUALIZADA",
                        "mensaje": (
                            "El escenario fue modificado. "
                            "Actualice los datos antes de continuar."
                        ),
                        "revision_enviada": revision,
                        "revision_actual": (
                            escenario.revision_entradas
                        ),
                    },
                    status=status.HTTP_409_CONFLICT
                )

            return guardar_escenario(
                escenario.empresa,
                datos,
                escenario
            )