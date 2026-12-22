from django.contrib import admin
from django.urls import include, path

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

from .frontend import inicio
from .entradas import preparar_entradas


urlpatterns = [
    path("", inicio, name="inicio"),
    path("preparar-presupuesto/", preparar_entradas, name="preparar_entradas"),
    path("admin/", admin.site.urls),

    path("empresas/", include("empresas.urls")),
    path("escenarios/", include("presupuestos.urls")),

    # Documentación de la API REST
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),

    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),

    path(
        "api/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),

    # Servicios REST de SalesBudget
    path("api/motor/", include("motor.urls")),
    path("api/", include("api.urls")),
]