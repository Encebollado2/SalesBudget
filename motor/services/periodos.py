
from datetime import date, timedelta


TIPOS_PERIODO = {
    "semanal",
    "mensual",
    "trimestral",
    "anual"
}


def convertir_fecha(valor):
    if type(valor) is date:
        return valor

    try:
        return date.fromisoformat(valor)
    except (ValueError, TypeError):
        raise ValueError(
            "Fecha inválida. Utilice el formato AAAA-MM-DD."
        )


def sumar_meses(fecha, meses):
    total = fecha.year * 12 + fecha.month - 1 + meses

    anio = total // 12
    mes = total % 12 + 1

    return date(anio, mes, 1)


def siguiente_periodo(fecha, tipo_periodo):
    fecha = convertir_fecha(fecha)

    if tipo_periodo == "semanal":
        return fecha + timedelta(days=7)

    if tipo_periodo == "mensual":
        return sumar_meses(fecha, 1)

    if tipo_periodo == "trimestral":
        return sumar_meses(fecha, 3)

    if tipo_periodo == "anual":
        return sumar_meses(fecha, 12)

    raise ValueError("Tipo de período no válido.")


def validar_periodos(fechas, tipo_periodo):

    if tipo_periodo not in TIPOS_PERIODO:
        raise ValueError("Tipo de período no válido.")

    if not isinstance(fechas, (list, tuple)):
        raise ValueError("Las fechas deben ser una lista.")

    if len(fechas) < 5:
        raise ValueError(
            "Se requieren al menos 5 períodos históricos."
        )

    fechas = [convertir_fecha(f) for f in fechas]

    if len(fechas) != len(set(fechas)):
        raise ValueError("Existen períodos duplicados.")

    for fecha in fechas:

        if tipo_periodo == "semanal":
            if fecha.weekday() != 0:
                raise ValueError(
                    "El período semanal debe iniciar un lunes."
                )

        elif fecha.day != 1:
            raise ValueError(
                "El período debe iniciar el primer día del mes."
            )

        if tipo_periodo == "trimestral":
            if fecha.month not in (1, 4, 7, 10):
                raise ValueError(
                    "El trimestre debe iniciar en enero, "
                    "abril, julio u octubre."
                )

        if tipo_periodo == "anual" and fecha.month != 1:
            raise ValueError(
                "El período anual debe iniciar en enero."
            )

    for i in range(1, len(fechas)):

        esperada = siguiente_periodo(
            fechas[i - 1],
            tipo_periodo
        )

        if fechas[i] != esperada:
            raise ValueError(
                f"Períodos no consecutivos. "
                f"Se esperaba {esperada.isoformat()}."
            )

    return True


def generar_fechas_futuras(
    ultima_fecha,
    tipo_periodo,
    horizonte
):
    from .validaciones import validar_horizonte

    validar_horizonte(horizonte)

    fecha = convertir_fecha(ultima_fecha)
    fechas = []

    for _ in range(horizonte):
        fecha = siguiente_periodo(fecha, tipo_periodo)
        fechas.append(fecha.isoformat())

    return fechas
