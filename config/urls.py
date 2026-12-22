
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("empresas/", include("empresas.urls")),
    path("escenarios/", include("presupuestos.urls")),
    path("api/motor/", include("motor.urls")),
    path("api/", include("api.urls")),
]
