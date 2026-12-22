"""Validaciones y ajustes de los datos de entrada antes de calcular."""
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from motor.services.periodos import validar_periodos

from ..models import LineaProducto

CIEN = Decimal("100.00")
CENTAVO = Decimal("0.01")


def calcular_participaciones(escenario):
    """Calcula la participación de cada línea desde sus unidades vendidas.

    Las primeras líneas se redondean a 2 decimales (redondeo aritmético) y la
    última recibe el remanente, para que la suma sea exactamente 100,00 %.
    """
    lineas = list(escenario.lineas.order_by("orden"))
    if not lineas:
        raise ValueError("El escenario no tiene líneas de producto.")
    if any(linea.unidades_vendidas is None for linea in lineas):
        raise ValueError("Todas las líneas deben tener unidades vendidas para calcular la participación.")
    total = sum(linea.unidades_vendidas for linea in lineas)
    if total == 0:
        raise ValueError("La suma de unidades vendidas debe ser mayor que cero.")

    acumulado = Decimal("0.00")
    for linea in lineas[:-1]:
        linea.participacion = (Decimal(linea.unidades_vendidas) * 100 / Decimal(total)).quantize(
            CENTAVO, rounding=ROUND_HALF_UP
        )
        acumulado += linea.participacion
    lineas[-1].participacion = CIEN - acumulado

    with transaction.atomic():
        LineaProducto.objects.bulk_update(lineas, ["participacion"])
        escenario.marcar_entradas_modificadas()
    return [(linea.nombre, linea.participacion) for linea in lineas]


def validar_participaciones(escenario):
    """Devuelve una lista de errores (vacía si se puede calcular)."""
    lineas = list(escenario.lineas.all())
    if not lineas:
        return ["Registre al menos una línea de producto."]
    total = sum((linea.participacion for linea in lineas), Decimal("0.00"))
    if total != CIEN:
        return [f"La participación total es {total} %; debe ser exactamente 100,00 %."]
    return []


def validar_historicos(escenario):
    """Mínimo 5 períodos, sin duplicados y consecutivos (reglas del motor)."""
    fechas = [venta.periodo_inicio for venta in escenario.ventas.order_by("periodo_inicio")]
    try:
        validar_periodos(fechas, escenario.tipo_periodo)
    except ValueError as error:
        return [str(error)]
    return []


def validar_escenario_para_calculo(escenario):
    return validar_historicos(escenario) + validar_participaciones(escenario)
