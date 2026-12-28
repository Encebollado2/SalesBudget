"""Vistas de presentación del frontend, sin modificar el modelo de datos."""
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from empresas.roles import empresas_permitidas
from .entradas import escenarios_visibles
from presupuestos.models import Escenario


@never_cache
@login_required(login_url="empresas:ingresar")
def inicio(request):
    """Panel de inicio construido con los módulos que ya están implementados."""
    ver_empresas = request.user.has_perm("empresas.view_empresa")
    ver_escenarios = request.user.has_perm("presupuestos.view_escenario")
    contexto = {
        "ver_empresas": ver_empresas,
        "ver_escenarios": ver_escenarios,
    }
    empresas = empresas_permitidas(request.user)
    escenarios = escenarios_visibles(request.user)
    if ver_empresas:
        contexto["total_empresas"] = empresas.count()
    if ver_escenarios:
        conteos = dict(
            escenarios.order_by()
            .values_list("tipo_periodo")
            .annotate(total=Count("pk"))
        )
        total = sum(conteos.values())
        contexto.update({
            "total_escenarios": total,
            "frecuencias": [
                {
                    "nombre": etiqueta,
                    "cantidad": conteos.get(tipo, 0),
                    "porcentaje": round(conteos.get(tipo, 0) * 100 / total)
                    if total else 0,
                }
                for tipo, etiqueta in Escenario.TipoPeriodo.choices
            ],
            "recientes": escenarios
            .order_by("-actualizado", "-pk")[:5],
        })
        if ver_empresas:
            contexto["empresas_con_escenarios"] = (
                escenarios.order_by().values("empresa_id").distinct().count()
            )
    return render(request, "empresas/dashboard.html", contexto)
