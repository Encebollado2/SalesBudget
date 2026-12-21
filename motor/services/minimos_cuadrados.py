
from decimal import Decimal, localcontext

from .validaciones import validar_datos_historicos


def calcular_minimos_cuadrados(ventas):
    """
    Calcula la regresión lineal mediante mínimos cuadrados.
    Ecuación: Y = a + bX
    """

    validar_datos_historicos(ventas)

    with localcontext() as contexto:
        contexto.prec = 40

        n = len(ventas)

        x = list(range(1, n + 1))
        y = ventas

        # Calcular sumatorias
        suma_x = sum(x)
        suma_y = sum(y)
        suma_x2 = sum(valor ** 2 for valor in x)
        suma_y2 = sum(valor ** 2 for valor in y)
        suma_xy = sum(xi * yi for xi, yi in zip(x, y))

        # Calcular denominador
        denominador = n * suma_x2 - suma_x ** 2

        if denominador == 0:
            raise ValueError(
                "No se puede calcular la regresión lineal."
            )

        # Calcular pendiente (b)
        numerador = n * suma_xy - suma_x * suma_y

        b = Decimal(numerador) / Decimal(denominador)

        # Calcular intercepto (a)
        a = (Decimal(suma_y) - b * suma_x) / n

        # Calcular coeficiente de determinación R²
        denominador_r2 = denominador * (
            n * suma_y2 - suma_y ** 2
        )

        if denominador_r2 == 0:
            r2 = None
        else:
            r2 = Decimal(numerador ** 2) / Decimal(
                denominador_r2
            )

        # Construir tabla de cálculo
        tabla = []

        for xi, yi in zip(x, y):
            tabla.append({
                "x": xi,
                "y": yi,
                "x2": xi ** 2,
                "xy": xi * yi,
                "y_estimada": a + b * xi
            })

        return {
            "n": n,
            "suma_x": suma_x,
            "suma_y": suma_y,
            "suma_x2": suma_x2,
            "suma_y2": suma_y2,
            "suma_xy": suma_xy,
            "a": a,
            "b": b,
            "r2": r2,
            "tabla": tabla
        }
