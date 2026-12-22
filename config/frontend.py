"""Vistas de presentación del frontend, sin modificar el modelo de datos."""
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import render

from empresas.models import Empresa
from presupuestos.models import Escenario


@login_required(login_url="empresas:ingresar")
def inicio(request):
    """Panel de inicio construido con los módulos que ya están implementados."""
    ver_empresas = request.user.has_perm("empresas.view_empresa")
    ver_escenarios = request.user.has_perm("presupuestos.view_escenario")
    contexto = {
        "ver_empresas": ver_empresas,
        "ver_escenarios": ver_escenarios,
    }
    if ver_empresas:
        contexto["total_empresas"] = Empresa.objects.count()
    if ver_escenarios:
        conteos = dict(
            Escenario.objects.order_by()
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
            "recientes": Escenario.objects.select_related("empresa")
            .order_by("-actualizado", "-pk")[:5],
        })
        if ver_empresas:
            contexto["empresas_con_escenarios"] = (
                Escenario.objects.order_by().values("empresa_id").distinct().count()
            )
    return render(request, "empresas/dashboard.html", contexto)
