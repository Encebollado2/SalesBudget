from django.contrib.admin import AdminSite

from empresas.roles import (
    ROL_ADMINISTRADOR,
    rol_de,
)


class SalesBudgetAdminSite(AdminSite):

    site_header = "Administración de SalesBudget"
    site_title = "SalesBudget Admin"
    index_title = "Panel administrativo"

    def has_permission(self, request):

        if not super().has_permission(request):
            return False

        usuario = request.user

        return (
            usuario.is_superuser
            or rol_de(usuario) == ROL_ADMINISTRADOR
        )