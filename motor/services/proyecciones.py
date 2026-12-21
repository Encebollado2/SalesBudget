
from decimal import Decimal, ROUND_HALF_UP, localcontext

from .minimos_cuadrados import calcular_minimos_cuadrados
from .validaciones import validar_horizonte


def generar_proyecciones(ventas, horizonte):
    """
    Genera proyecciones futuras de ventas
    mediante el método de mínimos cuadrados.
    """

    validar_horizonte(horizonte)

    calculo = calcular_minimos_cuadrados(ventas)

    a = calculo["a"]
    b = calculo["b"]
    n = calculo["n"]

    proyecciones = []

    with localcontext() as contexto:
        contexto.prec = 40

        for periodo in range(1, horizonte + 1):

            x = n + periodo

            # Aplicar la ecuación Y = a + bX
            valor_proyectado = a + b * x

            # Validar proyecciones negativas
            if valor_proyectado < 0:
                raise ValueError(
                    f"La proyección del período {x} "
                    "es negativa. Revise los datos históricos."
                )

            # Redondear las unidades
            unidades = int(
                valor_proyectado.quantize(
                    Decimal("1"),
                    rounding=ROUND_HALF_UP
                )
            )

            proyecciones.append({
                "periodo": periodo,
                "x": x,
                "valor_proyectado": valor_proyectado,
                "unidades": unidades
            })

    return {
        **calculo,
        "horizonte": horizonte,
        "proyecciones": proyecciones,
        "total_proyectado": sum(
            p["unidades"] for p in proyecciones
        )
    }
