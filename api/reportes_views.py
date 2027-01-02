"""Descarga de reportes PDF (S3-04).

GET /api/calculos/{id}/reportes/ejecutivo/    -> gerente y administrador
GET /api/calculos/{id}/reportes/empresarial/  -> los tres roles
Con ?ver=1 el PDF se abre en el navegador en lugar de descargarse.
"""
from django.http import HttpResponse

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema

from rest_framework import status
from rest_framework.response import Response

from presupuestos.services.reportes import (
    REPORTE_EJECUTIVO,
    REPORTE_EMPRESARIAL,
    generar_reporte_ejecutivo,
    generar_reporte_empresarial,
    nombre_archivo_reporte,
    puede_ver_reporte_ejecutivo,
)

from .calculos_views import obtener_calculo
from .presupuestos_views import BasePresupuestoView

PARAMETRO_VER = OpenApiParameter(
    name="ver",
    type=OpenApiTypes.INT,
    location=OpenApiParameter.QUERY,
    required=False,
    description="1 para abrir el PDF en el navegador (inline); por defecto se descarga.",
)

RESPUESTAS_PDF = {
    (200, "application/pdf"): OpenApiTypes.BINARY,
    401: OpenApiTypes.OBJECT,
    403: OpenApiTypes.OBJECT,
    404: OpenApiTypes.OBJECT,
}


def respuesta_pdf(request, contenido, nombre):
    modo = "inline" if request.query_params.get("ver") == "1" else "attachment"
    respuesta = HttpResponse(contenido, content_type="application/pdf")
    respuesta["Content-Disposition"] = f'{modo}; filename="{nombre}"'
    return respuesta


class ReporteEjecutivoView(BasePresupuestoView):

    @extend_schema(
        summary="Descargar reporte ejecutivo (PDF)",
        description="Solo gerente y administrador. Se genera desde el cálculo guardado.",
        parameters=[PARAMETRO_VER],
        responses=RESPUESTAS_PDF,
    )
    def get(self, request, calculo_id):
        # Primero la empresa (404 si no es suya) y luego el rol (403).
        calculo = obtener_calculo(request.user, calculo_id)

        if not puede_ver_reporte_ejecutivo(request.user):
            return Response(
                {
                    "exito": False,
                    "codigo": "PERMISO_DENEGADO",
                    "mensaje": "El reporte ejecutivo solo está disponible para gerentes y administradores.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        return respuesta_pdf(
            request,
            generar_reporte_ejecutivo(calculo, request.user),
            nombre_archivo_reporte(REPORTE_EJECUTIVO, calculo),
        )


class ReporteEmpresarialView(BasePresupuestoView):

    @extend_schema(
        summary="Descargar reporte empresarial (PDF)",
        description="Administrador, analista y gerente, solo de sus empresas. Se genera desde el cálculo guardado.",
        parameters=[PARAMETRO_VER],
        responses=RESPUESTAS_PDF,
    )
    def get(self, request, calculo_id):
        calculo = obtener_calculo(request.user, calculo_id)

        return respuesta_pdf(
            request,
            generar_reporte_empresarial(calculo, request.user),
            nombre_archivo_reporte(REPORTE_EMPRESARIAL, calculo),
        )
