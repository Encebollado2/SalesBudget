from django import forms
from django.db.models.functions import Lower, Trim

from .models import Empresa


class EmpresaForm(forms.ModelForm):
    class Meta:
        model = Empresa
        fields = ["nombre", "unidad_medida", "moneda"]
        labels = {
            "nombre": "Nombre de la empresa",
            "unidad_medida": "Unidad de medida",
            "moneda": "Moneda",
        }
        widgets = {
            "nombre": forms.TextInput(attrs={"placeholder": "Ej. Calzados Andinos"}),
            "unidad_medida": forms.TextInput(attrs={"placeholder": "Ej. Pares"}),
        }

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"].strip()
        existentes = Empresa.objects.annotate(
            nombre_normalizado=Lower(Trim("nombre"))
        ).filter(nombre_normalizado=nombre.lower())
        if self.instance.pk:
            existentes = existentes.exclude(pk=self.instance.pk)
        if existentes.exists():
            raise forms.ValidationError("Ya existe una empresa con ese nombre.")
        return nombre
