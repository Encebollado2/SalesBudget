
from decimal import Decimal

from .proyecciones import generar_proyecciones


def serializar_resultado(valor):
    """
    Convierte los resultados matemáticos
    a valores compatibles con JSON.
    """

    if isinstance(valor, Decimal):
        return format(valor, "f")

    if isinstance(valor, dict):
        return {
            clave: serializar_resultado(dato)
            for clave, dato in valor.items()
        }

    if isinstance(valor, (list, tuple)):
        return [
            serializar_resultado(elemento)
            for elemento in valor
        ]

    return valor


def ejecutar_calculo(ventas, horizonte):
    """
    Punto de entrada principal del motor matemático.
    """

    try:
        resultado = generar_proyecciones(
            ventas,
            horizonte
        )

        return {
            "exito": True,
            "codigo": "CALCULO_EXITOSO",
            "mensaje": "Proyección generada correctamente.",
            "metodo": "minimos_cuadrados",
            "version": "1.0",
            "datos": serializar_resultado(resultado)
        }

    except ValueError as error:
        return {
            "exito": False,
            "codigo": "ERROR_VALIDACION",
            "mensaje": str(error),
            "datos": None
        }



def ejecutar_calculo_con_periodos(
    historicos,
    tipo_periodo,
    horizonte
):
    from .periodos import (
        convertir_fecha,
        validar_periodos,
        generar_fechas_futuras
    )

    try:
        if not isinstance(historicos, (list, tuple)):
            raise ValueError(
                "Los históricos deben ser una lista."
            )

        registros = []

        for registro in historicos:

            if not isinstance(registro, dict):
                raise ValueError(
                    "Cada histórico debe ser un objeto."
                )

            if (
                "periodo_inicio" not in registro
                or "unidades" not in registro
            ):
                raise ValueError(
                    "Cada histórico requiere "
                    "periodo_inicio y unidades."
                )

            registros.append({
                "periodo_inicio": convertir_fecha(
                    registro["periodo_inicio"]
                ),
                "unidades": registro["unidades"]
            })

        # Ordenar cronológicamente
        registros.sort(
            key=lambda r: r["periodo_inicio"]
        )

        fechas = [
            r["periodo_inicio"]
            for r in registros
        ]

        ventas = [
            r["unidades"]
            for r in registros
        ]

        # Validar períodos históricos
        validar_periodos(fechas, tipo_periodo)

        # Ejecutar motor matemático
        respuesta = ejecutar_calculo(
            ventas,
            horizonte
        )

        if not respuesta["exito"]:
            return respuesta

        datos = respuesta["datos"]

        # Generar fechas de las proyecciones
        fechas_futuras = generar_fechas_futuras(
            fechas[-1],
            tipo_periodo,
            horizonte
        )

        # Agregar fechas a la tabla histórica
        for fila, fecha in zip(
            datos["tabla"], fechas
        ):
            fila["periodo_inicio"] = fecha.isoformat()

        # Agregar fechas a las proyecciones
        for proyeccion, fecha in zip(
            datos["proyecciones"],
            fechas_futuras
        ):
            proyeccion["periodo_inicio"] = fecha

        datos["tipo_periodo"] = tipo_periodo

        datos["fecha_inicio_historico"] = (
            fechas[0].isoformat()
        )

        datos["fecha_fin_historico"] = (
            fechas[-1].isoformat()
        )

        return respuesta

    except (ValueError, TypeError, OverflowError) as error:
        return {
            "exito": False,
            "codigo": "ERROR_VALIDACION",
            "mensaje": str(error),
            "datos": None
        }
