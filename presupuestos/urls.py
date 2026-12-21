from django.urls import path

from . import views

app_name = "presupuestos"

urlpatterns = [
    path("", views.listar_escenarios, name="lista"),
    path("nuevo/", views.crear_escenario, name="crear"),
    path("<int:pk>/editar/", views.editar_escenario, name="editar"),
    path("<int:pk>/duplicar/", views.duplicar_escenario, name="duplicar"),
]
