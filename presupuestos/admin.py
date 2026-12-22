from django.contrib import admin

from .forms import EscenarioForm
from .models import Escenario, LineaProducto, VentaHistorica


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
