from django.contrib import admin

from .forms import EscenarioForm
from .models import (
    Calculo,
    Distribucion,
    Escenario,
    LineaCalculo,
    LineaProducto,
    PeriodoProyectado,
    VentaHistorica,
)


class VentaHistoricaInline(admin.TabularInline):
    model = VentaHistorica
    extra = 0
    fields = ("periodo_inicio", "unidades")


class LineaProductoInline(admin.TabularInline):
    model = LineaProducto
    extra = 0
    fields = ("orden", "nombre", "participacion", "unidades_vendidas", "precio")


@admin.register(Escenario)
class EscenarioAdmin(admin.ModelAdmin):
    form = EscenarioForm
    list_display = ("nombre", "empresa", "tipo_periodo", "horizonte", "revision_entradas", "creado")
    list_filter = ("tipo_periodo", "empresa")
    search_fields = ("nombre", "empresa__nombre")
    readonly_fields = ("revision_entradas", "creado", "actualizado")
    inlines = [VentaHistoricaInline, LineaProductoInline]


@admin.register(VentaHistorica)
class VentaHistoricaAdmin(admin.ModelAdmin):
    list_display = ("escenario", "periodo_inicio", "unidades")
    list_filter = ("escenario__empresa",)


@admin.register(LineaProducto)
class LineaProductoAdmin(admin.ModelAdmin):
    list_display = ("escenario", "orden", "nombre", "participacion", "unidades_vendidas", "precio")
    list_filter = ("escenario__empresa",)


# --- Resultados: solo lectura (los cálculos son copias fijas) ---------------


class SoloLectura:
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class PeriodoProyectadoInline(SoloLectura, admin.TabularInline):
    model = PeriodoProyectado
    extra = 0
    fields = ("x", "periodo_inicio", "valor_proyectado", "unidades")


class LineaCalculoInline(SoloLectura, admin.TabularInline):
    model = LineaCalculo
    extra = 0
    fields = ("orden", "nombre", "participacion", "precio")


@admin.register(Calculo)
class CalculoAdmin(SoloLectura, admin.ModelAdmin):
    list_display = ("pk", "escenario", "fecha", "revision_entradas", "total_proyectado", "es_vigente")
    list_filter = ("escenario__empresa",)
    inlines = [PeriodoProyectadoInline, LineaCalculoInline]

    @admin.display(boolean=True, description="vigente")
    def es_vigente(self, obj):
        return obj.vigente


@admin.register(Distribucion)
class DistribucionAdmin(SoloLectura, admin.ModelAdmin):
    list_display = ("periodo_proyectado", "linea_calculo", "unidades", "ventas_brutas")
    list_filter = ("periodo_proyectado__calculo__escenario__empresa",)
