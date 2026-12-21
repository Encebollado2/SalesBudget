from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import IntegrityError, transaction
from django.db.models.functions import Lower, Trim
from django.shortcuts import get_object_or_404, redirect, render

from .forms import EmpresaForm
from .models import Empresa


@login_required(login_url="empresas:ingresar")
@permission_required("empresas.view_empresa", raise_exception=True)
def listar_empresas(request):
    return render(
        request, "empresas/lista.html", {"empresas": Empresa.objects.all()}
    )


def _guardar_empresa(request, empresa=None):
    form = EmpresaForm(request.POST if request.method == "POST" else None, instance=empresa)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            # Protege también contra dos registros concurrentes del mismo nombre.
            conflicto = Empresa.objects.annotate(
                nombre_normalizado=Lower(Trim("nombre"))
            ).filter(nombre_normalizado=form.cleaned_data["nombre"].lower())
            if empresa is not None:
                conflicto = conflicto.exclude(pk=empresa.pk)
            if not conflicto.exists():
                raise
            form.add_error("nombre", "Ya existe una empresa con ese nombre.")
        else:
            messages.success(
                request, "Empresa actualizada correctamente." if empresa else "Empresa registrada correctamente."
            )
            return redirect("empresas:lista")
    return render(
        request,
        "empresas/formulario.html",
        {"form": form, "empresa": empresa, "titulo": "Editar empresa" if empresa else "Registrar empresa"},
    )


@login_required(login_url="empresas:ingresar")
@permission_required(("empresas.add_empresa", "empresas.view_empresa"), raise_exception=True)
def registrar_empresa(request):
    return _guardar_empresa(request)


@login_required(login_url="empresas:ingresar")
@permission_required(("empresas.change_empresa", "empresas.view_empresa"), raise_exception=True)
def editar_empresa(request, pk):
    empresa = get_object_or_404(Empresa, pk=pk)
    return _guardar_empresa(request, empresa)
