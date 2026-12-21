from django.contrib import admin

from .forms import EscenarioForm
from .models import Escenario


@admin.register(Escenario)
class EscenarioAdmin(admin.ModelAdmin):
    form = EscenarioForm
    list_display = ("nombre", "empresa", "tipo_periodo", "horizonte", "creado")
    list_filter = ("tipo_periodo", "empresa")
    search_fields = ("nombre", "empresa__nombre")
