"""Generar, guardar y consultar los cálculos del presupuesto de ventas.

Une las tres partes del sistema sin repetir su lógica:
1. Valida el escenario (services/entradas.py).
2. Ejecuta el motor de mínimos cuadrados (motor/services/calculo.py).
3. Distribuye las unidades y calcula ventas brutas (empresas/services/distribucion.py).
4. Guarda el resultado en Calculo, PeriodoProyectado, LineaCalculo y Distribucion.

Cada cálculo es nuevo: nunca se sobrescribe uno anterior.
"""
from datetime import date
from decimal import Decimal

from django.db import transaction

from empresas.services.distribucion import ErrorDistribucion, distribuir_proyecciones
from motor.services.calculo import ejecutar_calculo_con_periodos

from ..models import Calculo, Distribucion, LineaCalculo, PeriodoProyectado
from .entradas import ErrorDeDatos, bloquear_escenario, errores_para_calculo, historicos_como_dict

DIEZ_DECIMALES = Decimal("0.0000000001")
MAX_VENTAS_BRUTAS = Decimal("999999999999.99")  # NUMERIC(14,2)


def _dec(valor):
    """Texto del motor -> Decimal con 10 decimales (para NUMERIC(34,10))."""
    return Decimal(str(valor)).quantize(DIEZ_DECIMALES)


def _texto(valor):
    """Decimal -> texto exacto ("1240.00"); los enteros quedan como "5000"."""
    if valor is None:
        return None
    if isinstance(valor, int):
        return str(valor)
    return format(valor, "f")


def generar_calculo(escenario, revision_entradas):
    """Calcula el presupuesto con los datos guardados del escenario y lo guarda.

    Lanza ErrorDeDatos (400) o RevisionDesactualizada (409).
    Devuelve el objeto Calculo creado.
    """
    with transaction.atomic():
        esc = bloquear_escenario(escenario, revision_entradas)
        errores = errores_para_calculo(esc)
        if errores:
            raise ErrorDeDatos(errores)

        historicos = historicos_como_dict(esc)
        lineas = list(esc.lineas.order_by("orden"))

        respuesta = ejecutar_calculo_con_periodos(historicos, esc.tipo_periodo, esc.horizonte)
        if not respuesta["exito"]:
            raise ErrorDeDatos({"calculo": [respuesta["mensaje"]]})
        try:
            distribucion = distribuir_proyecciones(
                respuesta,
                [{"nombre": l.nombre, "participacion": l.participacion, "precio": l.precio} for l in lineas],
            )
        except ErrorDistribucion as error:
            raise ErrorDeDatos({"lineas": [str(error)]}) from error

        for periodo in distribucion["periodos"]:
            if any(fila["ventas_brutas"] > MAX_VENTAS_BRUTAS for fila in periodo["lineas"]):
                raise ErrorDeDatos({"calculo": ["Las ventas brutas superan el máximo permitido (999 999 999 999,99)."]})

        datos = respuesta["datos"]
        calculo = Calculo.objects.create(
            escenario=esc,
            revision_entradas=esc.revision_entradas,
            metodo=respuesta["metodo"],
            version_motor=respuesta["version"],
            tipo_periodo=esc.tipo_periodo,
            horizonte=esc.horizonte,
            n=datos["n"],
            suma_x=datos["suma_x"],
            suma_y=datos["suma_y"],
            suma_x2=datos["suma_x2"],
            suma_y2=datos["suma_y2"],
            suma_xy=datos["suma_xy"],
            a=_dec(datos["a"]),
            b=_dec(datos["b"]),
            r2=None if datos["r2"] is None else _dec(datos["r2"]),
            total_proyectado=datos["total_proyectado"],
            tabla_historica=datos["tabla"],
            entradas={
                "tipo_periodo": esc.tipo_periodo,
                "horizonte": esc.horizonte,
                "historicos": historicos,
            },
        )

        # Las filas de la distribución vienen en el mismo orden que las líneas.
        lineas_calculo = LineaCalculo.objects.bulk_create(
            LineaCalculo(
                calculo=calculo, nombre=l.nombre, orden=l.orden,
                participacion=l.participacion, precio=l.precio,
            )
            for l in lineas
        )
        periodos = PeriodoProyectado.objects.bulk_create(
            PeriodoProyectado(
                calculo=calculo,
                x=p["x"],
                periodo_inicio=date.fromisoformat(p["periodo_inicio"]),
                valor_proyectado=_dec(p["valor_proyectado"]),
                unidades=p["total_unidades"],
            )
            for p in distribucion["periodos"]
        )
        Distribucion.objects.bulk_create(
            Distribucion(
                periodo_proyectado=periodo,
                linea_calculo=linea,
                unidades=fila["unidades"],
                ventas_brutas=fila["ventas_brutas"],
            )
            for periodo, p in zip(periodos, distribucion["periodos"])
            for linea, fila in zip(lineas_calculo, p["lineas"])
        )

    escenario.revision_entradas = esc.revision_entradas
    return calculo


# --- Consultas (devuelven diccionarios listos para JSON) ---------------------


def datos_basicos_calculo(calculo):
    """Respuesta corta: la de POST /calculos/ y cada fila de la lista."""
    return {
        "id": calculo.pk,
        "escenario_id": calculo.escenario_id,
        "fecha": calculo.fecha.isoformat(),
        "revision_entradas": calculo.revision_entradas,
        "metodo": calculo.metodo,
        "version_motor": calculo.version_motor,
        "vigente": calculo.vigente,
        "total_proyectado": calculo.total_proyectado,
    }


def calculos_de_escenario(escenario):
    """Lista de cálculos del escenario, del más reciente al más antiguo."""
    return [datos_basicos_calculo(c) for c in escenario.calculos.select_related("escenario")]


def _periodos_con_distribucion(calculo):
    return calculo.periodos.prefetch_related("distribuciones__linea_calculo").order_by("x")


def detalle_calculo(calculo):
    """Todo el cálculo: entradas usadas, sumatorias, a, b, r², tabla,
    períodos proyectados, líneas y distribución."""
    periodos = []
    for periodo in _periodos_con_distribucion(calculo):
        filas = sorted(periodo.distribuciones.all(), key=lambda d: d.linea_calculo.orden)
        periodos.append({
            "x": periodo.x,
            "periodo_inicio": periodo.periodo_inicio.isoformat(),
            "valor_proyectado": _texto(periodo.valor_proyectado),
            "unidades": periodo.unidades,
            "ventas_brutas": _texto(sum((d.ventas_brutas for d in filas), Decimal("0.00"))),
            "distribucion": [
                {
                    "linea": d.linea_calculo.nombre,
                    "orden": d.linea_calculo.orden,
                    "unidades": d.unidades,
                    "ventas_brutas": _texto(d.ventas_brutas),
                }
                for d in filas
            ],
        })
    return {
        **datos_basicos_calculo(calculo),
        "tipo_periodo": calculo.tipo_periodo,
        "horizonte": calculo.horizonte,
        "historicos": calculo.entradas.get("historicos", []),
        "sumatorias": {
            "n": calculo.n,
            "suma_x": calculo.suma_x,
            "suma_y": _texto(calculo.suma_y),
            "suma_x2": _texto(calculo.suma_x2),
            "suma_y2": _texto(calculo.suma_y2),
            "suma_xy": _texto(calculo.suma_xy),
        },
        "a": _texto(calculo.a),
        "b": _texto(calculo.b),
        "r2": _texto(calculo.r2),
        "tabla_historica": calculo.tabla_historica,
        "lineas": [
            {
                "nombre": l.nombre,
                "orden": l.orden,
                "participacion": _texto(l.participacion),
                "precio": _texto(l.precio),
            }
            for l in calculo.lineas.order_by("orden")
        ],
        "periodos": periodos,
    }


def resumen_calculo(calculo):
    """Totales del presupuesto por período y por línea (GET /calculos/{id}/resumen/)."""
    empresa = calculo.escenario.empresa
    periodos, por_linea = [], {}
    for periodo in _periodos_con_distribucion(calculo):
        ventas = Decimal("0.00")
        for d in periodo.distribuciones.all():
            ventas += d.ventas_brutas
            total = por_linea.setdefault(
                d.linea_calculo.orden,
                {"nombre": d.linea_calculo.nombre, "unidades": 0, "ventas_brutas": Decimal("0.00")},
            )
            total["unidades"] += d.unidades
            total["ventas_brutas"] += d.ventas_brutas
        periodos.append({
            "periodo_inicio": periodo.periodo_inicio.isoformat(),
            "unidades": periodo.unidades,
            "ventas_brutas": _texto(ventas),
        })
    lineas = [
        {**t, "ventas_brutas": _texto(t["ventas_brutas"])}
        for _, t in sorted(por_linea.items())
    ]
    return {
        "calculo_id": calculo.pk,
        "vigente": calculo.vigente,
        "moneda": empresa.moneda,
        "unidad_medida": empresa.unidad_medida,
        "total_unidades": sum(p["unidades"] for p in periodos),
        "total_ventas_brutas": _texto(sum((Decimal(p["ventas_brutas"]) for p in periodos), Decimal("0.00"))),
        "periodos": periodos,
        "lineas": lineas,
    }
