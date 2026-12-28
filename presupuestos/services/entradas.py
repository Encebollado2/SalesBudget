"""Servicios de los datos de entrada de un escenario: ventas históricas y
líneas de producto. La API los llama directamente; aquí está toda la lógica.

Errores que pueden lanzar (la API los convierte en respuestas HTTP):
- ErrorDeDatos            -> 400 DATOS_INVALIDOS   (atributo .errores: dict)
- RevisionDesactualizada  -> 409 REVISION_DESACTUALIZADA
"""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction

from motor.services.periodos import validar_periodos

from ..models import Escenario, LineaProducto, VentaHistorica, error_inicio_periodo

CIEN = Decimal("100.00")
CENTAVO = Decimal("0.01")
MAX_BIGINT = 9223372036854775807
MAX_PRECIO = Decimal("9999999999.99")  # NUMERIC(12,2)

MODO_MANUAL = "manual"
MODO_AUTOMATICO = "automatico"


class ErrorDeDatos(Exception):
    """Datos inválidos. errores = {"campo": ["mensaje", ...]}."""

    codigo = "DATOS_INVALIDOS"

    def __init__(self, errores):
        self.errores = errores
        super().__init__("Revise los datos enviados.")


class RevisionDesactualizada(Exception):
    """La revision_entradas enviada no es la actual del escenario."""

    codigo = "REVISION_DESACTUALIZADA"

    def __init__(self, enviada, actual):
        self.enviada = enviada
        self.actual = actual
        super().__init__(
            f"Los datos del escenario cambiaron (revisión actual {actual}, enviada {enviada}). "
            "Vuelva a cargarlos antes de guardar o calcular."
        )


# --- Utilidades -------------------------------------------------------------


def bloquear_escenario(escenario, revision_entradas):
    """Bloquea la fila del escenario hasta el fin de la transacción y verifica
    que la revisión enviada sea la actual. Usar dentro de transaction.atomic()."""
    if type(revision_entradas) is not int:
        raise ErrorDeDatos({"revision_entradas": ["Envíe la revisión actual del escenario (número entero)."]})
    actual = Escenario.objects.select_for_update().get(pk=escenario.pk)
    if actual.revision_entradas != revision_entradas:
        raise RevisionDesactualizada(revision_entradas, actual.revision_entradas)
    return actual


def _fecha(valor):
    if type(valor) is date:
        return valor
    if isinstance(valor, str):
        try:
            fecha = date.fromisoformat(valor)
            if fecha.isoformat() == valor:
                return fecha
        except ValueError:
            pass
    return None


def _entero(valor):
    """Entero no negativo compatible con BIGINT, o None si no lo es."""
    if type(valor) is int and 0 <= valor <= MAX_BIGINT:
        return valor
    return None


def _decimal(valor):
    """Decimal exacto con hasta 2 decimales (texto, entero o Decimal), o None."""
    if isinstance(valor, bool) or not isinstance(valor, (str, int, Decimal)):
        return None
    try:
        numero = Decimal(valor)
    except (InvalidOperation, ValueError):
        return None
    if not numero.is_finite() or numero != numero.quantize(CENTAVO):
        return None
    return numero.quantize(CENTAVO)


def participaciones_desde_unidades(unidades):
    """Convierte unidades vendidas en porcentajes que suman exactamente 100,00.

    Cada porcentaje se redondea a 2 decimales (ROUND_HALF_UP). La diferencia
    que deja el redondeo se suma a la línea con más unidades vendidas (si hay
    empate, a la última de ellas), así ningún porcentaje queda negativo.
    """
    if not unidades:
        raise ValueError("Registre al menos una línea de producto.")
    total = sum(unidades)
    if total <= 0:
        raise ValueError("La suma de unidades vendidas debe ser mayor que cero.")
    valores = [
        (Decimal(u) * 100 / Decimal(total)).quantize(CENTAVO, rounding=ROUND_HALF_UP)
        for u in unidades
    ]
    ajuste = CIEN - sum(valores)
    if ajuste:
        mayor = max(unidades)
        indice = max(i for i, u in enumerate(unidades) if u == mayor)
        valores[indice] += ajuste
    if any(v < 0 for v in valores):  # No debería ocurrir; se deja por seguridad.
        raise ValueError("El ajuste del redondeo produjo un porcentaje negativo.")
    return valores


# --- Ventas históricas -------------------------------------------------------


def historicos_como_dict(escenario):
    """Ventas del escenario en orden cronológico, listas para JSON."""
    return [
        {"periodo_inicio": v.periodo_inicio.isoformat(), "unidades": v.unidades}
        for v in escenario.ventas.order_by("periodo_inicio")
    ]


def reemplazar_historicos(escenario, historicos, revision_entradas):
    """Reemplaza todas las ventas históricas del escenario (PUT).

    historicos: [{"periodo_inicio": "AAAA-MM-DD", "unidades": int}, ...]
    Guarda todo o nada, y revision_entradas sube una sola vez.
    Devuelve {"revision_entradas": int, "historicos": [...]}.
    """
    with transaction.atomic():
        esc = bloquear_escenario(escenario, revision_entradas)
        if not isinstance(historicos, (list, tuple)):
            raise ErrorDeDatos({"historicos": ["Envíe una lista de ventas históricas."]})

        errores, filas, vistas = [], [], set()
        for i, item in enumerate(historicos, start=1):
            if not isinstance(item, dict):
                errores.append(f"Fila {i}: formato inválido.")
                continue
            fecha = _fecha(item.get("periodo_inicio"))
            unidades = _entero(item.get("unidades"))
            if fecha is None:
                errores.append(f"Fila {i}: fecha inválida. Use el formato AAAA-MM-DD.")
            elif error_inicio_periodo(fecha, esc.tipo_periodo):
                errores.append(f"Fila {i}: {error_inicio_periodo(fecha, esc.tipo_periodo)}")
            elif fecha in vistas:
                errores.append(f"Fila {i}: el período {fecha.isoformat()} está repetido.")
            if unidades is None:
                errores.append(f"Fila {i}: las unidades deben ser un número entero no negativo.")
            if fecha is not None:
                vistas.add(fecha)
            filas.append((fecha, unidades))
        if errores:
            raise ErrorDeDatos({"historicos": errores})

        # QuerySet.delete y bulk_create no llaman a save()/delete() del modelo,
        # por eso la revisión no sube por cada fila; se sube una vez al final.
        VentaHistorica.objects.filter(escenario=esc).delete()
        VentaHistorica.objects.bulk_create(
            VentaHistorica(escenario=esc, periodo_inicio=f, unidades=u) for f, u in sorted(filas)
        )
        esc.marcar_entradas_modificadas()

    escenario.revision_entradas = esc.revision_entradas
    return {"revision_entradas": esc.revision_entradas, "historicos": historicos_como_dict(esc)}


# --- Líneas de producto ------------------------------------------------------


def modo_de_lineas(escenario):
    """'automatico' si todas las líneas tienen unidades vendidas; si no, 'manual'."""
    lineas = list(escenario.lineas.all())
    if lineas and all(l.unidades_vendidas is not None for l in lineas):
        return MODO_AUTOMATICO
    return MODO_MANUAL


def lineas_como_dict(escenario):
    """Líneas del escenario por orden, con decimales como texto."""
    return [
        {
            "nombre": l.nombre,
            "orden": l.orden,
            "participacion": format(l.participacion, "f"),
            "precio": format(l.precio, "f"),
            "unidades_vendidas": l.unidades_vendidas,
        }
        for l in escenario.lineas.order_by("orden")
    ]


def reemplazar_lineas(escenario, lineas, revision_entradas):
    """Reemplaza todas las líneas de producto del escenario (PUT).

    lineas: [{"nombre", "orden", "precio", y "participacion" o "unidades_vendidas"}]
    - Modo manual: todas las líneas traen participacion y ninguna unidades_vendidas.
    - Modo automático: todas traen unidades_vendidas y ninguna participacion;
      los porcentajes se calculan con participaciones_desde_unidades.
    No se permite mezclar los dos modos.
    Devuelve {"revision_entradas": int, "modo": str, "lineas": [...]}.
    """
    with transaction.atomic():
        esc = bloquear_escenario(escenario, revision_entradas)
        if not isinstance(lineas, (list, tuple)):
            raise ErrorDeDatos({"lineas": ["Envíe una lista de líneas de producto."]})

        errores, filas = [], []
        nombres, ordenes = set(), set()
        for i, item in enumerate(lineas, start=1):
            if not isinstance(item, dict):
                errores.append(f"Línea {i}: formato inválido.")
                continue
            nombre = item.get("nombre")
            nombre = nombre.strip() if isinstance(nombre, str) else ""
            if not 1 <= len(nombre) <= 100:
                errores.append(f"Línea {i}: el nombre es obligatorio (máximo 100 caracteres).")
            elif nombre.casefold() in nombres:
                errores.append(f"Línea {i}: el nombre «{nombre}» está repetido.")
            nombres.add(nombre.casefold())

            orden = item.get("orden")
            if type(orden) is not int or orden < 1:
                errores.append(f"Línea {i}: el orden debe ser un entero mayor o igual a 1.")
            elif orden in ordenes:
                errores.append(f"Línea {i}: el orden {orden} está repetido.")
            ordenes.add(orden)

            precio = _decimal(item.get("precio"))
            if precio is None or not 0 < precio <= MAX_PRECIO:
                errores.append(f"Línea {i}: el precio debe ser mayor que cero, con hasta 2 decimales.")

            participacion = item.get("participacion")
            if participacion is not None:
                participacion = _decimal(participacion)
                if participacion is None or not 0 <= participacion <= CIEN:
                    errores.append(f"Línea {i}: la participación debe estar entre 0 y 100, con hasta 2 decimales.")
                    participacion = Decimal("0.00")

            unidades = item.get("unidades_vendidas")
            if unidades is not None:
                unidades = _entero(unidades)
                if unidades is None:
                    errores.append(f"Línea {i}: las unidades vendidas deben ser un entero no negativo.")
                    unidades = 0

            filas.append({
                "nombre": nombre, "orden": orden, "precio": precio,
                "participacion": participacion, "unidades_vendidas": unidades,
                "tiene_participacion": item.get("participacion") is not None,
                "tiene_unidades": item.get("unidades_vendidas") is not None,
            })

        if all(f["tiene_unidades"] and not f["tiene_participacion"] for f in filas) and filas:
            modo = MODO_AUTOMATICO
        elif all(f["tiene_participacion"] and not f["tiene_unidades"] for f in filas):
            modo = MODO_MANUAL
        else:
            modo = None
            errores.append(
                "No mezcle los dos modos: envíe participacion en todas las líneas "
                "(porcentajes manuales) o unidades_vendidas en todas (cálculo automático)."
            )

        if not errores and modo == MODO_AUTOMATICO:
            try:
                porcentajes = participaciones_desde_unidades([f["unidades_vendidas"] for f in filas])
            except ValueError as error:
                errores.append(str(error))
            else:
                for fila, porcentaje in zip(filas, porcentajes):
                    fila["participacion"] = porcentaje

        if errores:
            raise ErrorDeDatos({"lineas": errores})

        LineaProducto.objects.filter(escenario=esc).delete()
        LineaProducto.objects.bulk_create(
            LineaProducto(
                escenario=esc,
                nombre=f["nombre"],
                orden=f["orden"],
                participacion=f["participacion"],
                unidades_vendidas=f["unidades_vendidas"],
                precio=f["precio"],
            )
            for f in sorted(filas, key=lambda f: f["orden"])
        )
        esc.marcar_entradas_modificadas()

    escenario.revision_entradas = esc.revision_entradas
    return {"revision_entradas": esc.revision_entradas, "modo": modo, "lineas": lineas_como_dict(esc)}


def calcular_participaciones(escenario):
    """Recalcula y guarda los porcentajes de las líneas ya registradas desde
    sus unidades vendidas (mismo redondeo que el modo automático)."""
    lineas = list(escenario.lineas.order_by("orden"))
    if not lineas:
        raise ValueError("El escenario no tiene líneas de producto.")
    if any(linea.unidades_vendidas is None for linea in lineas):
        raise ValueError("Todas las líneas deben tener unidades vendidas para calcular la participación.")
    porcentajes = participaciones_desde_unidades([l.unidades_vendidas for l in lineas])
    for linea, porcentaje in zip(lineas, porcentajes):
        linea.participacion = porcentaje

    with transaction.atomic():
        LineaProducto.objects.bulk_update(lineas, ["participacion"])
        escenario.marcar_entradas_modificadas()
    return [(linea.nombre, linea.participacion) for linea in lineas]


# --- Validaciones antes de calcular -----------------------------------------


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


def errores_para_calculo(escenario):
    """Errores agrupados como en la API: {"historicos": [...], "lineas": [...]}.
    Diccionario vacío si el escenario está listo para calcular."""
    errores = {"historicos": validar_historicos(escenario), "lineas": validar_participaciones(escenario)}
    return {campo: lista for campo, lista in errores.items() if lista}


def validar_escenario_para_calculo(escenario):
    return validar_historicos(escenario) + validar_participaciones(escenario)
