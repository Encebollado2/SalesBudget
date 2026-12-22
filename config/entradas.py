"""Presentación de borradores de entradas (sin escritura ni API provisional)."""
from django.contrib.auth.decorators import login_required, permission_required
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from presupuestos.models import Escenario


@never_cache
@login_required(login_url="empresas:ingresar")
@permission_required(
    ("presupuestos.view_escenario", "presupuestos.change_escenario"),
    raise_exception=True,
)
@require_GET
def preparar_entradas(request):
    """Usa los permisos globales actuales; la asignación usuario-empresa es futura."""
    escenarios = list(Escenario.objects.select_related("empresa"))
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
