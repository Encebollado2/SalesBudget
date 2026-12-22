"""Roles del sistema (grupos de Django) y empresas que puede ver cada usuario.

Cada usuario tiene un solo rol. Los grupos y sus permisos se crean
automáticamente al ejecutar `python manage.py migrate`.
"""
from django.db.models import Q

ROL_ADMINISTRADOR = "administrador"
ROL_ANALISTA = "analista"
ROL_GERENTE = "gerente"
ROLES = (ROL_ADMINISTRADOR, ROL_ANALISTA, ROL_GERENTE)

# Modelos de presupuestos que se agregarán en la siguiente parte del Sprint 2.
# Si todavía no existen, simplemente no se asignan sus permisos.
_RESULTADOS = ("calculo", "periodoproyectado", "lineacalculo", "distribucion")

PERMISOS_POR_ROL = {
    ROL_ANALISTA: [
        ("empresas", "empresa", ("add", "change", "view")),
        ("presupuestos", "escenario", ("add", "change", "view")),
        ("presupuestos", "ventahistorica", ("add", "change", "delete", "view")),
        ("presupuestos", "lineaproducto", ("add", "change", "delete", "view")),
        ("presupuestos", "calculo", ("add", "view")),
        *[("presupuestos", modelo, ("view",)) for modelo in _RESULTADOS[1:]],
    ],
    ROL_GERENTE: [
        ("empresas", "empresa", ("view",)),
        ("presupuestos", "escenario", ("view",)),
        ("presupuestos", "ventahistorica", ("view",)),
        ("presupuestos", "lineaproducto", ("view",)),
        *[("presupuestos", modelo, ("view",)) for modelo in _RESULTADOS],
    ],
}


def crear_roles(**kwargs):
    """Crea los 3 grupos y les asigna sus permisos (se ejecuta tras migrate)."""
    from django.apps import apps
    from django.contrib.auth.management import create_permissions
    from django.contrib.auth.models import Group, Permission

    for app_config in apps.get_app_configs():
        create_permissions(app_config, verbosity=0)

    for rol in ROLES:
        grupo, _ = Group.objects.get_or_create(name=rol)
        if rol == ROL_ADMINISTRADOR:
            filtro = Q(content_type__app_label__in=("empresas", "presupuestos")) | Q(
                content_type__app_label="auth", content_type__model__in=("user", "group")
            )
        else:
            filtro = Q(pk__in=[])
            for app, modelo, acciones in PERMISOS_POR_ROL[rol]:
                filtro |= Q(
                    content_type__app_label=app,
                    content_type__model=modelo,
                    codename__in=[f"{accion}_{modelo}" for accion in acciones],
                )
        grupo.permissions.set(Permission.objects.filter(filtro).distinct())


def asignar_rol(usuario, rol):
    """Deja al usuario con un único rol."""
    from django.contrib.auth.models import Group

    if rol not in ROLES:
        raise ValueError(f"Rol no válido: {rol}. Use administrador, analista o gerente.")
    usuario.groups.set([Group.objects.get(name=rol)])


def rol_de(usuario):
    grupo = usuario.groups.filter(name__in=ROLES).first()
    return grupo.name if grupo else None


def empresas_permitidas(usuario):
    """Devuelve exclusivamente las empresas autorizadas."""
    from .models import Empresa

    if not usuario.is_authenticated or not usuario.is_active:
        return Empresa.objects.none()

    if usuario.is_superuser:
        return Empresa.objects.all()

    rol = rol_de(usuario)

    if rol == ROL_ADMINISTRADOR:
        return Empresa.objects.all()

    if rol not in (ROL_ANALISTA, ROL_GERENTE):
        return Empresa.objects.none()

    return Empresa.objects.filter(
        usuarios_asignados__usuario=usuario
    ).distinct()


def puede_modificar(usuario):
    """Comprueba si el usuario tiene un rol de escritura."""

    if not usuario.is_authenticated or not usuario.is_active:
        return False

    return usuario.is_superuser or rol_de(usuario) in (
        ROL_ADMINISTRADOR,
        ROL_ANALISTA,
    )
