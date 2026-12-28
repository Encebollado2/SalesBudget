from collections.abc import Mapping

from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework.response import Response

from presupuestos.services.entradas import (
    ErrorDeDatos,
    RevisionDesactualizada,
    historicos_como_dict,
    reemplazar_historicos,
    lineas_como_dict,
    modo_de_lineas,
    reemplazar_lineas,
)

from .errores import respuesta_error_backend

from .presupuestos_views import (
    BasePresupuestoView,
    escenarios_permitidos,
    obtener_escenario,
    error_datos,
)

from drf_spectacular.utils import extend_schema
from drf_spectacular.types import OpenApiTypes

from .esquemas import (
    HistoricosEntradaSchema,
    LineasEntradaSchema,
)

def validar_payload(datos, campo):

    if not isinstance(datos, Mapping):

        return {
            "non_field_errors": [
                "Debe enviar un objeto JSON."
            ]
        }

    errores = {}

    revision = datos.get("revision_entradas")

    if type(revision) is not int or revision < 0:

        errores["revision_entradas"] = [
            "Debe enviar una revisión entera no negativa."
        ]

    registros = datos.get(campo)

    if not isinstance(registros, list):

        errores[campo] = [
            "Debe enviar una lista."
        ]

    elif any(
        not isinstance(registro, Mapping)
        for registro in registros
    ):

        errores[campo] = [
            "Cada registro debe ser un objeto JSON."
        ]

    desconocidos = set(datos) - {
        "revision_entradas",
        campo,
    }

    for desconocido in desconocidos:

        errores[desconocido] = [
            "Campo no permitido."
        ]

    return errores


def obtener_escenario_bloqueado(usuario, escenario_id):

    return get_object_or_404(
        escenarios_permitidos(
            usuario
        ).select_for_update(
            of=("self",)
        ),
        pk=escenario_id
    )


class HistoricosView(BasePresupuestoView):
    @extend_schema(
        summary="Consultar ventas históricas",
        responses={200: OpenApiTypes.OBJECT},
    )

    def get(self, request, escenario_id):

        with transaction.atomic():

            escenario = obtener_escenario_bloqueado(
                request.user,
                escenario_id
            )

            datos = {
                "revision_entradas": (
                    escenario.revision_entradas
                ),
                "historicos": historicos_como_dict(
                    escenario
                ),
            }

        return Response({
            "exito": True,
            "datos": datos,
        })

    @extend_schema(
        summary="Guardar ventas históricas",
        description="Reemplaza los registros históricos del escenario.",
        request=HistoricosEntradaSchema,
        responses={
            200: OpenApiTypes.OBJECT,
            400: OpenApiTypes.OBJECT,
            403: OpenApiTypes.OBJECT,
            404: OpenApiTypes.OBJECT,
            409: OpenApiTypes.OBJECT,
        },
    )
    def put(self, request, escenario_id):

        escenario = obtener_escenario(
            request.user,
            escenario_id
        )

        errores = validar_payload(
            request.data,
            "historicos"
        )

        if errores:

            return error_datos(errores)

        try:

            datos = reemplazar_historicos(
                escenario,
                request.data["historicos"],
                request.data["revision_entradas"],
            )

        except (
            ErrorDeDatos,
            RevisionDesactualizada,
        ) as error:

            return respuesta_error_backend(error)

        return Response({
            "exito": True,
            "codigo": "HISTORICOS_ACTUALIZADOS",
            "datos": datos,
        })


class LineasProductoView(BasePresupuestoView):

    @extend_schema(
        summary="Consultar líneas de producto",
        responses={200: OpenApiTypes.OBJECT},
    )

    def get(self, request, escenario_id):

        with transaction.atomic():

            escenario = obtener_escenario_bloqueado(
                request.user,
                escenario_id
            )

            datos = {
                "revision_entradas": (
                    escenario.revision_entradas
                ),
                "modo": modo_de_lineas(escenario),
                "lineas": lineas_como_dict(escenario),
            }

        return Response({
            "exito": True,
            "datos": datos,
        })

    @extend_schema(
        summary="Guardar líneas de producto",
        description="Registra líneas, precios y participación manual o automática.",
        request=LineasEntradaSchema,
        responses={
            200: OpenApiTypes.OBJECT,
            400: OpenApiTypes.OBJECT,
            403: OpenApiTypes.OBJECT,
            404: OpenApiTypes.OBJECT,
            409: OpenApiTypes.OBJECT,
        },
    )
    def put(self, request, escenario_id):

        escenario = obtener_escenario(
            request.user,
            escenario_id
        )

        errores = validar_payload(
            request.data,
            "lineas"
        )

        if errores:

            return error_datos(errores)

        try:

            datos = reemplazar_lineas(
                escenario,
                request.data["lineas"],
                request.data["revision_entradas"],
            )

        except (
            ErrorDeDatos,
            RevisionDesactualizada,
        ) as error:

            return respuesta_error_backend(error)

        return Response({
            "exito": True,
            "codigo": "LINEAS_ACTUALIZADAS",
            "datos": datos,
        })