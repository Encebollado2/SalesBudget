from django.contrib import messages
from django.contrib.auth.decorators import (
    login_required,
    permission_required,
)
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from empresas.roles import empresas_permitidas, puede_modificar

from .forms import EscenarioForm
from .models import Escenario


def _escenarios_permitidos(usuario):
    return Escenario.objects.select_related("empresa").filter(
        empresa__in=empresas_permitidas(usuario)
    )


def _empresa_del_filtro(request):
    empresa_id = request.GET.get("empresa")

    if empresa_id and empresa_id.isdecimal():
        return get_object_or_404(
            empresas_permitidas(request.user),
            pk=empresa_id
        )

    return None


def _lista_url(empresa):
    url = reverse("presupuestos:lista")

    return f"{url}?empresa={empresa.pk}" if empresa else url


@login_required(login_url="empresas:ingresar")
@permission_required(
    "presupuestos.view_escenario",
    raise_exception=True
)
def listar_escenarios(request):

    empresa = _empresa_del_filtro(request)

    escenarios = _escenarios_permitidos(request.user)

    if empresa:
        escenarios = escenarios.filter(empresa=empresa)

    return render(
        request,
        "presupuestos/lista.html",
        {
            "escenarios": escenarios,
            "empresas": empresas_permitidas(request.user),
            "empresa_filtro": empresa,
        },
    )


def _guardar_escenario(request, escenario=None):

    inicial = {}

    if escenario is None:
        empresa = _empresa_del_filtro(request)

        if empresa:
            inicial["empresa"] = empresa

    form = EscenarioForm(
        request.POST if request.method == "POST" else None,
        instance=escenario,
        initial=inicial,
    )

    empresas = empresas_permitidas(request.user)

    if escenario is not None:
        empresas = empresas.filter(pk=escenario.empresa_id)

    form.fields["empresa"].queryset = empresas

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                guardado = form.save()

        except IntegrityError:
            form.add_error(
                "nombre",
                "Ya existe un escenario con ese nombre en esta empresa."
            )

        else:
            messages.success(
                request,
                "Escenario actualizado correctamente."
                if escenario
                else "Escenario creado correctamente."
            )

            return redirect(_lista_url(guardado.empresa))

    return render(
        request,
        "presupuestos/formulario.html",
        {
            "form": form,
            "escenario": escenario,
            "titulo": "Editar escenario"
            if escenario
            else "Crear escenario",
        },
    )


@login_required(login_url="empresas:ingresar")
@permission_required(
    (
        "presupuestos.add_escenario",
        "presupuestos.view_escenario"
    ),
    raise_exception=True,
)
def crear_escenario(request):

    if not puede_modificar(request.user):
        raise PermissionDenied

    return _guardar_escenario(request)


@login_required(login_url="empresas:ingresar")
@permission_required(
    (
        "presupuestos.change_escenario",
        "presupuestos.view_escenario"
    ),
    raise_exception=True,
)
def editar_escenario(request, pk):

    if not puede_modificar(request.user):
        raise PermissionDenied

    escenario = get_object_or_404(
        _escenarios_permitidos(request.user),
        pk=pk
    )

    return _guardar_escenario(request, escenario)


@login_required(login_url="empresas:ingresar")
@permission_required(
    (
        "presupuestos.add_escenario",
        "presupuestos.view_escenario"
    ),
    raise_exception=True,
)
@require_POST
def duplicar_escenario(request, pk):

    if not puede_modificar(request.user):
        raise PermissionDenied

    original = get_object_or_404(
        _escenarios_permitidos(request.user),
        pk=pk
    )

    with transaction.atomic():
        copia = original.duplicar()

    messages.success(
        request,
        f"Se creó el escenario «{copia.nombre}»."
    )

    return redirect(_lista_url(original.empresa))