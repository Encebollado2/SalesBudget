from rest_framework.permissions import (
    BasePermission,
    SAFE_METHODS,
)

from empresas.roles import (
    ROLES,
    rol_de,
    puede_modificar,
)


class PermisoPresupuesto(BasePermission):

    message = "No tiene permisos para realizar esta operación."

    def has_permission(self, request, view):

        usuario = request.user

        if not usuario.is_authenticated or not usuario.is_active:
            return False

        if not usuario.is_superuser and rol_de(usuario) not in ROLES:
            return False

        if request.method in SAFE_METHODS:
            return True

        return puede_modificar(usuario)