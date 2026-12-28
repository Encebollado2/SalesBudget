from django.contrib import messages
from django.contrib.auth.decorators import (
    login_required,
    permission_required,
)
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models.functions import Lower, Trim
from django.shortcuts import get_object_or_404, redirect, render

from .forms import EmpresaForm
from .models import Empresa, UsuarioEmpresa
from .roles import (
    ROL_ANALISTA,
    empresas_permitidas,
    puede_modificar,
    rol_de,
)


@login_required(login_url="empresas:ingresar")
@permission_required("empresas.view_empresa", raise_exception=True)
def listar_empresas(request):
    return render(
        request,
        "empresas/lista.html",
        {
            "empresas": empresas_permitidas(request.user),
        },
    )


def _guardar_empresa(request, empresa=None):

    form = EmpresaForm(
        request.POST if request.method == "POST" else None,
        instance=empresa,
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():

                guardada = form.save()

                if (
                    empresa is None
                    and rol_de(request.user) == ROL_ANALISTA
                ):
                    UsuarioEmpresa.objects.get_or_create(
                        usuario=request.user,
                        empresa=guardada,
                    )

        except IntegrityError:

            conflicto = Empresa.objects.annotate(
                nombre_normalizado=Lower(Trim("nombre"))
            ).filter(
                nombre_normalizado=form.cleaned_data["nombre"].lower()
            )

            if empresa is not None:
                conflicto = conflicto.exclude(pk=empresa.pk)

            if not conflicto.exists():
                raise

            form.add_error(
                "nombre",
                "Ya existe una empresa con ese nombre.",
            )

        else:
            messages.success(
                request,
                "Empresa actualizada correctamente."
                if empresa
                else "Empresa registrada correctamente.",
            )

            return redirect("empresas:lista")

    return render(
        request,
        "empresas/formulario.html",
        {
            "form": form,
            "empresa": empresa,
            "titulo": "Editar empresa"
            if empresa
            else "Registrar empresa",
        },
    )


@login_required(login_url="empresas:ingresar")
@permission_required(
    ("empresas.add_empresa", "empresas.view_empresa"),
    raise_exception=True,
)
def registrar_empresa(request):

    if not puede_modificar(request.user):
        raise PermissionDenied

    return _guardar_empresa(request)


@login_required(login_url="empresas:ingresar")
@permission_required(
    ("empresas.change_empresa", "empresas.view_empresa"),
    raise_exception=True,
)
def editar_empresa(request, pk):

    if not puede_modificar(request.user):
        raise PermissionDenied

    empresa = get_object_or_404(
        empresas_permitidas(request.user),
        pk=pk,
    )

    return _guardar_empresa(request, empresa)