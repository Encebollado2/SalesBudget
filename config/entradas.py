"""Presentación de borradores de entradas (sin escritura ni API provisional)."""
from django.contrib.auth.decorators import login_required, permission_required
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from presupuestos.models import Escenario

try:
    from empresas.roles import empresas_permitidas
except ModuleNotFoundError as error:
    if error.name != "empresas.roles":
        raise
    empresas_permitidas = None


def escenarios_visibles(usuario):
    escenarios = Escenario.objects.select_related("empresa")
    # Al integrar el backend, respetar la asignación usuario-empresa.
    if empresas_permitidas is not None:
        escenarios = escenarios.filter(empresa__in=empresas_permitidas(usuario))
    return escenarios


@never_cache
@login_required(login_url="empresas:ingresar")
@permission_required(
    ("presupuestos.view_escenario", "presupuestos.change_escenario"),
    raise_exception=True,
)
@require_GET
def preparar_entradas(request):
    """Consulta escenarios autorizados, sin guardar el borrador."""
    escenarios = list(escenarios_visibles(request.user))
    seleccionado = next(
        (e for e in escenarios if str(e.pk) == request.GET.get("escenario")),
        escenarios[0] if escenarios else None,
    )
    if request.GET.get("escenario") and (
        seleccionado is None or str(seleccionado.pk) != request.GET["escenario"]
    ):
        raise Http404("Escenario no disponible.")
    return render(request, "presupuestos/entradas.html", {
        "escenarios": escenarios,
        "seleccionado": seleccionado,
    })
