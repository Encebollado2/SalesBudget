from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from empresas.models import Empresa

from .forms import EscenarioForm
from .models import Escenario


def _empresa_del_filtro(request):
    empresa_id = request.GET.get("empresa")
    if empresa_id and empresa_id.isdigit():
        return Empresa.objects.filter(pk=empresa_id).first()
    return None


def _lista_url(empresa):
    url = reverse("presupuestos:lista")
    return f"{url}?empresa={empresa.pk}" if empresa else url


@login_required(login_url="empresas:ingresar")
@permission_required("presupuestos.view_escenario", raise_exception=True)
def listar_escenarios(request):
    empresa = _empresa_del_filtro(request)
    escenarios = Escenario.objects.select_related("empresa")
    if empresa:
        escenarios = escenarios.filter(empresa=empresa)
    return render(
        request,
        "presupuestos/lista.html",
        {
            "escenarios": escenarios,
            "empresas": Empresa.objects.all(),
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
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                guardado = form.save()
        except IntegrityError:
            # Protege contra dos registros simultáneos con el mismo nombre.
            form.add_error("nombre", "Ya existe un escenario con ese nombre en esta empresa.")
        else:
            messages.success(
                request,
                "Escenario actualizado correctamente." if escenario else "Escenario creado correctamente.",
            )
            return redirect(_lista_url(guardado.empresa))
    return render(
        request,
        "presupuestos/formulario.html",
        {
            "form": form,
            "escenario": escenario,
            "titulo": "Editar escenario" if escenario else "Crear escenario",
        },
    )


@login_required(login_url="empresas:ingresar")
@permission_required(("presupuestos.add_escenario", "presupuestos.view_escenario"), raise_exception=True)
def crear_escenario(request):
    return _guardar_escenario(request)


@login_required(login_url="empresas:ingresar")
@permission_required(("presupuestos.change_escenario", "presupuestos.view_escenario"), raise_exception=True)
def editar_escenario(request, pk):
    escenario = get_object_or_404(Escenario, pk=pk)
    return _guardar_escenario(request, escenario)


@login_required(login_url="empresas:ingresar")
@permission_required(("presupuestos.add_escenario", "presupuestos.view_escenario"), raise_exception=True)
@require_POST
def duplicar_escenario(request, pk):
    original = get_object_or_404(Escenario, pk=pk)
    with transaction.atomic():
        copia = original.duplicar()
    messages.success(request, f"Se creó el escenario «{copia.nombre}».")
    return redirect(_lista_url(original.empresa))
