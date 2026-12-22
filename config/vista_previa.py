"""Vista previa web temporal: no crea cálculos ni modifica entradas."""
import json
import re
from decimal import Decimal, DecimalException

from django.contrib.auth.decorators import login_required, permission_required
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from empresas.services.distribucion import MAX_UNIDADES, distribuir_proyecciones
from motor.services.calculo import ejecutar_calculo_con_periodos
from .entradas import escenarios_visibles


def _error(mensaje, status=400):
    return JsonResponse({"exito": False, "mensaje": mensaje}, status=status)


def _entero(valor):
    # El transporte web usa texto para no perder precisión de BIGINT en JS.
    if not isinstance(valor, str) or not re.fullmatch(r"[0-9]{1,19}", valor):
        raise ValueError("Indica unidades enteras no negativas.")
    entero = int(valor)
    if entero > MAX_UNIDADES:
        raise ValueError("Las unidades exceden el límite admitido.")
    return entero


def _exacto(valor):
    # Los valores numéricos se mantienen exactos al cruzar JSON/JavaScript.
    if type(valor) is int or isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, list):
        return [_exacto(x) for x in valor]
    if isinstance(valor, dict):
        return {k: _exacto(v) for k, v in valor.items()}
    return valor


@never_cache
@login_required(login_url="empresas:ingresar")
@permission_required(
    ("presupuestos.view_escenario", "presupuestos.change_escenario"),
    raise_exception=True,
)
@require_POST
@csrf_protect
def vista_previa(request):
    if request.content_type != "application/json":
        return _error("Envía datos JSON.", 415)
    if len(request.body) > 200_000:
        return _error("El borrador supera el tamaño de la vista previa.", 413)
    try:
        datos = json.loads(request.body)
        if not isinstance(datos, dict):
            raise ValueError("Formato de borrador inválido.")
        identificador = datos.get("escenario")
        if not isinstance(identificador, str) or not re.fullmatch(r"[0-9]{1,18}", identificador):
            raise ValueError("Selecciona un escenario válido.")
        escenario = escenarios_visibles(request.user).filter(pk=int(identificador)).first()
        if escenario is None:
            return _error("Escenario no disponible.", 404)
        if datos.get("tipo_periodo") != escenario.tipo_periodo or datos.get("horizonte") != str(escenario.horizonte):
            return _error("La configuración del escenario cambió. Recarga la página y vuelve a preparar el borrador.", 409)
        historicos = datos.get("historicos")
        lineas = datos.get("lineas")
        if not isinstance(historicos, list) or not 5 <= len(historicos) <= 500:
            raise ValueError("La vista previa requiere entre 5 y 500 históricos.")
        if not isinstance(lineas, list) or not 1 <= len(lineas) <= 100:
            raise ValueError("La vista previa requiere entre 1 y 100 líneas.")
        registros = []
        for fila in historicos:
            if not isinstance(fila, dict) or not isinstance(fila.get("periodo_inicio"), str):
                raise ValueError("Fecha histórica inválida.")
            registros.append({"periodo_inicio": fila["periodo_inicio"], "unidades": _entero(fila.get("unidades"))})
        nombres = set()
        normalizadas = []
        for fila in lineas:
            if not isinstance(fila, dict):
                raise ValueError("Línea de producto inválida.")
            nombre = fila.get("nombre")
            if not isinstance(nombre, str) or not nombre.strip() or len(nombre.strip()) > 100:
                raise ValueError("Cada línea necesita un nombre de 1 a 100 caracteres.")
            nombre = nombre.strip()
            if nombre.casefold() in nombres:
                raise ValueError("No repitas nombres de líneas.")
            nombres.add(nombre.casefold())
            valores = {}
            for campo in ("participacion", "precio"):
                valor = fila.get(campo)
                if not isinstance(valor, str) or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", valor):
                    raise ValueError("Los porcentajes y precios deben tener hasta dos decimales.")
                valores[campo] = valor
            normalizadas.append({"nombre": nombre, **valores})
        calculo = ejecutar_calculo_con_periodos(registros, escenario.tipo_periodo, escenario.horizonte)
        if not calculo["exito"]:
            return _error(calculo["mensaje"])
        distribucion = distribuir_proyecciones(calculo, normalizadas)
        for periodo in distribucion["periodos"]:
            if any(f["ventas_brutas"] > Decimal("999999999999.99") for f in periodo["lineas"]):
                return _error("Las ventas brutas de una línea exceden el límite monetario del modelo previsto.")
    except (ValueError, DecimalException, OverflowError) as error:
        # Mensajes de validación propios y del motor/servicio, no trazas.
        if isinstance(error, (json.JSONDecodeError, UnicodeDecodeError, DecimalException, OverflowError)):
            return _error("Datos inválidos o valores fuera del rango de cálculo.")
        return _error(str(error))
    motor = calculo["datos"]
    periodos = [
        {"x": p["x"], "periodo_inicio": p["periodo_inicio"],
         "valor_proyectado": p["valor_proyectado"], "unidades": p["total_unidades"],
         "ventas_brutas": p["ventas_brutas"], "distribucion": p["lineas"]}
        for p in distribucion["periodos"]
    ]
    return JsonResponse({"exito": True, "datos": _exacto({
        "detalle": {
            "metodo": calculo["metodo"], "version_motor": calculo["version"],
            "tipo_periodo": escenario.tipo_periodo, "horizonte": escenario.horizonte,
            "a": motor["a"], "b": motor["b"], "r2": motor["r2"],
            "sumatorias": {k: motor[k] for k in ("n", "suma_x", "suma_y", "suma_x2", "suma_y2", "suma_xy")},
            "tabla_historica": motor["tabla"], "periodos": periodos,
            "total_proyectado": distribucion["total_unidades"],
        },
        "resumen": {
            "moneda": escenario.empresa.moneda, "unidad_medida": escenario.empresa.unidad_medida,
            "total_unidades": distribucion["total_unidades"],
            "total_ventas_brutas": distribucion["ventas_brutas"],
            "lineas": distribucion["totales_por_linea"],
            "periodos": [{k: p[k] for k in ("periodo_inicio", "unidades", "ventas_brutas")} for p in periodos],
        },
    })})
