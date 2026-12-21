from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = "empresas"

urlpatterns = [
    path("", views.listar_empresas, name="lista"),
    path("nueva/", views.registrar_empresa, name="crear"),
    path("<int:pk>/editar/", views.editar_empresa, name="editar"),
    path(
        "ingresar/",
        auth_views.LoginView.as_view(
            template_name="empresas/ingresar.html",
            next_page=reverse_lazy("empresas:lista"),
        ),
        name="ingresar",
    ),
    path(
        "salir/",
        auth_views.LogoutView.as_view(next_page=reverse_lazy("empresas:ingresar")),
        name="salir",
    ),
]
