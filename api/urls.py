from django.urls import path

from .views import (
    LoginView,
    PerfilView,
    LogoutView,
)

from .presupuestos_views import (
    EmpresaListaView,
    EmpresaDetalleView,
    EscenariosEmpresaView,
    EscenarioDetalleView,
)

from .entradas_views import (
    HistoricosView,
    LineasProductoView,
)

from .calculos_views import (
    CalculosEscenarioView,
    CalculoDetalleView,
    CalculoResumenView,
)

from .reportes_views import (
    ReporteEjecutivoView,
    ReporteEmpresarialView,
)


app_name = "api"


urlpatterns = [

    # AUTENTICACIÓN

    path(
        "auth/login/",
        LoginView.as_view(),
        name="login"
    ),

    path(
        "auth/me/",
        PerfilView.as_view(),
        name="perfil"
    ),

    path(
        "auth/logout/",
        LogoutView.as_view(),
        name="logout"
    ),

    # EMPRESAS

    path(
        "empresas/",
        EmpresaListaView.as_view(),
        name="empresas-lista"
    ),

    path(
        "empresas/<int:empresa_id>/",
        EmpresaDetalleView.as_view(),
        name="empresas-detalle"
    ),

    # ESCENARIOS

    path(
        "empresas/<int:empresa_id>/escenarios/",
        EscenariosEmpresaView.as_view(),
        name="escenarios-lista"
    ),

    path(
        "escenarios/<int:escenario_id>/",
        EscenarioDetalleView.as_view(),
        name="escenarios-detalle"
    ),

    # VENTAS HISTÓRICAS

    path(
        "escenarios/<int:escenario_id>/historicos/",
        HistoricosView.as_view(),
        name="historicos"
    ),

    # LÍNEAS DE PRODUCTO

    path(
        "escenarios/<int:escenario_id>/lineas/",
        LineasProductoView.as_view(),
        name="lineas"
    ),

    # CÁLCULOS Y RESULTADOS

    path(
        "escenarios/<int:escenario_id>/calculos/",
        CalculosEscenarioView.as_view(),
        name="calculos-lista"
    ),

    path(
        "calculos/<int:calculo_id>/",
        CalculoDetalleView.as_view(),
        name="calculos-detalle"
    ),

    path(
        "calculos/<int:calculo_id>/resumen/",
        CalculoResumenView.as_view(),
        name="calculos-resumen"
    ),

    # REPORTES PDF (SPRINT 3)

    path(
        "calculos/<int:calculo_id>/reportes/ejecutivo/",
        ReporteEjecutivoView.as_view(),
        name="reporte-ejecutivo"
    ),

    path(
        "calculos/<int:calculo_id>/reportes/empresarial/",
        ReporteEmpresarialView.as_view(),
        name="reporte-empresarial"
    ),

]