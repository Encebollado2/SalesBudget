from django import forms
from django.db.models.functions import Lower, Trim

from .models import Escenario


class EscenarioForm(forms.ModelForm):
    class Meta:
        model = Escenario
        fields = ["empresa", "nombre", "tipo_periodo", "horizonte"]
        labels = {
            "empresa": "Empresa",
            "nombre": "Nombre del escenario",
            "tipo_periodo": "Tipo de período",
            "horizonte": "Períodos a proyectar",
        }
        widgets = {
            "nombre": forms.TextInput(attrs={"placeholder": "Ej. Junio a agosto 2027"}),
            "horizonte": forms.NumberInput(
                attrs={"min": Escenario.HORIZONTE_MINIMO, "max": Escenario.HORIZONTE_MAXIMO}
            ),
        }

    def clean(self):
        datos = super().clean()
        empresa = datos.get("empresa")
        nombre = datos.get("nombre")
        if empresa and nombre:
            repetidos = Escenario.objects.annotate(
                nombre_normalizado=Lower(Trim("nombre"))
            ).filter(empresa=empresa, nombre_normalizado=nombre.strip().lower())
            if self.instance.pk:
                repetidos = repetidos.exclude(pk=self.instance.pk)
            if repetidos.exists():
                self.add_error("nombre", "Ya existe un escenario con ese nombre en esta empresa.")
        return datos
