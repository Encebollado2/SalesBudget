
def validar_datos_historicos(ventas):
    """Valida las ventas históricas antes del cálculo."""

    if not isinstance(ventas, (list, tuple)):
        raise ValueError(
            "Las ventas deben proporcionarse en una lista."
        )

    if len(ventas) < 5:
        raise ValueError(
            "Se requieren al menos 5 períodos históricos."
        )

    for indice, venta in enumerate(ventas, start=1):

        if type(venta) is not int:
            raise ValueError(
                f"Las unidades del período {indice} "
                "deben ser números enteros."
            )

        if venta < 0:
            raise ValueError(
                f"Las ventas del período {indice} "
                "no pueden ser negativas."
            )

    return True


def validar_horizonte(horizonte):
    """Valida la cantidad de períodos que se proyectarán."""

    if type(horizonte) is not int:
        raise ValueError(
            "El horizonte debe ser un número entero."
        )

    if not 1 <= horizonte <= 12:
        raise ValueError(
            "El horizonte debe estar entre 1 y 12 períodos."
        )

    return True
