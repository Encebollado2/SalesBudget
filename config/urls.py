from django.contrib import admin
from django.urls import include, path

from .frontend import inicio
from .entradas import preparar_entradas

urlpatterns = [
    path("", inicio, name="inicio"),
    path("preparar-presupuesto/", preparar_entradas, name="preparar_entradas"),
    path("admin/", admin.site.urls),
    path("empresas/", include("empresas.urls")),
    path("escenarios/", include("presupuestos.urls")),
    path("api/motor/", include("motor.urls")),
    path("api/", include("api.urls")),
]