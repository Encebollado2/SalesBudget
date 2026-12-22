from collections.abc import Mapping

from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.response import Response

from presupuestos.models import Calculo

from presupuestos.services.entradas import (
    ErrorDeDatos,
    RevisionDesactualizada,
)

from presupuestos.services.calculos import (
    generar_calculo,
    calculos_de_escenario,
    detalle_calculo,
    resumen_calculo,
)

from .errores import respuesta_error_backend

from .presupuestos_views import (
    BasePresupuestoView,
    obtener_escenario,
    escenarios_permitidos,
    error_datos,
)


def obtener_calculo(usuario, calculo_id):
    calculos = Calculo.objects.select_related(
        "escenario",
        "escenario__empresa"
    ).filter(
        escenario__in=escenarios_permitidos(usuario)
    )

    return get_object_or_404(
        calculos,
        pk=calculo_id
    )


class CalculosEscenarioView(BasePresupuestoView):

    def get(self, request, escenario_id):
        escenario = obtener_escenario(
            request.user,
            escenario_id
        )

        return Response({
            "exito": True,
            "datos": calculos_de_escenario(escenario)
        })

    def post(self, request, escenario_id):
        escenario = obtener_escenario(
            request.user,
            escenario_id
        )

        if not isinstance(request.data, Mapping):
            return error_datos({
                "datos": ["Se esperaba un objeto JSON."]
            })

        revision = request.data.get("revision_entradas")

        errores = {}

        if type(revision) is not int or revision < 0:
            errores["revision_entradas"] = [
                "Debe proporcionar una revisión entera no negativa."
            ]

        campos_desconocidos = (
            set(request.data.keys()) - {"revision_entradas"}
        )

        if campos_desconocidos:
            errores["campos"] = [
                "Campos no permitidos: "
                + ", ".join(sorted(campos_desconocidos))
            ]

        if errores:
            return error_datos(errores)

        try:
            calculo = generar_calculo(
                escenario,
                revision
            )

        except (ErrorDeDatos, RevisionDesactualizada) as error:
            return respuesta_error_backend(error)

        return Response(
            {
                "exito": True,
                "codigo": "CALCULO_EXITOSO",
                "mensaje": "Presupuesto calculado correctamente.",
                "datos": detalle_calculo(calculo)
            },
            status=status.HTTP_201_CREATED
        )


class CalculoDetalleView(BasePresupuestoView):

    def get(self, request, calculo_id):
        calculo = obtener_calculo(
            request.user,
            calculo_id
        )

        return Response({
            "exito": True,
            "datos": detalle_calculo(calculo)
        })


class CalculoResumenView(BasePresupuestoView):

    def get(self, request, calculo_id):
        calculo = obtener_calculo(
            request.user,
            calculo_id
        )

        return Response({
            "exito": True,
            "datos": resumen_calculo(calculo)
        })