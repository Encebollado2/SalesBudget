from drf_spectacular.utils import extend_schema
from drf_spectacular.types import OpenApiTypes
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from .serializers import CalculoSerializer
from .services.calculo import ejecutar_calculo_con_periodos


@extend_schema(
    summary="Calcular proyección por mínimos cuadrados",
    request=CalculoSerializer,
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
    },
)
class CalcularProyeccionView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        serializer = CalculoSerializer(
            data=request.data
        )

        if not serializer.is_valid():
            return Response(
                {
                    "exito": False,
                    "codigo": "DATOS_INVALIDOS",
                    "mensaje": "Revise los datos enviados.",
                    "errores": serializer.errors,
                    "datos": None
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        datos = serializer.validated_data

        resultado = ejecutar_calculo_con_periodos(
            historicos=datos["historicos"],
            tipo_periodo=datos["tipo_periodo"],
            horizonte=datos["horizonte"]
        )

        codigo_http = (
            status.HTTP_200_OK
            if resultado["exito"]
            else status.HTTP_400_BAD_REQUEST
        )

        return Response(
            resultado,
            status=codigo_http
        )
