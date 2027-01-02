"""Reportes PDF del presupuesto (S3-02 y S3-03).

Los reportes se generan SOLO desde un cálculo guardado: no recalculan ni
modifican nada. Los datos salen de detalle_calculo y resumen_calculo, los
mismos que usa la API, así el PDF coincide con lo que se ve en pantalla.

Funciones para la API:
- puede_ver_reporte_ejecutivo(usuario) -> bool
- generar_reporte_ejecutivo(calculo, usuario) -> bytes (PDF)
- generar_reporte_empresarial(calculo, usuario) -> bytes (PDF)
- nombre_archivo_reporte(tipo, calculo) -> "reporte-ejecutivo-calculo-12.pdf"
"""
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from empresas.roles import ROL_ADMINISTRADOR, ROL_GERENTE, rol_de

from .calculos import detalle_calculo, resumen_calculo
from .reportes_pdf import pdf_ejecutivo, pdf_empresarial

REPORTE_EJECUTIVO = "ejecutivo"
REPORTE_EMPRESARIAL = "empresarial"
TIPOS_REPORTE = (REPORTE_EJECUTIVO, REPORTE_EMPRESARIAL)


def puede_ver_reporte_ejecutivo(usuario):
    """El reporte ejecutivo es para el gerente; el administrador también lo ve."""
    if not usuario.is_authenticated or not usuario.is_active:
        return False
    return usuario.is_superuser or rol_de(usuario) in (ROL_ADMINISTRADOR, ROL_GERENTE)


def porcentaje(parte, base):
    """parte ÷ base × 100 con 2 decimales. None si la base es cero (no se divide)."""
    parte, base = Decimal(str(parte)), Decimal(str(base))
    if base == 0:
        return None
    return (parte * 100 / base).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _nombre_usuario(usuario):
    if usuario is None:
        return ""
    return usuario.get_full_name() or usuario.get_username()


def datos_reporte(calculo, usuario=None):
    """Todo lo que necesitan los dos reportes, como diccionario."""
    detalle = detalle_calculo(calculo)
    resumen = resumen_calculo(calculo)
    escenario = calculo.escenario
    empresa = escenario.empresa

    historicos = detalle["historicos"]
    periodos = detalle["periodos"]
    total_ventas = Decimal(resumen["total_ventas_brutas"])

    resumen_lineas = [
        {**linea, "participacion_ventas": porcentaje(linea["ventas_brutas"], total_ventas)}
        for linea in resumen["lineas"]
    ]

    lider = None
    if resumen_lineas and total_ventas > 0:
        lider = max(resumen_lineas, key=lambda linea: Decimal(linea["ventas_brutas"]))  # empate: la primera

    ultimo_historico = historicos[-1]["unidades"] if historicos else 0
    primer_proyectado = periodos[0]["unidades"] if periodos else 0

    return {
        "empresa": empresa.nombre,
        "unidad_medida": empresa.unidad_medida,
        "moneda": resumen["moneda"],
        "escenario": escenario.nombre,
        "calculo_id": calculo.pk,
        "fecha": timezone.localtime(calculo.fecha).strftime("%d/%m/%Y %H:%M"),
        "generado": timezone.localtime().strftime("%d/%m/%Y %H:%M"),
        "usuario": _nombre_usuario(usuario),
        "revision_entradas": calculo.revision_entradas,
        "vigente": calculo.vigente,
        "version_motor": calculo.version_motor,
        "tipo_periodo": calculo.tipo_periodo,
        "horizonte": calculo.horizonte,
        "historicos": historicos,
        "tabla_historica": detalle["tabla_historica"],
        "sumatorias": detalle["sumatorias"],
        "a": detalle["a"],
        "b": detalle["b"],
        "r2": detalle["r2"],
        "lineas": detalle["lineas"],
        "periodos": periodos,
        "resumen_periodos": resumen["periodos"],
        "resumen_lineas": resumen_lineas,
        "total_unidades": resumen["total_unidades"],
        "total_ventas_brutas": resumen["total_ventas_brutas"],
        "indicadores": {
            "total_unidades": resumen["total_unidades"],
            "total_ventas_brutas": resumen["total_ventas_brutas"],
            "linea_lider": lider["nombre"] if lider else None,
            "ventas_linea_lider": lider["ventas_brutas"] if lider else None,
            "ultimo_historico": ultimo_historico,
            "primer_proyectado": primer_proyectado,
            "crecimiento": porcentaje(primer_proyectado - ultimo_historico, ultimo_historico),
        },
    }


def generar_reporte_empresarial(calculo, usuario=None):
    return pdf_empresarial(datos_reporte(calculo, usuario))


def generar_reporte_ejecutivo(calculo, usuario=None):
    return pdf_ejecutivo(datos_reporte(calculo, usuario))


def nombre_archivo_reporte(tipo, calculo):
    return f"reporte-{tipo}-calculo-{calculo.pk}.pdf"
