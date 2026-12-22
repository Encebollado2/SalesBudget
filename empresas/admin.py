from django.contrib import admin

from .forms import EmpresaForm
from .models import Empresa, UsuarioEmpresa


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    form = EmpresaForm
    list_display = ("nombre", "unidad_medida", "moneda")
    search_fields = ("nombre", "unidad_medida")
    list_filter = ("moneda",)

    # El alcance de HU-02 no contempla eliminación de empresas.
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(UsuarioEmpresa)
class UsuarioEmpresaAdmin(admin.ModelAdmin):
    list_display = ("usuario", "empresa")
    list_filter = ("empresa",)
    search_fields = ("usuario__username", "empresa__nombre")
