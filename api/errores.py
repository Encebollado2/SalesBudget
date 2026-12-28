from rest_framework import status
from rest_framework.response import Response

from presupuestos.services.entradas import (
    ErrorDeDatos,
    RevisionDesactualizada,
)


def respuesta_error_backend(error):

    if isinstance(error, RevisionDesactualizada):

        return Response(
            {
                "exito": False,
                "codigo": error.codigo,
                "mensaje": str(error),
                "revision_enviada": error.enviada,
                "revision_actual": error.actual,
            },
            status=status.HTTP_409_CONFLICT
        )

    if isinstance(error, ErrorDeDatos):

        return Response(
            {
                "exito": False,
                "codigo": error.codigo,
                "mensaje": str(error),
                "errores": error.errores,
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    raise error