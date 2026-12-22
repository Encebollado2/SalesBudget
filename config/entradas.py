"""Pantalla web de datos y cálculos persistentes con las APIs del Sprint 2."""
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from empresas.roles import ROLES, empresas_permitidas, puede_modificar, rol_de
from presupuestos.models import Escenario


def escenarios_visibles(usuario):
    return Escenario.objects.select_related("empresa").filter(
        empresa__in=empresas_permitidas(usuario)
    )


@never_cache
@login_required(login_url="empresas:ingresar")
@permission_required("presupuestos.view_escenario", raise_exception=True)
@require_GET
def preparar_entradas(request):
    if not request.user.is_superuser and rol_de(request.user) not in ROLES:
        raise PermissionDenied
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
        "puede_editar": puede_modificar(request.user),
    })
