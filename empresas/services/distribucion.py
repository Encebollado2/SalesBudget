"""Distribución de unidades y ventas brutas, independiente del ORM.

El orden de la lista de líneas determina qué línea recibe el remanente.
Los valores monetarios y porcentajes se mantienen como Decimal.
"""
from collections.abc import Mapping
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

CENTAVO = Decimal("0.01")
CIEN = Decimal("100.00")
MAX_PRECIO = Decimal("9999999999.99")  # NUMERIC(12,2) del modelo propuesto
MAX_UNIDADES = 2**63 - 1  # BIGINT del modelo propuesto


class ErrorDistribucion(ValueError):
    """Datos no aptos para generar un presupuesto válido."""


def _decimal(valor, campo):
    if isinstance(valor, bool) or not isinstance(valor, (Decimal, str, int)):
        raise ErrorDistribucion(f"{campo}: usa un número decimal exacto.")
    try:
        numero = Decimal(valor)
    except (InvalidOperation, ValueError) as error:
        raise ErrorDistribucion(f"{campo}: número inválido.") from error
    if not numero.is_finite():
        raise ErrorDistribucion(f"{campo}: número no finito.")
    return numero


def _unidades(valor):
    if type(valor) is not int or not 0 <= valor <= MAX_UNIDADES:
        raise ErrorDistribucion("Las unidades deben ser enteras, no negativas y compatibles con BIGINT.")
    return valor


def _normalizar_lineas(lineas):
    if not isinstance(lineas, (list, tuple)) or not lineas:
        raise ErrorDistribucion("Registre al menos una línea de productos.")
    normalizadas = []
    for orden, linea in enumerate(lineas, 1):
        if not isinstance(linea, Mapping):
            raise ErrorDistribucion(f"Línea {orden}: formato inválido.")
        nombre = linea.get("nombre")
        if not isinstance(nombre, str) or not nombre.strip() or len(nombre.strip()) > 100:
            raise ErrorDistribucion(f"Línea {orden}: el nombre debe contener entre 1 y 100 caracteres.")
        participacion = _decimal(linea.get("participacion"), f"Participación de {nombre}")
        precio = _decimal(linea.get("precio"), f"Precio de {nombre}")
        if not 0 <= participacion <= CIEN:
            raise ErrorDistribucion(f"Participación de {nombre}: debe estar entre 0 y 100.")
        if not 0 < precio <= MAX_PRECIO:
            raise ErrorDistribucion(f"Precio de {nombre}: debe ser mayor a cero y caber en NUMERIC(12,2).")
        if participacion != participacion.quantize(CENTAVO) or precio != precio.quantize(CENTAVO):
            raise ErrorDistribucion(f"Línea {orden}: participación y precio admiten hasta dos decimales.")
        normalizadas.append({
            "orden": orden, "nombre": nombre.strip(),
            "participacion": participacion.quantize(CENTAVO),
            "precio": precio.quantize(CENTAVO),
        })
    if sum((l["participacion"] for l in normalizadas), Decimal(0)) != CIEN:
        raise ErrorDistribucion("La participación total debe ser exactamente 100.00%.")
    return normalizadas


def _distribuir(unidades, lineas):
    filas = []
    asignadas = 0
    for i, linea in enumerate(lineas):
        if i == len(lineas) - 1:
            cantidad = unidades - asignadas
            if cantidad < 0:
                raise ErrorDistribucion(
                    "El remanente de la última línea es negativo; revise los porcentajes y el redondeo."
                )
        else:
            cantidad = int(
                (Decimal(unidades) * linea["participacion"] / CIEN)
                .quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            )
        asignadas += cantidad
        filas.append({
            **linea, "unidades": cantidad,
            "ventas_brutas": (cantidad * linea["precio"]).quantize(CENTAVO),
        })
    return {
        "total_unidades": unidades,
        "lineas": filas,
        "ventas_brutas": sum((f["ventas_brutas"] for f in filas), Decimal("0.00")),
    }


def distribuir_unidades(unidades, lineas):
    """Genera las filas de un período; exige que la participación sume 100%."""
    with localcontext() as contexto:
        contexto.prec = 60
        return _distribuir(_unidades(unidades), _normalizar_lineas(lineas))


def distribuir_proyecciones(respuesta_motor, lineas):
    """Consume la respuesta de ejecutar_calculo_con_periodos, sin invocar HTTP.

    Devuelve una copia de las líneas, períodos y totales, con Decimal en los
    importes. No persiste ni modifica el motor, las líneas o la respuesta.
    Si cualquier período falla, no se devuelve un presupuesto parcial.
    """
    if not isinstance(respuesta_motor, Mapping):
        raise ErrorDistribucion("Respuesta del motor inválida.")
    if respuesta_motor.get("exito") is not True:
        raise ErrorDistribucion(f"Motor sin cálculo válido: {respuesta_motor.get('mensaje', 'sin detalle')}")
    datos = respuesta_motor.get("datos")
    if not isinstance(datos, Mapping):
        raise ErrorDistribucion("El motor no devolvió datos válidos.")
    proyecciones = datos.get("proyecciones")
    if not isinstance(proyecciones, (list, tuple)) or not 1 <= len(proyecciones) <= 12:
        raise ErrorDistribucion("Se requieren entre 1 y 12 proyecciones.")
    horizonte = datos.get("horizonte")
    if type(horizonte) is not int or horizonte != len(proyecciones):
        raise ErrorDistribucion("El horizonte no coincide con las proyecciones.")

    with localcontext() as contexto:
        contexto.prec = 60
        lineas = _normalizar_lineas(lineas)
        periodos = []
        ultima_fecha = None
        acumulado = [dict(l, unidades=0, ventas_brutas=Decimal("0.00")) for l in lineas]
        for i, proyeccion in enumerate(proyecciones, 1):
            if not isinstance(proyeccion, Mapping):
                raise ErrorDistribucion("Proyección inválida.")
            unidades = _unidades(proyeccion.get("unidades"))
            valor = _decimal(proyeccion.get("valor_proyectado"), "Proyección original")
            if valor < 0 or valor >= Decimal(MAX_UNIDADES) + Decimal("0.5"):
                raise ErrorDistribucion("Proyección original negativa o fuera de rango.")
            if int(valor.quantize(Decimal("1"), rounding=ROUND_HALF_UP)) != unidades:
                raise ErrorDistribucion("El valor proyectado no coincide con las unidades redondeadas.")
            inicio = proyeccion.get("periodo_inicio")
            try:
                fecha = date.fromisoformat(inicio)
                if fecha.isoformat() != inicio or (ultima_fecha and fecha <= ultima_fecha):
                    raise ValueError
            except (TypeError, ValueError) as error:
                raise ErrorDistribucion("Las fechas proyectadas deben ser ISO y estar ordenadas sin duplicados.") from error
            ultima_fecha = fecha
            if type(proyeccion.get("periodo")) is not int or proyeccion["periodo"] != i:
                raise ErrorDistribucion("Numeración de períodos inválida.")
            x = proyeccion.get("x")
            if type(x) is not int or x < 1:
                raise ErrorDistribucion("Índice X inválido.")
            resultado = _distribuir(unidades, lineas)
            periodos.append({
                "periodo": i, "x": x, "periodo_inicio": inicio,
                "valor_proyectado": valor, **resultado,
            })
            for total, fila in zip(acumulado, resultado["lineas"]):
                total["unidades"] += fila["unidades"]
                total["ventas_brutas"] += fila["ventas_brutas"]

        total_unidades = sum(p["total_unidades"] for p in periodos)
        reportado = datos.get("total_proyectado")
        if type(reportado) is not int or reportado != total_unidades:
            raise ErrorDistribucion("El total proyectado del motor no coincide con sus períodos.")
        return {
            "periodos": periodos,
            "totales_por_linea": acumulado,
            "total_unidades": total_unidades,
            "ventas_brutas": sum((p["ventas_brutas"] for p in periodos), Decimal("0.00")),
        }
