from django.contrib import admin
from django.urls import include, path

from .frontend import inicio
from .entradas import preparar_entradas
from .vista_previa import vista_previa

urlpatterns = [
    path("", inicio, name="inicio"),
    path("preparar-presupuesto/", preparar_entradas, name="preparar_entradas"),
    path("preparar-presupuesto/vista-previa/", vista_previa, name="vista_previa_presupuesto"),
    path("admin/", admin.site.urls),
    path("empresas/", include("empresas.urls")),
    path("escenarios/", include("presupuestos.urls")),
    path("api/motor/", include("motor.urls")),
    path("api/", include("api.urls")),
]